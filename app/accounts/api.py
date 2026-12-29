import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import AfterValidator, EmailStr, Field

from app.accounts import service
from app.accounts.models import User
from app.db import Database
from app.errors import Problem
from app.ratelimit import limit
from app.schemas import Input, Name, Output, Storable

router = APIRouter(tags=["account"])
_bearer = HTTPBearer(auto_error=False, description="The token from `POST /auth/session`")

type Email = Annotated[EmailStr, Field(max_length=254), Storable, AfterValidator(str.lower)]


# --- Who is asking ------------------------------------------------------------
async def _token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> str:
    if credentials is None:
        raise Problem(401, "not_signed_in", "Sign in first.", **{"WWW-Authenticate": "Bearer"})
    return credentials.credentials


async def _user(token: Annotated[str, Depends(_token)], db: Database) -> User:
    user = await service.find_user(db, token)
    if user is None:
        raise Problem(401, "session_ended", "Sign in again.", **{"WWW-Authenticate": "Bearer"})
    return user


CurrentUser = Annotated[User, Depends(_user)]


async def _recruiter(user: CurrentUser) -> User:
    if user.company_id is None:
        raise Problem(403, "recruiters_only", "Create a company first.")
    return user


async def _candidate(user: CurrentUser) -> User:
    if user.company_id is not None:
        raise Problem(403, "candidates_only", "Recruiters cannot apply for jobs.")
    return user


Recruiter = Annotated[User, Depends(_recruiter)]
Candidate = Annotated[User, Depends(_candidate)]


def client_address(request: Request) -> str:
    return request.client.host if request.client else "unknown"


# --- Input and output ---------------------------------------------------------
class CodeRequest(Input):
    email: Email


class SignIn(Input):
    email: Email
    code: Annotated[str, Field(pattern=r"^[0-9]{6}$")]


class CompanyInput(Input):
    name: Name


class ProfileInput(Input):
    full_name: Name


class CompanyOutput(Output):
    id: uuid.UUID
    name: str


class UserOutput(Output):
    id: uuid.UUID
    email: str
    full_name: str
    company: CompanyOutput | None


class SessionOutput(Output):
    token: str
    user: UserOutput


# --- Endpoints ----------------------------------------------------------------
@router.post("/auth/code", status_code=202, summary="Send a sign-in code by email")
async def request_code(body: CodeRequest, request: Request, db: Database) -> dict[str, str]:
    await limit("code-client", client_address(request), 20, 3600)
    await limit("code-email", body.email, 5, 3600)
    await service.request_code(db, body.email)
    return {"detail": "Check your inbox."}


@router.post("/auth/session", status_code=201, summary="Sign in with the code")
async def sign_in(body: SignIn, request: Request, db: Database) -> SessionOutput:
    await limit("sign-in", client_address(request), 20, 60)
    token, user = await service.sign_in(db, body.email, body.code)
    return SessionOutput(token=token, user=UserOutput.model_validate(user))


@router.delete("/auth/session", status_code=204, summary="Sign out")
async def sign_out(token: Annotated[str, Depends(_token)], db: Database) -> None:
    await service.sign_out(db, token)


@router.get("/me", summary="Show your account")
async def show(user: CurrentUser) -> UserOutput:
    return UserOutput.model_validate(user)


@router.patch("/me", summary="Change your name")
async def change(body: ProfileInput, user: CurrentUser, db: Database) -> UserOutput:
    user.full_name = body.full_name
    await db.commit()
    return UserOutput.model_validate(user)


@router.delete("/me", status_code=204, summary="Delete your account and all your data")
async def delete(user: CurrentUser, db: Database) -> None:
    await service.delete_account(db, user)


@router.post("/company", status_code=201, summary="Create a company and become a recruiter")
async def create_company(body: CompanyInput, user: CurrentUser, db: Database) -> UserOutput:
    return UserOutput.model_validate(await service.create_company(db, user, body.name))
