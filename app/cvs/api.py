import uuid
from pathlib import PurePath
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, UploadFile
from sqlalchemy import select

from app.accounts.api import Candidate, CurrentUser
from app.cvs import service
from app.cvs.models import CV
from app.db import Database
from app.ratelimit import limit
from app.schemas import Output, Page, PageParams, page_params

router = APIRouter(prefix="/cvs", tags=["CVs"])


class CVOutput(Output):
    id: uuid.UUID
    filename: str
    status: Literal["reading", "ready", "failed"]
    problem: str | None
    profile: service.Profile | None


@router.post("", status_code=202, summary="Upload a CV")
async def upload(file: UploadFile, user: Candidate, db: Database) -> CVOutput:
    """PDF or Word, at most 5 MB. Reading it takes a while: ask again until the status changes."""
    await limit("cv", user.id, 10, 86_400)
    # The name is only shown, never used as a path.
    name = "".join(c for c in PurePath(file.filename or "").name if c.isprintable())[:200] or "CV"
    content = await file.read(service.MAX_BYTES + 1)
    return CVOutput.model_validate(await service.upload(db, user, name, content))


@router.get("", summary="List your CVs")
async def list_own(
    user: CurrentUser, db: Database, page: Annotated[PageParams, Depends(page_params)]
) -> Page[CVOutput]:
    query = select(CV).where(CV.user_id == user.id).order_by(CV.id.desc())
    return Page[CVOutput].model_validate(await page.fetch(db, query), from_attributes=True)


@router.get("/{cv_id}", summary="Show a CV and what was read from it")
async def show(cv_id: uuid.UUID, user: CurrentUser, db: Database) -> CVOutput:
    return CVOutput.model_validate(await service.own_cv(db, user, cv_id))


@router.delete("/{cv_id}", status_code=204, summary="Delete a CV")
async def delete(cv_id: uuid.UUID, user: CurrentUser, db: Database) -> None:
    await db.delete(await service.own_cv(db, user, cv_id))
    await db.commit()
