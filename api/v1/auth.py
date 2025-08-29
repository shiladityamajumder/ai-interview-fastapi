# api/v1/routes/auth.py

# =========================== #
#        Standard Imports     #
# =========================== #
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

# =========================== #
#       Internal Imports      #
# =========================== #
from core.config import settings
from core.database import get_db
from core.exceptions import ErrorResponse
from schemas.common import SuccessResponse
from schemas.user import OTPRequestSchema, OTPVerifySchema
from services.verification_token import request_otp_service, verify_otp_service

# =========================== #
#        Router Imports       #
# =========================== #
from fastapi import APIRouter, Depends, Request, status

# ========================== #
#         Router Setup        #
# ========================== #
prefix = settings.API_V1_STR
router = APIRouter(prefix=f"{prefix}/auth", tags=["auth"])


# *********** ========== Request OTP ========== ***********
@router.post(
    "/request",
    response_model=SuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Request OTP",
    response_description="Standard response with success message and code",
    responses={
        200: {
            "description": "OTP dispatched successfully",
            "content": {
                "application/json": {
                    "example": {
                        "success": True,
                        "status": "success",
                        "code": 200,
                        "message": "Check your email for OTP",
                        "data": {"detail": "OTP dispatched successfully"},
                        "meta": {
                            "request_id": "uuid",
                            "api_version": "v1",
                            "timestamp": "2025-08-28T17:23:02Z",
                            "execution_time_ms": 25,
                        },
                    }
                }
            },
        },
        422: {"model": ErrorResponse, "description": "Validation Error"},
        429: {"model": ErrorResponse, "description": "Too Many Requests"},
        500: {"model": ErrorResponse, "description": "Internal Server Error"},
    },
)
async def request_otp(
    payload: OTPRequestSchema,
    request: Request,
    db: AsyncSession = Depends(get_db),
    ) -> SuccessResponse:
    """
    Requests an OTP (One-Time Password) to be sent to a contact (email or phone).

    **Authentication Not Required**

    **Description:**
    This endpoint generates or updates an OTP token in the database and sends it to the specified contact via email or phone. A standardized success response is returned with metadata. Errors are returned for invalid contact values, rate-limiting, or server issues.

    **Request:**
    - Method: `POST`
    - Content-Type: `application/json`
    - Fields:
        - `contact_value` (string, required): Email address or phone number in E.164 format (e.g., +12345678901).

    **Response:**
    - On success: Returns a standardized success response with a confirmation message and metadata (request ID, timestamp, execution time).
    - On failure: Returns a standardized error response for validation errors (422), rate-limiting (429), or server errors (500).
    """
    return await request_otp_service(payload=payload, db=db, request=request)


# *********** ========== Verify OTP ========== ***********
@router.post(
    "/verify",
    response_model=SuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Verify OTP",
    response_description="Standard response for successful OTP verification",
    responses={
        200: {
            "description": "OTP verified successfully",
            "content": {
                "application/json": {
                    "example": {
                        "success": True,
                        "status": "success",
                        "code": 200,
                        "message": "OTP verification successful",
                        "data": {"detail": "Verification completed"},
                        "meta": {
                            "request_id": "uuid",
                            "api_version": "v1",
                            "timestamp": "2025-08-28T17:23:02Z",
                            "execution_time_ms": 25,
                        },
                    }
                }
            },
        },
        400: {"model": ErrorResponse, "description": "Invalid or Expired OTP"},
        422: {"model": ErrorResponse, "description": "Validation Error"},
        500: {"model": ErrorResponse, "description": "Internal Server Error"},
    },
)
async def verify_otp(
    payload: OTPVerifySchema,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> SuccessResponse:
    """
    Verifies an OTP (One-Time Password) sent to a contact (email or phone).
    
    **Authentication Not Required**    
    
    **Description:**
    This endpoint validates the provided OTP against an active, unverified token in the database.
    If successful, the token is marked as verified and deleted, and a standardized success response
    is returned with metadata. Errors are returned as standardized error responses with appropriate
    status codes and details.

    **Request:**
    - Method: `POST`
    - Content-Type: `application/json`
    - Fields:
        - `contact_value` (string, required): Email address or phone number in E.164 format (e.g., +12345678901).
        - `token` (string, required): The OTP token to verify (4-10 characters).

    **Response:**
    - On success: Returns a standardized success response with a confirmation message and metadata (request ID, timestamp, execution time).
    - On failure: Returns a standardized error response for invalid OTP (400), expired OTP (400), validation errors (422), or server errors (500).
    """
    return await verify_otp_service(payload=payload, db=db, request=request)