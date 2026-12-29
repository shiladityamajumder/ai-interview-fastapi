import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import AfterValidator, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.accounts.api import CurrentUser, Recruiter
from app.accounts.models import User
from app.db import Database
from app.errors import not_found
from app.jobs.models import Job
from app.schemas import Input, LongText, Name, Output, Page, PageParams, page_params

router = APIRouter(tags=["jobs"])


def _unique(skills: list[str]) -> list[str]:
    return list({skill.casefold(): skill for skill in skills}.values())


type Skills = Annotated[list[Name], Field(min_length=1, max_length=10), AfterValidator(_unique)]
type QuestionCount = Annotated[int, Field(ge=1, le=10)]
type Minutes = Annotated[int, Field(ge=5, le=120)]


class JobInput(Input):
    title: Name
    description: LongText
    skills: Skills
    question_count: QuestionCount = 5
    minutes: Minutes = 30


class JobChanges(Input):
    title: Name | None = None
    description: LongText | None = None
    skills: Skills | None = None
    question_count: QuestionCount | None = None
    minutes: Minutes | None = None
    is_open: bool | None = None


class JobCompany(Output):
    name: str


class JobOutput(Output):
    id: uuid.UUID
    company: JobCompany
    title: str
    description: str
    skills: list[str]
    question_count: int
    minutes: int
    is_open: bool


async def own_job(db: AsyncSession, user: User, job_id: uuid.UUID) -> Job:
    """Jobs of other companies look the same as jobs that do not exist."""
    job = await db.scalar(select(Job).where(Job.id == job_id, Job.company_id == user.company_id))
    if job is None:
        raise not_found("Job")
    return job


@router.get("/jobs", summary="List open jobs")
async def list_open(
    db: Database, page: Annotated[PageParams, Depends(page_params)]
) -> Page[JobOutput]:
    query = select(Job).where(Job.is_open).order_by(Job.id.desc())
    return Page[JobOutput].model_validate(await page.fetch(db, query), from_attributes=True)


@router.get("/company/jobs", summary="List your company's jobs")
async def list_own(
    user: Recruiter, db: Database, page: Annotated[PageParams, Depends(page_params)]
) -> Page[JobOutput]:
    query = select(Job).where(Job.company_id == user.company_id).order_by(Job.id.desc())
    return Page[JobOutput].model_validate(await page.fetch(db, query), from_attributes=True)


@router.post("/jobs", status_code=201, summary="Publish a job")
async def create(body: JobInput, user: Recruiter, db: Database) -> JobOutput:
    job = Job(company=user.company, **body.model_dump())
    db.add(job)
    await db.commit()
    return JobOutput.model_validate(job)


@router.get("/jobs/{job_id}", summary="Show a job")
async def show(job_id: uuid.UUID, user: CurrentUser, db: Database) -> JobOutput:
    job = await db.get(Job, job_id)
    if job is None or not (job.is_open or job.company_id == user.company_id):
        raise not_found("Job")
    return JobOutput.model_validate(job)


@router.patch("/jobs/{job_id}", summary="Change or close a job")
async def change(job_id: uuid.UUID, body: JobChanges, user: Recruiter, db: Database) -> JobOutput:
    job = await own_job(db, user, job_id)
    for name, value in body.model_dump(exclude_none=True).items():
        setattr(job, name, value)
    await db.commit()
    return JobOutput.model_validate(job)
