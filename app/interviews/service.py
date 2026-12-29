import asyncio
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.accounts.models import User
from app.cvs.service import own_cv
from app.db import SessionLocal
from app.errors import Problem, not_found
from app.interviews import ai
from app.interviews.models import Interview, Question
from app.jobs.models import Job
from app.queue import enqueue, task

# The web page hands in the open answer when the clock reaches zero, which takes a moment.
GRACE = timedelta(seconds=15)


# --- For candidates -----------------------------------------------------------
async def apply(db: AsyncSession, user: User, job_id: uuid.UUID, cv_id: uuid.UUID) -> Interview:
    job = await db.get(Job, job_id)
    if job is None or not job.is_open:
        raise not_found("Job")
    cv = await own_cv(db, user, cv_id)
    if cv.status != "ready":
        raise Problem(409, "cv_not_ready", "This CV has not been read yet, or could not be.")
    interview = Interview(job=job, user=user, cv=cv, questions=[])
    db.add(interview)
    try:
        await db.flush()
    except IntegrityError:
        raise Problem(409, "already_applied", "You have already applied for this job.") from None
    enqueue(db, "prepare_interview", interview_id=str(interview.id))
    await db.commit()
    return interview


async def own_interview(
    db: AsyncSession, user: User, interview_id: uuid.UUID, *, lock: bool = False
) -> Interview:
    query = select(Interview).where(Interview.id == interview_id, Interview.user_id == user.id)
    if lock:
        query = query.with_for_update(of=Interview)
    interview = await db.scalar(query)
    if interview is None:
        raise not_found("Interview")
    return interview


async def start(db: AsyncSession, user: User, interview_id: uuid.UUID) -> Interview:
    interview = await own_interview(db, user, interview_id, lock=True)
    if interview.status == "ready":
        interview.status = "in_progress"
        interview.deadline = datetime.now(UTC) + timedelta(minutes=interview.job.minutes)
        await db.commit()
    elif interview.status != "in_progress":  # starting twice is harmless
        raise Problem(409, "not_ready", "This interview cannot be started now.")
    return interview


async def answer(
    db: AsyncSession, user: User, interview_id: uuid.UUID, question_id: uuid.UUID, text: str
) -> Interview:
    interview = await own_interview(db, user, interview_id, lock=True)
    overdue = interview.deadline is not None and interview.deadline + GRACE < datetime.now(UTC)
    if interview.status != "in_progress" or overdue:
        raise Problem(409, "not_in_progress", "This interview is not running, or time is up.")
    question = current_question(interview)
    if question is None or question.id != question_id:
        raise Problem(409, "not_current_question", "Answer the current question.")
    question.answer = text
    if current_question(interview) is None:
        submit(db, interview)
    await db.commit()
    return interview


def current_question(interview: Interview) -> Question | None:
    return next((q for q in interview.questions if q.answer is None), None)


def submit(db: AsyncSession, interview: Interview) -> None:
    interview.status = "evaluating"
    enqueue(db, "evaluate_interview", interview_id=str(interview.id))


# --- For recruiters -----------------------------------------------------------
async def company_interview(
    db: AsyncSession, user: User, interview_id: uuid.UUID, *, lock: bool = False
) -> Interview:
    query = select(Interview).where(
        Interview.id == interview_id, Interview.job.has(Job.company_id == user.company_id)
    )
    if lock:
        query = query.with_for_update(of=Interview)
    interview = await db.scalar(query)
    if interview is None:
        raise not_found("Interview")
    return interview


async def decide(db: AsyncSession, user: User, interview_id: uuid.UUID, decision: str) -> Interview:
    """Record what a person decided. Nothing else in the app sets a decision."""
    interview = await company_interview(db, user, interview_id, lock=True)
    if interview.status != "completed":
        raise Problem(409, "not_completed", "Wait until the interview has been evaluated.")
    interview.decision = decision
    interview.decided_at = datetime.now(UTC)
    await db.commit()
    return interview


async def retry(db: AsyncSession, user: User, interview_id: uuid.UUID) -> Interview:
    interview = await company_interview(db, user, interview_id, lock=True)
    if interview.status != "failed":
        raise Problem(409, "not_failed", "Only failed interviews can be retried.")
    if interview.questions:
        submit(db, interview)
    else:
        interview.status = "preparing"
        enqueue(db, "prepare_interview", interview_id=str(interview.id))
    await db.commit()
    return interview


# --- In the background --------------------------------------------------------
async def _fail(reason: str | None, interview_id: str) -> None:
    async with SessionLocal() as db, db.begin():
        await db.execute(
            update(Interview)
            .where(
                Interview.id == uuid.UUID(interview_id),
                Interview.status.in_(("preparing", "evaluating")),
            )
            .values(status="failed")
        )


@task("prepare_interview", on_failure=_fail)
async def prepare_interview(interview_id: str) -> None:
    async with SessionLocal() as db:
        interview = await db.get(Interview, uuid.UUID(interview_id))
    if interview is None or interview.status != "preparing":
        return
    job = interview.job
    questions = await ai.write_questions(
        {"title": job.title, "description": job.description},
        job.skills,
        job.question_count,
        interview.cv.profile if interview.cv else None,
    )
    async with SessionLocal() as db, db.begin():
        # If two attempts overlap, only the first one to get here saves its questions.
        ready = await db.scalar(
            update(Interview)
            .where(Interview.id == interview.id, Interview.status == "preparing")
            .values(status="ready")
            .returning(Interview.id)
        )
        if ready:
            db.add_all(
                Question(interview_id=interview.id, position=position, **question.model_dump())
                for position, question in enumerate(questions, 1)
            )


@task("evaluate_interview", on_failure=_fail)
async def evaluate_interview(interview_id: str) -> None:
    async with SessionLocal() as db:
        interview = await db.get(Interview, uuid.UUID(interview_id))
    if interview is None or interview.status != "evaluating":
        return
    results = await asyncio.gather(
        *(_evaluate(question) for question in interview.questions if question.score is None),
        return_exceptions=True,
    )
    for result in results:
        if isinstance(result, BaseException):
            raise result  # the next attempt does only what is still missing
    async with SessionLocal() as db, db.begin():
        average = select(func.round(func.avg(Question.score))).where(
            Question.interview_id == interview.id
        )
        await db.execute(
            update(Interview)
            .where(Interview.id == interview.id, Interview.status == "evaluating")
            .values(status="completed", score=average.scalar_subquery())
        )


async def _evaluate(question: Question) -> None:
    if question.answer:
        findings, feedback, score = await ai.assess_answer(
            question.text, question.points, question.answer
        )
    else:
        findings = [{"point": p, "verdict": "missing", "quote": None} for p in question.points]
        feedback, score = "Not answered in time.", 0
    async with SessionLocal() as db, db.begin():
        await db.execute(
            update(Question)
            .where(Question.id == question.id)
            .values(findings=findings, feedback=feedback, score=score)
        )


async def submit_overdue() -> None:
    """Evaluate interviews whose time ran out, with the answers given so far."""
    async with SessionLocal() as db, db.begin():
        overdue = await db.scalars(
            select(Interview)
            .where(Interview.status == "in_progress", Interview.deadline < func.now() - GRACE)
            .with_for_update(skip_locked=True, of=Interview)
            .limit(100)
        )
        for interview in overdue:
            submit(db, interview)
