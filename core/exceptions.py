# core/exceptions.py

from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field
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
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat() + "Z")
    execution_time_ms: Optional[int] = None


class ErrorResponse(BaseModel):
    success: bool = False
    status: str = "error"
    code: int
    message: str
    data: Optional[Any] = None # Always null on errors
    meta: ErrorMeta

    model_config = {
        "json_schema_extra": {
            "example": {
                "success": False,
                "status": "error",
                "code": 400,
                "message": "Some Readable Error Message",
                "data": None,
                "meta": {
                    "errors": [
                        {"field": "chapter_id", "message": "Chapter ID is required"}
                    ],
                    "request_id": "f8c1b3e0-2a6b-4bd9-8ef9-9824f401b7c9",
                    "api_version": "v1",
                    "timestamp": "2025-08-21T08:06:50.330Z",
                    "execution_time_ms": 3
                }
            }
        }
    }


# -------------------------------
# Reusable OpenAPI error responses
# -------------------------------
DEFAULT_ERROR_RESPONSES = {
    400: {"model": ErrorResponse, "description": "Bad Request"},
    401: {"model": ErrorResponse, "description": "Unauthorized"},
    402: {"model": ErrorResponse, "description": "Payment Required"},
    403: {"model": ErrorResponse, "description": "Forbidden"},
    404: {"model": ErrorResponse, "description": "Not Found"},
    409: {"model": ErrorResponse, "description": "Conflict"},
    422: {"model": ErrorResponse, "description": "Validation Error"},
    429: {"model": ErrorResponse, "description": "Too Many Requests"},
    500: {"model": ErrorResponse, "description": "Internal Server Error"},
}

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
        data=None,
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
        data=None,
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
        api_version="v1",
        timestamp=datetime.now(timezone.utc).isoformat() + "Z",
        execution_time_ms=None,
    )

    response = ErrorResponse(
        code=422,
        message="Validation error",
        data=None,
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
        message=str(exc.detail),
        data=None,
        meta=meta,
    )
    return JSONResponse(status_code=exc.status_code, content=jsonable_encoder(response.dict()))