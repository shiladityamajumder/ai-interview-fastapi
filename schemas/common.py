# schemas/common.py

from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel
from typing import Any, List, Optional
from uuid import uuid4
from datetime import datetime, timezone

# -------------------------------
# Pydantic Schemas for Success
# -------------------------------
class Pagination(BaseModel):
    total_count: int
    page_count: int
    current_page: int
    limit: int
    offset: int
    has_next: bool

class SuccessMeta(BaseModel):
    """
    Pydantic model for success response metadata with UTC timezone-aware timestamp.
    """
    pagination: Optional[Pagination] = None
    request_id: Optional[str] = None
    api_version: str = "v1"
    timestamp: str = datetime.now(timezone.utc).isoformat() + "Z"
    execution_time_ms: Optional[int] = None

class SuccessResponse(BaseModel):
    """
    Pydantic model for standardized API success responses.
    """
    success: bool = True
    status: str = "success"
    code: int
    message: str
    data: Optional[Any] = None
    meta: SuccessMeta

# -------------------------------
# Helper Function for Success Response
# -------------------------------
def create_success_response(
    code: int,
    message: str,
    data: Optional[Any] = None,
    pagination: Optional[dict] = None,
    request_id: Optional[str] = None,
    api_version: str = "v1",
    execution_time_ms: Optional[int] = None
) -> JSONResponse:
    """
    Create a standardized success response with flexible data and optional pagination.
    
    Args:
        code: HTTP status code (e.g., 200, 201)
        message: Human-readable success message
        data: Any data to include (list, dict, string, etc.)
        pagination: Optional pagination details as a dict
        request_id: Optional request ID (UUID)
        api_version: API version (defaults to "v1")
        execution_time_ms: Optional execution time in milliseconds
    
    Returns:
        JSONResponse with the formatted success response
    """
    meta = SuccessMeta(
        pagination=Pagination(**pagination) if pagination else None,
        request_id=request_id or str(uuid4()),
        api_version=api_version,
        timestamp=datetime.now(timezone.utc).isoformat() + "Z",
        execution_time_ms=execution_time_ms
    )
    response = SuccessResponse(
        code=code,
        message=message,
        data=data,
        meta=meta
    )
    return JSONResponse(
        status_code=code,
        content=jsonable_encoder(response.model_dump())
    )


class StandardResponse(BaseModel):
    """
    Unified success response for all endpoints.
    """    
    success: bool = True
    status: str = "success"
    code: int
    message: str
    data: Optional[Any] = None
    meta: SuccessMeta

    model_config = {
        "json_schema_extra": {
            "example": {
                "success": True,
                "status": "success",
                "code": 200,
                "message": "Some Readable Success Message",
                "data": {
                    "result": [
                        {
                            "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
                            "...": "some data",
                            "created_at": "2025-08-21T08:05:50.330Z",
                            "last_modified_at": "2025-08-21T08:05:50.330Z",
                            "is_active": True
                        }
                    ]
                },
                "meta": {
                    "pagination": {
                        "total_count": 31,
                        "page_count": 4,
                        "current_page": 1,
                        "limit": 10,
                        "offset": 0,
                        "has_next": True
                    },
                    "request_id": "e4a1c9b0-45ef-4fd1-9f89-23de42c13b90",
                    "api_version": "v1",
                    "timestamp": "2025-08-21T08:05:50.330Z",
                    "execution_time_ms": 12
                }
            }
        }
    }
