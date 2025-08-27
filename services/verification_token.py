# services/verification_token.py

from sqlalchemy.orm import Session
from models.user import VerificationToken
from schemas.user import OTPRequestSchema, OTPVerifySchema, OTPMinimalSuccessOut
from schemas.common import create_success_response
from constants.models import ContactTypeEnum
from core.exceptions import APIException
from fastapi import status
from constants.messages import AuthSuccess, AuthErrors, GenericMessages
from utils.emails import send_email_with_template
from datetime import datetime


# *********** ========== Request OTP Service ========== ***********
def request_otp_service(payload: OTPRequestSchema, db: Session):
    try:
        contact_type: ContactTypeEnum = payload.contact_type
        contact_value: str = payload.contact_value

        # Create or update token (respect 2-min rule)
        token = VerificationToken.create_or_update_token(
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

        return create_success_response(
            code=status.HTTP_200_OK,
            message=f"Check your {contact_type.value} for OTP",
            data=OTPMinimalSuccessOut(detail="OTP dispatched successfully").model_dump()
        )

    except ValueError as ve:
        # Raised when OTP was already sent within 2 minutes
        raise APIException(
            message="OTP already sent recently. Please wait before requesting again.",
            code=status.HTTP_429_TOO_MANY_REQUESTS,
            errors=[{"field": "contact_value", "message": str(ve)}],
        )

    except Exception as e:
        raise APIException(
            message="Failed to generate OTP",
            code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            errors=[{"message": str(e)}],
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
