# schemas/user.py

# =========================== #
#        Standard Imports     #
# =========================== #
import re
import phonenumbers
from pydantic import BaseModel, Field, model_validator
from typing import Annotated, Optional

# =========================== #
#       Internal Imports      #
# =========================== #
from constants.models import ContactTypeEnum
from constants.validators import EMAIL_REGEX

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
    A Pydantic model for initiating an OTP (One-Time Password) request.

    This schema validates that the provided contact value is either a valid
    email address or a valid international phone number (E.164 format). 
    It rejects any other input.

    Validation:
        - Email must match RFC-5322 compliant regex.
        - Phone numbers are validated using Google's libphonenumber rules.
        - Emails are normalized to lowercase and stripped of whitespace.

    Attributes:
        contact_value (ContactValueType): The email address or phone number
                                            where the OTP will be sent.

    Properties:
        contact_type (ContactTypeEnum): The inferred type of contact (`EMAIL` or `PHONE`).
    """
    contact_value: ContactValueType

    @model_validator(mode="before")
    @classmethod
    def validate_contact_value(cls, values: dict):
        contact = values.get("contact_value")
        if not contact:
            return values

        contact = contact.strip()

        # Check if email
        if re.match(EMAIL_REGEX, contact):
            values["contact_value"] = contact.lower()
            return values

        # Check if phone number
        try:
            phone = phonenumbers.parse(contact, None)  # None → no default region
            if phonenumbers.is_valid_number(phone):
                # Store in canonical E.164 format (+1234567890)
                values["contact_value"] = phonenumbers.format_number(
                    phone, phonenumbers.PhoneNumberFormat.E164
                )
                return values
        except Exception:
            pass

        raise ValueError("Invalid contact_value: must be a valid email or phone number.")


    @property
    def contact_type(self) -> ContactTypeEnum:
        if re.match(EMAIL_REGEX, self.contact_value):
            return ContactTypeEnum.EMAIL
        return ContactTypeEnum.PHONE


class OTPVerifySchema(BaseModel):
    """
    A Pydantic model for verifying an OTP (One-Time Password).

    This schema is used when a client submits an OTP for verification.
    The `contact_type` is inferred from the `contact_value`.

    Validation:
        - `contact_value` must be a valid email or international phone number.
        - `token` must be a string between 4 and 10 characters.
        - Emails are normalized to lowercase and stripped of whitespace.
        - Phone numbers are validated against Google's libphonenumber rules and
            normalized into E.164 format (e.g., +14155552671).

    Attributes:
        contact_value (ContactValueType): The email address or phone number
                                            associated with the OTP.
        token (OTPTokenType): The OTP token provided by the user for verification.

    Properties:
        contact_type (ContactTypeEnum): The inferred type of contact (`EMAIL` or `PHONE`).
    """
    contact_value: ContactValueType
    token: OTPTokenType

    @model_validator(mode="before")
    @classmethod
    def validate_contact_value(cls, values: dict):
        contact = values.get("contact_value")
        if not contact:
            return values

        contact = contact.strip()

        # Check if email
        if re.match(EMAIL_REGEX, contact):
            values["contact_value"] = contact.lower()
            return values

        # Check if phone number
        try:
            phone = phonenumbers.parse(contact, None)  # No default region → must include country code
            if phonenumbers.is_valid_number(phone):
                values["contact_value"] = phonenumbers.format_number(
                    phone, phonenumbers.PhoneNumberFormat.E164
                )
                return values
        except Exception:
            pass

        raise ValueError("Invalid contact_value: must be a valid email or phone number.")

    @property
    def contact_type(self) -> ContactTypeEnum:
        if re.match(EMAIL_REGEX, self.contact_value):
            return ContactTypeEnum.EMAIL
        return ContactTypeEnum.PHONE