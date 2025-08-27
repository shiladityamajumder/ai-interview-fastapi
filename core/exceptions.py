# core/exceptions.py

from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel
from typing import Any, List, Optional
from uuid import uuid4
from datetime import datetime, timezone
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

# -------------------------------
# Pydantic Schemas for Error
# -------------------------------
class ErrorDetail(BaseModel):
    field: Optional[str]
    message: str


class ErrorMeta(BaseModel):
    """
    Pydantic model for error metadata with UTC timezone-aware timestamp.
    """
    errors: List[ErrorDetail]
    request_id: Optional[str] = None
    api_version: str = "v1"
    timestamp: str = datetime.now(timezone.utc).isoformat() + "Z"
    execution_time_ms: Optional[int] = None


class ErrorResponse(BaseModel):
    success: bool = False
    status: str = "error"
    code: int
    message: str
    data: Optional[Any] = None
    meta: ErrorMeta


# -------------------------------
# Custom Exception
# -------------------------------
class APIException(HTTPException):
    def __init__(
        self,
        message: str,
        code: int = status.HTTP_400_BAD_REQUEST,
        errors: Optional[List[dict]] = None,
        request_id: Optional[str] = None,
    ):
        super().__init__(status_code=code, detail=message)
        self.message = message
        self.code = code
        self.errors = errors or []
        self.request_id = request_id or str(uuid4())


# -------------------------------
# Exception Handlers
# -------------------------------
async def api_exception_handler(request: Request, exc: APIException):
    meta = ErrorMeta(
        errors=[ErrorDetail(**err) for err in exc.errors],
        request_id=exc.request_id,
        timestamp=datetime.now(timezone.utc).isoformat() + "Z"
    )
    response = ErrorResponse(
        code=exc.code,
        message=exc.message,
        meta=meta,
    )
    return JSONResponse(
        status_code=exc.code,
        content=jsonable_encoder(response.model_dump()),
    )


async def unhandled_exception_handler(request: Request, exc: Exception):
    meta = ErrorMeta(
        errors=[ErrorDetail(message=str(exc))],
        request_id=None,
        timestamp=datetime.now(timezone.utc).isoformat() + "Z"
    )
    response = ErrorResponse(
        code=500,
        message="Internal server error",
        meta=meta,
    )
    return JSONResponse(
        status_code=500,
        content=jsonable_encoder(response.model_dump()),
    )

# Handle FastAPI validation errors
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = []
    for err in exc.errors():
        field = ".".join(str(loc) for loc in err.get("loc", []))
        errors.append({"field": field, "message": err.get("msg")})

    meta = ErrorMeta(
        errors=[ErrorDetail(**err) for err in errors],
        request_id=getattr(request.state, "request_id", None),
        timestamp=datetime.now(timezone.utc).isoformat() + "Z"
    )

    response = ErrorResponse(
        code=422,
        message="Validation error",
        meta=meta,
    )
    return JSONResponse(status_code=422, content=jsonable_encoder(response.dict()))


# Handle Starlette HTTP exceptions (like 404, 405, etc.)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    meta = ErrorMeta(
        errors=[ErrorDetail(message=exc.detail)],
        request_id=getattr(request.state, "request_id", None),
        timestamp=datetime.now(timezone.utc).isoformat() + "Z"
    )
    response = ErrorResponse(
        code=exc.status_code,
        message=exc.detail,
        meta=meta,
    )
    return JSONResponse(status_code=exc.status_code, content=jsonable_encoder(response.dict()))