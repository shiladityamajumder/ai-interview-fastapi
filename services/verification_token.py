# services/verification_token.py

# =========================== #
#        Standard Imports     #
# =========================== #
from datetime import datetime, timezone
import time
from uuid import uuid4
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

# =========================== #
#       Internal Imports      #
# =========================== #
from constants.messages import AuthErrors, AuthSuccess, GenericMessages
from constants.models import ContactTypeEnum
from core.exceptions import APIException
from models.user import VerificationToken
from schemas.common import SuccessResponse, SuccessMeta
from schemas.user import OTPRequestSchema, OTPVerifySchema
from utils.emails import send_email_with_template

# =========================== #
#        Router Imports       #
# =========================== #
from fastapi import Request, status


# *********** ========== Request OTP Service ========== ***********
async def request_otp_service(payload: OTPRequestSchema, db: AsyncSession, request: Request) -> SuccessResponse:
    """
    Requests an OTP (One-Time Password) to be sent to a contact (email or phone).

    This service generates or updates an OTP token in the database and sends it to the provided contact.
    A standardized success response is returned with metadata, including the request ID and execution time.
    Errors are raised as `APIException` with appropriate error details and HTTP status codes.

    Args:
        payload (OTPRequestSchema): The schema containing the contact value for OTP dispatch.
        db (AsyncSession): The asynchronous database session for querying and updating tokens.
        request (Request): The FastAPI request object to extract the request ID.

    Returns:
        SuccessResponse: A standardized success response with a 200 status code, message, and metadata.

    Raises:
        APIException: If the OTP request is rate-limited (429) or fails for other reasons (500).
    """    
    start_time = time.time()
    contact_type: ContactTypeEnum = payload.contact_type
    contact_value: str = payload.contact_value
    request_id = getattr(request.state, "request_id", str(uuid4()))

    try:
        async with db.begin():  # Transaction block
            token = await VerificationToken.create_or_update_token(
                db=db,
                contact_type=contact_type,
                contact_value=contact_value,
                expires_in=10  # 10 minutes validity
            )

            # Send OTP via email
            if contact_type == ContactTypeEnum.EMAIL:
                send_email_with_template(
                    to_email=contact_value,
                    subject="Your One-Time Password (OTP)",
                    template_name="otp_email.html",
                    context={
                        "otp": token.token,
                        "contact_value": contact_value,
                        "current_year": datetime.now().year,
                        "logo_cid": "logo"
                    }
                )
            else:
                # Optional: add SMS sending logic for phone later
                print(f"Sending OTP {token.token} to phone: {contact_value}")
            
            # Build standardized success response
            meta = SuccessMeta(
                request_id=request_id,
                api_version="v1",
                timestamp=datetime.now(timezone.utc).isoformat() + "Z",
                execution_time_ms=int((time.time() - start_time) * 1000)
            )
            return SuccessResponse(
                code=status.HTTP_200_OK,
                message=f"Check your {contact_type.value} for OTP",
                data={"detail": "OTP dispatched successfully"},
                meta=meta
            )

    except APIException:
        raise

    except ValueError as ve:
        await db.rollback()
        raise APIException(
            message=AuthErrors.OTP_ALREADY_SENT,
            code=status.HTTP_429_TOO_MANY_REQUESTS,
            errors=[{"field": "contact_value", "message": str(ve)}],
            request_id=request_id,
            execution_time_ms=int((time.time() - start_time) * 1000)
        )
    except Exception as e:
        await db.rollback()
        raise APIException(
            message=AuthErrors.OTP_GENERATION_FAILED,
            code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            errors=[{"field": "non_field_error", "message": str(e)}],
            request_id=request_id,
            execution_time_ms=int((time.time() - start_time) * 1000)
        )


# *********** ========== Verify OTP Service ========== ***********
async def verify_otp_service(payload: OTPVerifySchema, db: AsyncSession, request: Request) -> SuccessResponse:
    """
    Verifies an OTP (One-Time Password) for a given contact (email or phone).

    This service validates the provided OTP against an active, unverified token in the database.
    If the OTP is valid, the token is marked as verified and deleted from the database.
    A standardized success response is returned with metadata, including the request ID and execution time.
    Errors are raised as `APIException` with appropriate error details and HTTP status codes.

    Args:
        payload (OTPVerifySchema): The schema containing the contact value and OTP token to verify.
        db (AsyncSession): The asynchronous database session for querying and updating tokens.
        request (Request): The FastAPI request object to extract the request ID.

    Returns:
        SuccessResponse: A standardized success response with a 200 status code, message, and metadata.

    Raises:
        APIException: If the OTP is invalid (400), expired (400), or verification fails for other reasons (500).
    """

    start_time = time.time()
    contact_type: ContactTypeEnum = payload.contact_type
    contact_value: str = payload.contact_value
    token_str: str = payload.token
    request_id = getattr(request.state, "request_id", str(uuid4()))    
    
    try:
        async with db.begin():  # Transaction block
            result = await VerificationToken.verify_otp(
                db=db,
                contact_type=contact_type,
                contact_value=contact_value,
                otp=token_str
            )

            # Handle invalid or expired OTP
            if isinstance(result, str):
                if result == "invalid":
                    raise APIException(
                        message=AuthErrors.OTP_INVALID,
                        code=status.HTTP_400_BAD_REQUEST,
                        errors=[{"field": "token", "message": "Invalid OTP"}],
                        request_id=request_id,
                        execution_time_ms=int((time.time() - start_time) * 1000)
                    )
                if result == "expired":
                    raise APIException(
                        message=AuthErrors.OTP_EXPIRED,
                        code=status.HTTP_400_BAD_REQUEST,
                        errors=[{"field": "token", "message": "OTP has expired. Please request a new one."}],
                        request_id=request_id,
                        execution_time_ms=int((time.time() - start_time) * 1000)
                    )

            # If verified, result is the token object → Hard delete it
            await result.hard_delete(db)

            # Build standardized success response
            meta = SuccessMeta(
                request_id=request_id,
                api_version="v1",
                timestamp=datetime.now(timezone.utc).isoformat() + "Z",
                execution_time_ms=int((time.time() - start_time) * 1000)
            )
            return SuccessResponse(
                code=status.HTTP_200_OK,
                message=AuthSuccess.OTP_VERIFIED,
                data={"detail": "OTP verification completed"},
                meta=meta
            )

    except APIException:
        raise

    except Exception as e:
        await db.rollback()
        raise APIException(
            message=AuthErrors.OTP_VERIFICATION_FAILED,
            code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            errors=[{"field": "non_field_error", "message": str(e)}],
            request_id=request_id,
            execution_time_ms=int((time.time() - start_time) * 1000)
        )