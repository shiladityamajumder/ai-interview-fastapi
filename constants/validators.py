# constants/validators.py


# This file contains various validators used throughout the application to ensure data integrity and correctness.


# ============================= #
#          Regex Patterns       #
# ============================= #

# Password must be at least 8 characters, with one uppercase, one lowercase, one number, one special char
PASSWORD_REGEX = (
    r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[@$!%*?&])[A-Za-z\d@$!%*?&]{8,}$"
)

# Username: lowercase letters, numbers, underscores, dots, hyphens only
USERNAME_REGEX = r"^[a-z0-9_.-]+$"

# Email: standard RFC-5322 compliant pattern
EMAIL_REGEX = (
    r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
)

# Phone: 10-digit Indian mobile numbers (starts with 6-9)
PHONE_REGEX = r"^[6-9]\d{9}$"

# OTP: 6-digit number
OTP_REGEX = r"^\d{6}$"