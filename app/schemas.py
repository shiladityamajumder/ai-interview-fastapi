"""Types shared by several parts of the API."""

from typing import Annotated, Any

from fastapi import Query
from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints
from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession


def _storable(value: str) -> str:
    if "\x00" in value or any("\ud800" <= char <= "\udfff" for char in value):
        raise ValueError("contains characters that are not allowed")
    return value


# PostgreSQL cannot store every string that JSON allows.
Storable = AfterValidator(_storable)


type Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100), Storable
]
type LongText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10_000), Storable
]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Output(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page[T](BaseModel):
    items: list[T]
    total: int


class PageParams(BaseModel):
    limit: int = 20
    offset: int = 0

    async def fetch(self, db: AsyncSession, query: Select[Any]) -> dict[str, Any]:
        total = await db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
        rows = await db.scalars(query.limit(self.limit).offset(self.offset))
        return {"items": rows.all(), "total": total or 0}


def page_params(
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=10_000)] = 0,
) -> PageParams:
    return PageParams(limit=limit, offset=offset)
