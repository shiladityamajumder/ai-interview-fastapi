# schemas/user.py

from typing import Annotated, Optional
from pydantic import BaseModel, Field, model_validator
from constants.models import ContactTypeEnum
from constants.validators import EMAIL_REGEX
import re

# ============================= #
#         FIELD TYPES           #
# ============================= #

ContactValueType = Annotated[
    str,
    Field(
        min_length=5,
        max_length=100,
        strip_whitespace=True,
        description="Email or phone number"
    )
]

OTPTokenType = Annotated[
    str,
    Field(
        min_length=4,
        max_length=10,
        strip_whitespace=True,
        description="OTP token"
    )
]

# ============================= #
#         REQUEST SCHEMAS       #
# ============================= #

class OTPRequestSchema(BaseModel):
    """
    Schema for requesting OTP.
    Only `contact_value` is provided.
    The backend infers `contact_type`.
    """
    contact_value: ContactValueType

    @model_validator(mode="before")
    @classmethod
    def normalize_contact_value(cls, values: dict):
        contact = values.get("contact_value")
        if contact and re.match(EMAIL_REGEX, contact):
            values["contact_value"] = contact.lower().strip()
        return values

    @property
    def contact_type(self) -> ContactTypeEnum:
        if re.match(EMAIL_REGEX, self.contact_value):
            return ContactTypeEnum.EMAIL
        return ContactTypeEnum.PHONE


class OTPVerifySchema(BaseModel):
    """
    Schema for verifying OTP.
    Requires `contact_value` and `token`.
    `contact_type` is inferred internally.
    """
    contact_value: ContactValueType
    token: OTPTokenType

    @model_validator(mode="before")
    @classmethod
    def normalize_contact_value(cls, values: dict):
        contact = values.get("contact_value")
        if contact and re.match(EMAIL_REGEX, contact):
            values["contact_value"] = contact.lower().strip()
        return values

    @property
    def contact_type(self) -> ContactTypeEnum:
        if re.match(EMAIL_REGEX, self.contact_value):
            return ContactTypeEnum.EMAIL
        return ContactTypeEnum.PHONE


# ============================= #
#        RESPONSE SCHEMAS       #
# ============================= #

class OTPMinimalSuccessOut(BaseModel):
    """
    Minimal response payload for OTP endpoints.
    Useful when no extra data is needed beyond success.
    """
    detail: Optional[str] = "Operation completed successfully"



# from schemas.common import create_success_response
# from schemas.otp import OTPMinimalSuccessOut

# # Example for OTP request
# return create_success_response(
#     code=200,
#     message="OTP sent successfully",
#     data=OTPMinimalSuccessOut(detail="OTP has been dispatched").model_dump()
# )

# # Example for OTP verify
# return create_success_response(
#     code=200,
#     message="OTP verified successfully",
#     data=OTPMinimalSuccessOut(detail="Verification complete").model_dump()
# )
