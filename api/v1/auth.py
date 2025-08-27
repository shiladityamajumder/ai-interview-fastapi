# api/v1/routes/auth.py

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from core.database import get_db
from schemas.user import (
    OTPRequestSchema,
    OTPVerifySchema,
    OTPRequestResponse,
    OTPVerifyResponse
)
from services.verification_token import request_otp_service, verify_otp_service

router = APIRouter(prefix="/otp", tags=["OTP"])


# *********** ========== Request OTP ========== ***********
@router.post(
    "/request",
    response_model=OTPRequestResponse,
    status_code=status.HTTP_200_OK,
    summary="Request OTP",
    response_description="Standard response with success message and code"
)
async def request_otp(
    payload: OTPRequestSchema,
    db: Session = Depends(get_db)
    ) -> OTPRequestResponse:
    """
    Request an OTP to be sent to a contact (email or phone).

    Returns:
        A standardized response with status and message.
    """
    return request_otp_service(payload=payload, db=db)


# *********** ========== Verify OTP ========== ***********
@router.post(
    "/verify",
    response_model=OTPVerifyResponse,
    status_code=status.HTTP_200_OK,
    summary="Verify OTP",
    response_description="Standard response for successful OTP verification"
)
async def verify_otp(
    payload: OTPVerifySchema,
    db: Session = Depends(get_db)
    ) -> OTPVerifyResponse:
    """
    Verify the OTP sent to a contact (email or phone).

    Returns:
        A standardized response with status and message.
    """
    return verify_otp_service(payload=payload, db=db)
