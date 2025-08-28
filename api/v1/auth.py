# api/v1/routes/auth.py

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from core.database import get_db
from schemas.user import (
    OTPRequestSchema,
    OTPVerifySchema,
    OTPMinimalSuccessOut,
)
from schemas.common import StandardResponse
from core.exceptions import DEFAULT_ERROR_RESPONSES
from services.verification_token import request_otp_service, verify_otp_service
from fastapi import Request

router = APIRouter(prefix="/otp", responses=DEFAULT_ERROR_RESPONSES)


# *********** ========== Request OTP ========== ***********
@router.post(
    "/request",
    response_model=StandardResponse,
    status_code=status.HTTP_200_OK,
    summary="Request OTP",
    response_description="Standard response with success message and code",
    responses=DEFAULT_ERROR_RESPONSES,
)
async def request_otp(
    payload: OTPRequestSchema,
    request: Request,
    db: AsyncSession = Depends(get_db),
    ) -> StandardResponse:
    """
    Request an OTP to be sent to a contact (email or phone).

    Returns:
        A standardized response with status and message.
    """
    return await request_otp_service(payload=payload, db=db, request=request)


# *********** ========== Verify OTP ========== ***********
@router.post(
    "/verify",
    response_model=OTPMinimalSuccessOut,
    status_code=status.HTTP_200_OK,
    summary="Verify OTP",
    response_description="Standard response for successful OTP verification"
)
async def verify_otp(
    payload: OTPVerifySchema,
    db: Session = Depends(get_db)
    ) -> OTPMinimalSuccessOut:
    """
    Verify the OTP sent to a contact (email or phone).

    Returns:
        A standardized response with status and message.
    """
    return verify_otp_service(payload=payload, db=db)
