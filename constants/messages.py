# constants/messages.py

from gettext import gettext as _


# =============================== #
#         User Error Messages     #
# =============================== #
class UserErrors:
    PASSWORDS_DO_NOT_MATCH = _("Passwords do not match.")
    INVALID_USERNAME = _(
        "Username must only contain lowercase letters, numbers, underscores, hyphens, or dots."
    )
    USERNAME_EXISTS = _("A user with this username already exists.")
    EMAIL_EXISTS = _("A user with this email already exists.")
    PHONE_EXISTS = _("A user with this phone number already exists.")
    INVALID_PHONE_NUMBER = _("Invalid phone number format.")
    EMAIL_REQUIRED = _("Email is required.")
    PHONE_REQUIRED = _("Phone number is required.")
    USER_NOT_FOUND = _("User not found.")
    USER_ALREADY_VERIFIED = _("User is already verified.")
    ACCOUNT_DISABLED = _("Your account has been disabled.")
    ACCOUNT_NOT_ACTIVE = _("Your account is not active.")
    UNAUTHORIZED = _("You are not authorized to perform this action.")


# =============================== #
#        Authentication Errors    #
# =============================== #
class AuthErrors:
    INVALID_PASSWORD = _(
        "Password must be at least 8 characters long and contain at least one uppercase letter, one lowercase letter, one number, and one special character."
    )
    PASSWORD_REQUIRED = _("Password is required.")
    CURRENT_PASSWORD_REQUIRED = _("Current password is required.")
    NEW_PASSWORD_REQUIRED = _("New password is required.")
    CONFIRM_PASSWORD_REQUIRED = _("Confirm password is required.")
    INCORRECT_PASSWORD = _("Incorrect password.")
    PASSWORD_SAME_AS_OLD = _("New password cannot be the same as the current password.")
    INVALID_OTP = _("Invalid or expired OTP.")
    OTP_REQUIRED = _("OTP is required.")
    TOKEN_REQUIRED = _("Token is required.")
    REFRESH_TOKEN_INVALID = _("Invalid or expired refresh token.")
    SESSION_EXPIRED = _("Session has expired. Please log in again.")
    OTP_ALREADY_SENT = _("An OTP has already been sent recently. Please wait before requesting a new one.")
    OTP_GENERATION_FAILED = _("Failed to generate OTP. Please try again.")
    OTP_DELIVERY_FAILED = _("Failed to send OTP. Please try again.")


# =============================== #
#        Validation Errors        #
# =============================== #
class ValidationErrors:
    INVALID_DATA_FORMAT = _("Invalid data format.")
    VALIDATION_FAILED = _("Validation failed.")
    MISSING_FIELDS = _("One or more required fields are missing.")
    INVALID_ROLE = _("Invalid role.")
    INVALID_REQUEST = _("Invalid request.")
    INVALID_EMAIL_FORMAT = _("Invalid email format.")


# =============================== #
#        Success Messages         #
# =============================== #
class AuthSuccess:
    SIGNUP_SUCCESS = _("User registered successfully. Please verify your email or phone.")
    LOGIN_SUCCESS = _("Login successful.")
    LOGOUT_SUCCESS = _("Logout successful.")
    OTP_SENT = _("OTP sent successfully.")
    OTP_VERIFIED = _("OTP verified successfully.")
    PASSWORD_RESET_SUCCESS = _("Password reset successfully.")
    PASSWORD_CHANGED = _("Password changed successfully.")
    EMAIL_VERIFIED = _("Email verified successfully.")
    PHONE_VERIFIED = _("Phone number verified successfully.")
    TOKEN_REFRESHED = _("Token refreshed successfully.")


# =============================== #
#        Generic Messages         #
# =============================== #
class GenericMessages:
    UNEXPECTED_ERROR = _("An unexpected error occurred. Please try again later.")
    RESOURCE_NOT_FOUND = _("The requested resource was not found.")
    ACTION_SUCCESS = _("Action completed successfully.")
    TOO_MANY_REQUESTS = _("Too many requests. Please try again later.")
    SERVER_ERROR = _("Internal server error.")
