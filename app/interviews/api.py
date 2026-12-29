import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.accounts.api import Candidate, CurrentUser, Recruiter
from app.cvs.service import Profile
from app.db import Database
from app.interviews import service
from app.interviews.models import Interview
from app.jobs.api import own_job
from app.ratelimit import limit
from app.schemas import Input, LongText, Output, Page, PageParams, page_params

router = APIRouter(tags=["interviews"])
recruiter_router = APIRouter(tags=["for recruiters"])

type Status = Literal["preparing", "ready", "in_progress", "evaluating", "completed", "failed"]
type Decision = Literal["advance", "reject"]


class Application(Input):
    cv_id: uuid.UUID


class Answer(Input):
    question_id: uuid.UUID
    text: LongText


class DecisionInput(Input):
    decision: Decision


class CurrentQuestion(Output):
    id: uuid.UUID
    position: int
    text: str


class InterviewOutput(Output):
    """What the candidate may see: no scores, and no questions that are still to come."""

    id: uuid.UUID
    job_id: uuid.UUID
    job_title: str
    company: str
    status: Status
    minutes: int
    deadline: datetime | None
    question_count: int
    question: CurrentQuestion | None
    decision: Decision | None

    @classmethod
    def of(cls, interview: Interview) -> InterviewOutput:
        running = interview.status == "in_progress"
        question = service.current_question(interview) if running else None
        return cls(
            id=interview.id,
            job_id=interview.job_id,
            job_title=interview.job.title,
            company=interview.job.company.name,
            status=interview.status,
            minutes=interview.job.minutes,
            deadline=interview.deadline,
            question_count=len(interview.questions),
            question=CurrentQuestion.model_validate(question) if question else None,
            decision=interview.decision,
        )


class CandidateOutput(Output):
    full_name: str
    email: str


class CandidateRow(Output):
    id: uuid.UUID
    user: CandidateOutput
    status: Status
    score: int | None
    decision: Decision | None
    talks_to_model: bool  # an answer may try to influence the score: read it yourself


class FindingOutput(Output):
    point: str
    verdict: Literal["covered", "partial", "missing", "unverified"]
    quote: str | None


class AnsweredQuestion(Output):
    position: int
    skill: str
    text: str
    answer: str | None
    score: int | None
    feedback: str | None
    findings: list[FindingOutput] | None
    talks_to_model: bool


class Report(CandidateRow):
    job_id: uuid.UUID
    profile: Profile | None
    questions: list[AnsweredQuestion]

    @classmethod
    def of(cls, interview: Interview) -> Report:
        finished = interview.status in ("completed", "failed")
        data: dict[str, Any] = {
            **CandidateRow.model_validate(interview).model_dump(),
            "job_id": interview.job_id,
            "profile": interview.cv.profile if interview.cv else None,
            "questions": interview.questions if finished else [],
        }
        return cls.model_validate(data, from_attributes=True)


# --- For candidates -----------------------------------------------------------
@router.post("/jobs/{job_id}/interviews", status_code=202, summary="Apply for a job")
async def apply(
    job_id: uuid.UUID, body: Application, user: Candidate, db: Database
) -> InterviewOutput:
    """Starts writing your questions. Ask for the interview until its status is `ready`."""
    await limit("apply", user.id, 20, 86_400)
    return InterviewOutput.of(await service.apply(db, user, job_id, body.cv_id))


@router.get("/interviews", summary="List your interviews")
async def list_own(
    user: CurrentUser, db: Database, page: Annotated[PageParams, Depends(page_params)]
) -> Page[InterviewOutput]:
    query = select(Interview).where(Interview.user_id == user.id).order_by(Interview.id.desc())
    result = await page.fetch(db, query)
    items = [InterviewOutput.of(interview) for interview in result["items"]]
    return Page[InterviewOutput](items=items, total=result["total"])


@router.get("/interviews/{interview_id}", summary="Show an interview and its current question")
async def show(interview_id: uuid.UUID, user: CurrentUser, db: Database) -> InterviewOutput:
    return InterviewOutput.of(await service.own_interview(db, user, interview_id))


@router.post("/interviews/{interview_id}/start", summary="Start, and see the first question")
async def start(interview_id: uuid.UUID, user: CurrentUser, db: Database) -> InterviewOutput:
    return InterviewOutput.of(await service.start(db, user, interview_id))


@router.post("/interviews/{interview_id}/answers", summary="Answer, and see the next question")
async def answer(
    interview_id: uuid.UUID, body: Answer, user: CurrentUser, db: Database
) -> InterviewOutput:
    """The last answer submits the interview. Answers cannot be changed."""
    interview = await service.answer(db, user, interview_id, body.question_id, body.text)
    return InterviewOutput.of(interview)


# --- For recruiters -----------------------------------------------------------
@recruiter_router.get("/jobs/{job_id}/candidates", summary="List candidates, best score first")
async def candidates(
    job_id: uuid.UUID,
    user: Recruiter,
    db: Database,
    page: Annotated[PageParams, Depends(page_params)],
) -> Page[CandidateRow]:
    job = await own_job(db, user, job_id)
    query = (
        select(Interview)
        .where(Interview.job_id == job.id)
        .order_by(Interview.score.desc().nulls_last(), Interview.id)
    )
    return Page[CandidateRow].model_validate(await page.fetch(db, query), from_attributes=True)


@recruiter_router.get("/interviews/{interview_id}/report", summary="See why a score was given")
async def report(interview_id: uuid.UUID, user: Recruiter, db: Database) -> Report:
    return Report.of(await service.company_interview(db, user, interview_id))


@recruiter_router.post("/interviews/{interview_id}/decision", summary="Decide about a candidate")
async def decide(
    interview_id: uuid.UUID, body: DecisionInput, user: Recruiter, db: Database
) -> Report:
    return Report.of(await service.decide(db, user, interview_id, body.decision))


@recruiter_router.post(
    "/interviews/{interview_id}/retry", status_code=202, summary="Try a failed interview again"
)
async def retry(interview_id: uuid.UUID, user: Recruiter, db: Database) -> Report:
    return Report.of(await service.retry(db, user, interview_id))
