# services/verification_token.py

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session
from models.user import VerificationToken
from schemas.user import OTPRequestSchema, OTPVerifySchema, OTPMinimalSuccessOut
from schemas.common import create_success_response, StandardResponse, SuccessMeta
from constants.models import ContactTypeEnum
from core.exceptions import APIException
from fastapi import status
from constants.messages import AuthSuccess, AuthErrors, GenericMessages
from utils.emails import send_email_with_template
from datetime import datetime
from datetime import datetime, timezone
from uuid import uuid4
from fastapi import Request


# *********** ========== Request OTP Service ========== ***********
async def request_otp_service(payload: OTPRequestSchema, db: AsyncSession, request: Request) -> StandardResponse:
    contact_type: ContactTypeEnum = payload.contact_type
    contact_value: str = payload.contact_value
    request_id = getattr(request.state, "request_id", str(uuid4()))

    try:
        # Create or update token (respect 2-min rule)
        token = await VerificationToken.create_or_update_token(
            db=db,
            contact_type=contact_type,
            contact_value=contact_value,
            expires_in=10  # 10 minutes validity
        )
    except ValueError as ve:
        # Raised if token was requested too recently
        raise APIException(
            message=AuthErrors.OTP_ALREADY_SENT,
            code=status.HTTP_429_TOO_MANY_REQUESTS,
            errors=[{"field": "contact_value", "message": str(ve)}],
            request_id=request_id
        )
    except Exception as e:
        raise APIException(
            message=AuthErrors.OTP_GENERATION_FAILED,
            code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            errors=[{"field": "non_field_error","message": str(e)}],
            request_id=request_id
        )
    

    # Send OTP via email
    if contact_type == ContactTypeEnum.EMAIL:
        try:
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
        except Exception as e:
            raise APIException(
                message=AuthErrors.OTP_DELIVERY_FAILED,
                code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors=[{"field": "email", "message": str(e)}],
                request_id=request_id
            )            
    else:
        # Optional: add SMS sending logic for phone later
        print(f"Sending OTP {token.token} to phone: {contact_value}")

    # Build standardized success response
    meta = SuccessMeta(
        request_id=request_id,
        api_version="v1",
        timestamp=datetime.now(timezone.utc).isoformat() + "Z"
    )

    return StandardResponse(
        code=status.HTTP_200_OK,
        message=f"Check your {contact_type.value} for OTP",
        data={"detail": "OTP dispatched successfully"},
        meta=meta
    )


# *********** ========== Verify OTP Service ========== ***********
def verify_otp_service(payload: OTPVerifySchema, db: Session):
    try:
        contact_type = payload.contact_type
        contact_value = payload.contact_value
        token_str = payload.token

        result = VerificationToken.verify_otp(
            db=db,
            contact_type=contact_type,
            contact_value=contact_value,
            otp=token_str
        )

        # Result is a string when invalid or expired
        if isinstance(result, str):
            if result == "invalid":
                raise APIException(
                    message="OTP verification failed",
                    code=status.HTTP_400_BAD_REQUEST,
                    errors=[{"field": "token", "message": "Invalid OTP"}],
                )

            if result == "expired":
                raise APIException(
                    message="OTP expired",
                    code=status.HTTP_400_BAD_REQUEST,
                    errors=[{"field": "token", "message": "OTP has expired. Please request a new one."}],
                )

        # If verified, result is the token object → Hard delete it
        result.hard_delete(db)

        return create_success_response(
            code=status.HTTP_200_OK,
            message="OTP verification successful",
            data=OTPMinimalSuccessOut(detail="Verification completed").model_dump()
        )

    except APIException:
        raise

    except Exception as e:
        raise APIException(
            message="Failed to verify OTP",
            code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            errors=[{"message": str(e)}],
        )
