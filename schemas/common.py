# schemas/common.py

# =========================== #
#        Standard Imports     #
# =========================== #
from datetime import datetime, timezone
from typing import Any, List, Optional
from uuid import uuid4
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel


# * ================================================================
# *  HOW SUCCESS RESPONSES FLOW IN THIS PROJECT
# * ================================================================
# *
# * 1. When a service (like request_otp_service) finishes its work
# *    without errors, it needs to return a standardized response.
# *
# * 2. The service builds a SuccessResponse object. This includes:
# *       - success = True
# *       - status = "success"
# *       - code = HTTP status code (e.g., 200, 201)
# *       - message = short human-readable message
# *       - data = actual payload (dict, list, etc.)
# *       - meta = extra info (request_id, api_version, timestamp, execution_time)
# *
# * 3. The metadata is built using SuccessMeta:
# *       - pagination info (if needed, for lists)
# *       - request_id (unique per request, helps with tracing)
# *       - api_version (default "v1")
# *       - timestamp (ISO UTC format with "Z")
# *       - execution_time_ms (how long request took)
# *
# * 4. In routers, the response_model=SuccessResponse ensures that
# *    OpenAPI docs (Swagger/Redoc) show the correct success schema.
# *
# *
# * Example returned to client:
# *   {
# *     "success": true,
# *     "status": "success",
# *     "code": 200,
# *     "message": "Check your email for OTP",
# *     "data": {"detail": "OTP dispatched successfully"},
# *     "meta": {
# *       "request_id": "uuid",
# *       "api_version": "v1",
# *       "timestamp": "2025-08-28T17:23:02Z",
# *       "execution_time_ms": 25
# *     }
# *   }
# *
# * Summary:
# *   - Services build SuccessResponse (or use helper).
# *   - Routers document it with response_model.
# *   - Clients always see a consistent success format.
# * ================================================================


# -------------------------------
# Pydantic Schemas for Success
# -------------------------------
class Pagination(BaseModel):
    """
    A Pydantic model representing pagination metadata for API responses.

    This model structures pagination details for API endpoints that return paginated data,
    including total item count, page count, current page, limit, offset, and whether more
    pages are available.

    Attributes:
        total_count (int): The total number of items in the dataset.
        page_count (int): The total number of pages based on the limit.
        current_page (int): The current page number.
        limit (int): The maximum number of items per page.
        offset (int): The starting index of the current page.
        has_next (bool): Indicates whether there is a next page available.
    """    
    total_count: int
    page_count: int
    current_page: int
    limit: int
    offset: int
    has_next: bool


class SuccessMeta(BaseModel):
    """
    A Pydantic model representing metadata for successful API responses.

    This model provides metadata for successful API responses, including optional pagination
    details, a request identifier, API version, a UTC timezone-aware timestamp, and optional
    execution time. It is used to standardize metadata in success responses.

    Attributes:
        pagination (Optional[Pagination]): Pagination details, if applicable. Defaults to None.
        request_id (Optional[str]): The unique identifier for the request, if available. Defaults to None.
        api_version (str): The API version used for the request. Defaults to "v1".
        timestamp (str): A UTC timezone-aware timestamp in ISO 8601 format with a "Z" suffix.
                            Automatically generated using the current UTC time.
        execution_time_ms (Optional[int]): The execution time of the request in milliseconds, if available.
                                            Defaults to None.
    """
    pagination: Optional[Pagination] = None
    request_id: Optional[str] = None
    api_version: str = "v1"
    timestamp: str = datetime.now(timezone.utc).isoformat() + "Z"
    execution_time_ms: Optional[int] = None


class SuccessResponse(BaseModel):
    """
    A Pydantic model for standardized API success responses.

    This model structures successful API responses with a success flag, status, HTTP status code,
    message, optional data, and metadata. It serves as a unified response format for all successful
    endpoint responses, ensuring consistency across the API.

    Attributes:
        success (bool): Indicates if the request was successful. Defaults to True.
        status (str): The status of the response, set to "success" for successful responses.
        code (int): The HTTP status code associated with the response (e.g., 200, 201).
        message (str): A human-readable message describing the result.
        data (Optional[Any]): Optional data returned by the endpoint (e.g., list, dict, or other types).
        meta (SuccessMeta): Metadata containing pagination, request ID, API version, timestamp,
                            and execution time.
    """
    success: bool = True
    status: str = "success"
    code: int
    message: str
    data: Optional[Any] = None
    meta: SuccessMeta