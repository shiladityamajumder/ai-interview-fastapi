# constants/models.py

# =========================== #
#      Standard Libraries     #
# =========================== #
from enum import Enum


# =========================== #
#       Enum Definitions      #
# =========================== #


# This file contains various enumerations used throughout the application in models to define constants.


# ! Used in models/user.py
class ContactTypeEnum(str, Enum):
    """Defines the types of contact methods used for verification."""
    EMAIL = "EMAIL"
    PHONE = "PHONE"


# ! Used in models/user.py
class RoleEnum(str, Enum):
    """Defines the various roles a user can have."""
    USER = "USER"
    ADMIN = "ADMIN"
    EDITOR = "EDITOR"
    MODERATOR = "MODERATOR"
    SUPERUSER = "SUPERUSER"


# ! Used in models/user.py
class ThemeEnum(str, Enum):
    """Defines the user's theme preference."""
    LIGHT = "LIGHT"
    DARK = "DARK"
    SYSTEM = "SYSTEM"