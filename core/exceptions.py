# core/exceptions.py


# =========================== #
#        Standard Imports     #
# =========================== #
from datetime import datetime, timezone
from typing import Any, List, Optional
from uuid import uuid4
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

# =========================== #
#        Router Imports       #
# =========================== #
from fastapi import HTTPException, Request, status


# * ================================================================
# *  HOW EXCEPTIONS & ERROR RESPONSES FLOW IN THIS PROJECT
# * ================================================================
# *
# * 1. Services or routers raise APIException (or FastAPI/Starlette exceptions).
# *    Example from a service:
# *        raise APIException(
# *            message="OTP already sent",
# *            code=429,
# *            errors=[{"field": "contact_value", "message": "Too many requests"}]
# *        )
# *
# * 2. FastAPI catches this and sends it to the right exception handler
# *    (registered in main.py with app.add_exception_handler).
# *
# * 3. The handler (e.g. api_exception_handler) takes the exception details
# *    and builds a structured ErrorResponse model:
# *        {
# *          "success": false,
# *          "status": "error",
# *          "code": 429,
# *          "message": "OTP already sent",
# *          "data": null,
# *          "meta": {
# *            "errors": [{"field": "contact_value", "message": "Too many requests"}],
# *            "request_id": "...",
# *            "api_version": "v1",
# *            "timestamp": "...",
# *            "execution_time_ms": 25
# *          }
# *        }
# *
# * 4. The ErrorResponse is returned as JSONResponse to the client.
# *
# * 5. In routers, DEFAULT_ERROR_RESPONSES is used so that OpenAPI docs
# *    (Swagger/Redoc) show the same consistent error schema.
# *
# * Summary:
# *    - Services/routers raise APIException (or other errors).
# *    - Exception handlers convert them into ErrorResponse.
# *    - Clients always see a consistent error format.
# * ================================================================


# -------------------------------
# Pydantic Schemas for Error
# -------------------------------
class ErrorDetail(BaseModel):
    """
    A Pydantic model representing detailed error information for API responses.

    This model is used to structure error details, typically for validation errors
    or API exceptions, providing the field causing the error (if applicable) and
    a descriptive error message.

    Attributes:
        field (Optional[str]): The name of the field associated with the error, if applicable.
                                None if the error is not tied to a specific field.
        message (str): A descriptive message explaining the error.
    """
    field: Optional[str]
    message: str


class ErrorMeta(BaseModel):
    """
    A Pydantic model representing metadata for API error responses.

    This model provides comprehensive error information, including a list of error details,
    a request identifier, API version, a UTC timezone-aware timestamp, and optional execution time.
    It is typically used to standardize error responses in API endpoints.

    Attributes:
        errors (List[ErrorDetail]): A list of error details describing specific issues encountered.
        request_id (Optional[str]): The unique identifier for the request, if available. Defaults to None.
        api_version (str): The API version used for the request. Defaults to "v1".
        timestamp (str): A UTC timezone-aware timestamp in ISO 8601 format with a "Z" suffix.
                            Automatically generated using the current UTC time.
        execution_time_ms (Optional[int]): The execution time of the request in milliseconds, if available.
                                            Defaults to None.
    """
    errors: List[ErrorDetail]
    request_id: Optional[str] = None
    api_version: str = "v1"
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat() + "Z")
    execution_time_ms: Optional[int] = None


class ErrorResponse(BaseModel):
    """
    A Pydantic model representing a standardized error response for API endpoints.

    This model structures error responses with a success flag, status, HTTP status code,
    error message, optional data (typically null for errors), and metadata. It is used
    to provide consistent error responses across the API, including detailed error information
    and request metadata.

    Attributes:
        success (bool): Indicates if the request was successful. Defaults to False for errors.
        status (str): The status of the response, set to "error" for error responses.
        code (int): The HTTP status code associated with the error (e.g., 400, 404).
        message (str): A human-readable message describing the error.
        data (Optional[Any]): Optional data associated with the response, typically null for errors.
        meta (ErrorMeta): Metadata containing detailed error information, request ID, API version,
                            timestamp, and execution time.

    Model Configuration:
        Includes a JSON schema example demonstrating a typical error response structure.
    """    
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
    """
    A custom exception class for API-specific errors, extending FastAPI's HTTPException.

    This class is used to raise standardized API exceptions with a message, HTTP status code,
    optional error details, and a request identifier. It ensures consistent error handling
    across the API, integrating with error response models like ErrorResponse and ErrorMeta.

    Attributes:
        message (str): A human-readable message describing the error.
        code (int): The HTTP status code for the error (default: 400 Bad Request).
        errors (List[dict]): A list of detailed error information, if applicable. Defaults to an empty list.
        request_id (str): A unique identifier for the request, generated using UUID4 if not provided.

    Args:
        message (str): The error message to be included in the response.
        code (int, optional): The HTTP status code. Defaults to status.HTTP_400_BAD_REQUEST.
        errors (Optional[List[dict]], optional): A list of error details. Defaults to None (empty list).
        request_id (Optional[str], optional): The request identifier. Defaults to a new UUID4 string.
    """    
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
def api_exception_handler(request: Request, exc: APIException) -> JSONResponse:
    """
    Handles API-specific exceptions raised by the application.

    This handler processes `APIException` instances, constructing a standardized
    `ErrorResponse` with detailed error metadata, including the error message,
    status code, and request ID. The response is returned as a JSON response with
    the appropriate HTTP status code.

    Args:
        request (Request): The incoming FastAPI request object.
        exc (APIException): The API exception instance containing error details.

    Returns:
        JSONResponse: A JSON response containing the standardized error structure
                        with the status code, message, and metadata.
    """    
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


def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    Handles uncaught exceptions in the application.

    This handler catches generic `Exception` instances that are not specifically handled
    elsewhere, returning a standardized `ErrorResponse` with a 500 Internal Server Error
    status code. The response includes a generic error message and metadata with the
    exception details.

    Args:
        request (Request): The incoming FastAPI request object.
        exc (Exception): The uncaught exception instance.

    Returns:
        JSONResponse: A JSON response with a 500 status code, containing the standardized
                        error structure with a generic message and metadata.
    """    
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
def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """
    Handles FastAPI request validation errors.

    This handler processes `RequestValidationError` instances raised due to invalid
    request data, extracting field-specific error details and constructing a standardized
    `ErrorResponse` with a 422 Unprocessable Entity status code. The response includes
    detailed error metadata, including field-specific errors and the request ID, if available.

    Args:
        request (Request): The incoming FastAPI request object.
        exc (RequestValidationError): The validation error instance containing error details.

    Returns:
        JSONResponse: A JSON response with a 422 status code, containing the standardized
                        error structure with field-specific errors and metadata.
    """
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
    return JSONResponse(status_code=422, content=jsonable_encoder(response.model_dump()))


# Handle Starlette HTTP exceptions (like 404, 405, etc.)
def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """
    Handles Starlette HTTP exceptions, such as 404 Not Found or 405 Method Not Allowed.

    This handler processes `StarletteHTTPException` instances, constructing a standardized
    `ErrorResponse` with the appropriate HTTP status code and error details. The response
    includes metadata with the error message and request ID, if available.

    Args:
        request (Request): The incoming FastAPI request object.
        exc (StarletteHTTPException): The Starlette HTTP exception instance containing error details.

    Returns:
        JSONResponse: A JSON response with the appropriate status code, containing the
                        standardized error structure with error details and metadata.
    """    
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
    return JSONResponse(status_code=exc.status_code, content=jsonable_encoder(response.model_dump()))