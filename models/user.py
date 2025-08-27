# =========================== #
#      Standard Libraries     #
# =========================== #
import json
import uuid
import random
import jwt
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

# =========================== #
#     Third-Party Libraries   #
# =========================== #
from passlib.context import CryptContext
from sqlalchemy import (
    Column,
    String,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    CheckConstraint,
    Index,
    text
)
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID, VARCHAR, ENUM
from sqlalchemy.orm import Session
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

# =========================== #
#     Internal App Imports    #
# =========================== #
from core.database import Base
from core.config import settings
from core.logging import get_logger
from constants.models import ContactTypeEnum, RoleEnum, ThemeEnum


# =========================== #
#     Logger & Encryption     #
# =========================== #

# Logger for this module
logger = get_logger("models.user")

# Password hashing context using bcrypt
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# =========================== #
#      Security Settings      #
# =========================== #
SECRET_KEY = settings.SECRET_KEY
ALGORITHM = settings.ALGORITHM
ACCESS_TOKEN_EXPIRE_MINUTES = settings.ACCESS_TOKEN_EXPIRE_MINUTES
REFRESH_TOKEN_EXPIRE_DAYS = settings.REFRESH_TOKEN_EXPIRE_DAYS


# *********** ========== Tables for authentications ========== ***********
# ? The VerificationToken model is used to store OTP tokens for email or phone verification.
# ? It includes fields for the contact type (email or phone), contact value, token,
# ? verification status, expiration time, and other metadata.
class VerificationToken(Base):
    __tablename__ = "verification_tokens"
    
    # Primary Identity
    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        index=True,
        comment="Unique identifier for the verification token"
    )

    # Verification Details
    contact_type = Column(
        SQLEnum(ContactTypeEnum, name="contact_type_enum"), 
        nullable=False,
        comment="Type of contact (email or phone)"
    )
    contact_value = Column(
        VARCHAR(255),
        nullable=False,
        comment="Email address or phone number"
    )
    token = Column(
        VARCHAR(6),
        nullable=False,
        comment="One-time password (OTP) for verification"
    )
    is_verified = Column(
        Boolean,
        default=False,
        nullable=False,
        comment="Indicates if the token has been verified"
    )
    expires_at = Column(
        DateTime(timezone=True),
        nullable=False,
        comment="Expiration timestamp for the token"
    )


    # Default Fields
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        comment="Timestamp when the token was created"
    )
    last_modified_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
        comment="Timestamp when the token was last modified"
    )
    is_active = Column(
        Boolean,
        default=True,
        nullable=False,
        comment="Indicates if the token is active"
    )

    # PostgreSQL-specific table arguments
    __table_args__ = (
        Index(
            "ix_verification_tokens_contact",
            "contact_type",
            "contact_value",
            postgresql_where=text("is_active = TRUE AND is_verified = FALSE")
        ),
        {
            "comment": "Stores OTP tokens for email or phone verification"
        }
    )

    def __repr__(self):
        return f"<VerificationToken (id={self.id}, contact_type={self.contact_type}, contact_value={self.contact_value})>"

    def is_expired(self) -> bool:
        """Check if the token has expired."""
        now = datetime.now(timezone.utc)
        return now > self.expires_at

    def soft_delete(self):
        """Marks the token as inactive."""
        self.is_active = False
        self.last_modified_at = datetime.now(timezone.utc)

    def hard_delete(self, db: Session):
        """Permanently deletes the token from the database."""
        db.delete(self)
        db.commit()

    @staticmethod
    def generate_otp(length: int = 6) -> str:
        """Generates a random numeric OTP of given length."""
        return ''.join(secrets.choice('0123456789') for _ in range(length))

    @classmethod
    def create_or_update_token(
        cls,
        db: Session,
        contact_type: str,
        contact_value: str,
        expires_in: int = 10
    ) -> "VerificationToken":
        """
        Creates or updates a token for a contact. Prevents resending if <2 minutes old.
        """
        existing = cls.get_active_token_for_contact(db, contact_type, contact_value)
        now = datetime.now(timezone.utc)

        if existing:
            if existing.created_at.tzinfo is None:
                existing.created_at = existing.created_at.replace(tzinfo=timezone.utc)

            delta = now - existing.created_at
            if delta < timedelta(minutes=2):
                raise ValueError("OTP already sent. Please wait 2 minutes before requesting again.")

            # Update existing token using raw SQL
            new_token = cls.generate_otp()
            result = db.execute(
                text("""
                    UPDATE verification_tokens
                    SET token = :token,
                        expires_at = :expires_at,
                        created_at = :created_at,
                        last_modified_at = :last_modified_at
                    WHERE id = :id
                    RETURNING id, contact_type, contact_value, token, is_verified, 
                                expires_at, created_at, last_modified_at, is_active
                """),
                {
                    "id": str(existing.id),
                    "token": new_token,
                    "expires_at": now + timedelta(minutes=expires_in),
                    "created_at": now,
                    "last_modified_at": now
                }
            )
            row = result.fetchone()
            db.commit()
            return cls(
                id=row["id"],
                contact_type=row["contact_type"],
                contact_value=row["contact_value"],
                token=row["token"],
                is_verified=row["is_verified"],
                expires_at=row["expires_at"],
                created_at=row["created_at"],
                last_modified_at=row["last_modified_at"],
                is_active=row["is_active"]
            )

        # Create new token using raw SQL
        new_id = uuid.uuid4()
        new_token = cls.generate_otp()
        result = db.execute(
            text("""
                INSERT INTO verification_tokens (
                    id, contact_type, contact_value, token, is_verified, 
                    expires_at, created_at, last_modified_at, is_active
                ) VALUES (
                    :id, :contact_type, :contact_value, :token, :is_verified,
                    :expires_at, :created_at, :last_modified_at, :is_active
                )
                RETURNING id, contact_type, contact_value, token, is_verified, 
                            expires_at, created_at, last_modified_at, is_active
            """),
            {
                "id": new_id,
                "contact_type": contact_type,
                "contact_value": contact_value,
                "token": new_token,
                "is_verified": False,
                "expires_at": now + timedelta(minutes=expires_in),
                "created_at": now,
                "last_modified_at": now,
                "is_active": True
            }
        )
        row = result.fetchone()
        db.commit()
        return cls(
            id=row["id"],
            contact_type=row["contact_type"],
            contact_value=row["contact_value"],
            token=row["token"],
            is_verified=row["is_verified"],
            expires_at=row["expires_at"],
            created_at=row["created_at"],
            last_modified_at=row["last_modified_at"],
            is_active=row["is_active"]
        )

    @classmethod
    def verify_otp(cls, db: Session, contact_type: str, contact_value: str, otp: str) -> str:
        """
        Validates OTP. Returns:
        - "verified" if correct and not expired
        - "invalid" if not matching
        - "expired" if expired
        """
        token = cls.get_active_token_for_contact(db, contact_type, contact_value)
        if not token:
            return "invalid"

        if token.token != otp:
            return "invalid"

        if token.is_expired():
            token.soft_delete(db)
            return "expired"

        # Mark token as verified using ORM for single-row update
        token.is_verified = True
        token.last_modified_at = datetime.now(timezone.utc)
        db.commit()

        # Cleanup other tokens using raw SQL
        db.execute(
            text("""
                DELETE FROM verification_tokens
                WHERE contact_type = :contact_type
                AND contact_value = :contact_value
                AND id != :token_id
            """),
            {
                "contact_type": contact_type,
                "contact_value": contact_value,
                "token_id": str(token.id)
            }
        )
        db.commit()

        return "verified"

    @classmethod
    def get_active_token_for_contact(
        cls, db: Session, contact_type: str, contact_value: str
    ) -> Optional["VerificationToken"]:
        """Retrieve the most recent active, unverified token for a contact."""
        return db.query(cls).filter(
            cls.contact_type == contact_type,
            cls.contact_value == contact_value,
            cls.is_active == True,
            cls.is_verified == False
        ).order_by(cls.created_at.desc()).first()

    @classmethod
    def deactivate_all_previous_tokens(cls, db: Session, contact_type: str, contact_value: str):
        """Soft-deletes all previous active tokens."""
        db.execute(
            text("""
                UPDATE verification_tokens
                SET is_active = FALSE, last_modified_at = :now
                WHERE contact_type = :contact_type
                AND contact_value = :contact_value
                AND is_active = TRUE
                AND is_verified = FALSE
            """),
            {
                "contact_type": contact_type,
                "contact_value": contact_value,
                "now": datetime.now(timezone.utc)
            }
        )
        db.commit()


# # ? The User model is used to store user information in the database.
# # ? It includes fields for the user's username, email, full name, password, and other details.
# # ? The model also includes methods for password hashing, token generation, and other user-related operations. 
# class User(Base):
#     __tablename__ = "users"

#     # Primary Identity
#     id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
#     username = Column(String(150), unique=True, index=True, nullable=False)

#     # Email login
#     email = Column(String(255), unique=True, index=True, nullable=True)
    
#     # Phone login
#     country_code = Column(String(5), nullable=True)
#     phone_number = Column(String(20), nullable=True)
    
#     # Auth
#     password = Column(String, nullable=False)
#     role = Column(SQLEnum(RoleEnum, name="role_enum"), nullable=False, default=RoleEnum.USER)
#     is_verified = Column(Boolean, default=False)
    
#     # Activity & Tracking
#     last_login = Column(DateTime(timezone=True), nullable=True)
#     date_joined = Column(DateTime(timezone=True), server_default=func.utcnow())
#     deleted_at = Column(DateTime(timezone=True), nullable=True)

#     # Default Fields
#     created_at = Column(DateTime(timezone=True), server_default=func.utcnow())
#     last_modified_at = Column(DateTime(timezone=True), onupdate=func.utcnow())
#     is_active = Column(Boolean, default=True)

#     # Permissions
#     is_superuser = Column(Boolean, default=False)
#     is_staff = Column(Boolean, default=False)
    
#     # Profile
#     full_name = Column(String(255), index=True, nullable=False)
#     address = Column(String(255), nullable=True)
#     city = Column(String(100), nullable=True)
#     state = Column(String(100), nullable=True)
#     zip_code = Column(String(20), nullable=True)
#     country = Column(String(100), nullable=True)
#     profile_picture = Column(String(255), nullable=True)
#     bio = Column(String(500), nullable=True)

#     # Preferences
#     is_push_notification_enabled = Column(Boolean, default=True)
#     is_email_notification_enabled = Column(Boolean, default=True)
#     is_sms_notification_enabled = Column(Boolean, default=True)   
#     preferred_language = Column(String(10), nullable=True)  # e.g., 'en', 'es'
#     timezone = Column(String(50), nullable=True)  # e.g., 'Asia/Kolkata'
#     theme_preference = Column(SQLEnum(ThemeEnum, name="theme_enum"), nullable=False, default=ThemeEnum.SYSTEM)

#     # Security
#     failed_login_attempts = Column(Integer, default=0)
#     account_locked_until = Column(DateTime(timezone=True), nullable=True)
#     last_password_change = Column(DateTime(timezone=True), nullable=True)

#     # Extensibility
#     user_metadata = Column(String, nullable=True)  # JSON string for custom data

#     # Audit trail
#     created_by_id = Column(String, ForeignKey("users.id"), nullable=True)
#     created_by = relationship("User", remote_side=[id], backref="created_users")
    
#     # Relationships
#     tokens = relationship("Token", back_populates="user", cascade="all, delete-orphan")
#     sessions = relationship("Session", back_populates="user", cascade="all, delete-orphan")

#     __table_args__ = (
#         CheckConstraint(
#             "(email IS NOT NULL OR (country_code IS NOT NULL AND phone_number IS NOT NULL))",
#             name="check_email_or_phone_required"
#         ),
#         # Combined unique index for phone login
#         Index("uq_phone_combination", "country_code", "phone_number", unique=True),
#     )

#     def __repr__(self):
#         return f"<User (id={self.id}, username={self.username}, email={self.email})>"

#     def set_password(self, password: str) -> None:
#         """Hashes and sets the user's password."""
#         self.password = pwd_context.hash(password)

#     def verify_password(self, password: str) -> bool:
#         """Verifies a plain password against the hashed password."""
#         try:
#             return pwd_context.verify(password, self.password)
#         except Exception as e:
#             logger.error(f"Password verification failed: {str(e)}")
#             return False

#     def update_last_login(self) -> None:
#         """Updates the last login timestamp."""
#         self.last_login = datetime.now(timezone.utc)
    
#     def lock_account(self, duration_minutes: int = 30):
#         self.account_locked_until = datetime.now(timezone.utc) + timedelta(minutes=duration_minutes)

#     def generate_access_token(self) -> str:
#         """Generates an access token for the user."""
#         payload = {
#             "token_type": "access",
#             "sub": self.username,
#             "user_id": self.id,
#             "exp": datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
#             "iat": datetime.now(timezone.utc),
#             "jti": str(uuid.uuid4()),
#         }
#         logger.info(f"Creating access token for user: {self.username}")
#         return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

#     def generate_refresh_token(self, db, session_id: str) -> str:
#         """Generates a refresh token and invalidates the previous one."""
#         issued_at = datetime.now(timezone.utc)
#         expires_at = issued_at + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
#         jti = str(uuid.uuid4())

#         payload = {
#             "token_type": "refresh",
#             "sub": self.username,
#             "user_id": self.id,
#             "exp": expires_at,
#             "iat": issued_at,
#             "jti": jti,
#         }
#         refresh_token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

#         # Invalidate old refresh tokens
#         db.query(Token).filter(Token.user_id == self.id, Token.token_type == "refresh").update({"is_blacklisted": True})
#         db.commit()

#         # Save the token to the database
#         token_entry = Token(
#             user_id=self.id,
#             session_id=session_id,
#             token=refresh_token,
#             token_type="refresh",
#             jti=jti,
#             issued_at=issued_at,
#             expires_at=expires_at
#         )
#         db.add(token_entry)
#         db.commit()
#         logger.info(f"Creating refresh token for user: {self.username}")
#         return refresh_token

#     def revoke_all_tokens(self, db):
#         """Revokes all active tokens for the user."""
#         db.query(Token).filter(Token.user_id == self.id, Token.is_active == True).update({"is_blacklisted": True, "is_active": False})
#         db.commit()
#         logger.info(f"Revoked all tokens for user: {self.username}")

#     @staticmethod
#     def verify_access_token(token: str):
#         """Verifies if the token is an access token and returns the payload."""
#         try:
#             payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
#             if payload.get("token_type") != "access":
#                 logger.warning("Invalid token type: Expected access token")
#                 return None
#             return payload
#         except jwt.ExpiredSignatureError:
#             logger.warning("Access token has expired")
#             return None
#         except jwt.JWTError as e:
#             logger.error(f"Token decoding failed: {str(e)}")
#             return None

#     @staticmethod
#     def verify_refresh_token(token: str, db):
#         """Verifies if the token is a valid refresh token and checks for blacklisting."""
#         try:
#             payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
#             if payload.get("token_type") != "refresh":
#                 logger.warning("Invalid token type: Expected refresh token")
#                 return None
#             jti = payload.get("jti")
#             user_id = payload.get("user_id")
#             stored_token = db.query(Token).filter(
#                 Token.user_id == user_id,
#                 Token.jti == jti,
#                 Token.token_type == "refresh",
#                 Token.is_blacklisted == False
#             ).first()
#             if not stored_token:
#                 logger.warning("Refresh token is invalid or blacklisted")
#                 return None
#             return payload
#         except jwt.ExpiredSignatureError:
#             logger.warning("Refresh token has expired")
#             return None
#         except jwt.JWTError as e:
#             logger.error(f"Token decoding failed: {str(e)}")
#             return None

#     def update_profile(self, full_name: str = None, email: str = None, **kwargs) -> None:
#         """Updates the user's profile information."""
#         if full_name:
#             self.full_name = full_name
#         if email:
#             self.email = email
#         for key, value in kwargs.items():
#             if hasattr(self, key):
#                 setattr(self, key, value)

#     def toggle_notification_preference(self, notification_type: str, enabled: bool) -> None:
#         """Toggles notification preferences for the user."""
#         if notification_type == "push":
#             self.is_push_notification_enabled = enabled
#         elif notification_type == "email":
#             self.is_email_notification_enabled = enabled
#         elif notification_type == "sms":
#             self.is_sms_notification_enabled = enabled

#     def has_role(self, role: str) -> bool:
#         """Checks if the user has a specific role."""
#         return self.role == role

#     def is_active_user(self) -> bool:
#         """Checks if the user account is active."""
#         return self.is_active

#     def hard_delete(self, db):
#         """Permanently deletes the user from the database."""
#         db.delete(self)
#         db.commit()

#     def soft_delete(self):
#         """Marks the user as inactive."""
#         self.is_active = False
#         self.last_modified_at = datetime.now(timezone.utc)


# # ? The Token model is used to store authentication tokens for users.
# # ? It includes fields for the user ID, session ID, token value, token type, JTI (JWT ID),
# # ? issued time, expiration time, and blacklisting status.
# class Token(Base):
#     __tablename__ = "tokens"

#     # Primary Identity
#     id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
#     user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
#     session_id = Column(String, ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False)
    
#     # Token Details
#     token = Column(String, nullable=False)
#     token_type = Column(String, nullable=False)
#     jti = Column(String, unique=True, nullable=False, default=lambda: str(uuid.uuid4()))
#     issued_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
#     expires_at = Column(DateTime(timezone=True), nullable=False)
#     is_blacklisted = Column(Boolean, default=False)

#     # Default Fields
#     created_at = Column(DateTime(timezone=True), server_default=func.utcnow())
#     last_modified_at = Column(DateTime(timezone=True), onupdate=func.utcnow())
#     is_active = Column(Boolean, default=True)

#     # Relationships
#     user = relationship("User", back_populates="tokens")
#     session = relationship("Session", back_populates="tokens")

#     def __repr__(self):
#         return f"<Token (id={self.id}, user_id={self.user_id}, session_id={self.session_id}, token_type={self.token_type}, expires_at={self.expires_at})>"

#     def hard_delete(self, db):
#         """Permanently deletes the token from the database."""
#         db.delete(self)
#         db.commit()

#     def soft_delete(self):
#         """Marks the token as inactive and blacklists it."""
#         self.is_active = False
#         self.is_blacklisted = True
#         self.last_modified_at = datetime.now(timezone.utc)


# # ? The Session model is used to store user sessions.
# # ? It includes fields for the user ID, device information, IP address, login time,
# # ? last activity time, creation time, last modified time, and active status.
# class Session(Base):
#     __tablename__ = "sessions"
#     # Primary Identity
#     id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
#     user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

#     # Session Details
#     device_info = Column(String, nullable=False)  # e.g., browser, OS
#     ip_address = Column(String, nullable=False)
#     login_time = Column(DateTime(timezone=True), default=func.utcnow())
#     last_activity = Column(DateTime(timezone=True), default=func.utcnow())

#     # Default Fields
#     created_at = Column(DateTime(timezone=True), server_default=func.utcnow())
#     last_modified_at = Column(DateTime(timezone=True), onupdate=func.utcnow())
#     is_active = Column(Boolean, default=True)

#     user = relationship("User", back_populates="sessions")
#     tokens = relationship("Token", back_populates="session", cascade="all, delete-orphan")

#     def __repr__(self):
#         return f"<Session (id={self.id}, user_id={self.user_id}, device_info={self.device_info}, ip_address={self.ip_address}, is_active={self.is_active})>"

#     def update_last_activity(self):
#         """Updates the last activity timestamp."""
#         self.last_activity = datetime.now(timezone.utc)

#     def revoke(self, db):
#         """Revokes the session and invalidates the associated token."""
#         self.is_active = False
#         for token in self.tokens:
#             token.soft_delete()
#         db.commit()
#         logger.info(f"Session revoked for user: {self.user_id}")

#     def hard_delete(self, db):
#         """Permanently deletes the session from the database."""
#         db.delete(self)
#         db.commit()

#     def soft_delete(self):
#         """Marks the session as inactive."""
#         self.is_active = False
#         self.last_modified_at = datetime.now(timezone.utc)


# # ? The OTP model is used to store one-time passwords (OTPs) for user verification.
# # ? It includes fields for the user ID, OTP code, expiration time, usage status,
# # ? creation time, last modified time, and active status.
# class OTP(Base):
#     __tablename__ = "otp_codes"
    
#     # Primary Identity
#     id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
#     user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

#     # OTP Details
#     otp_code = Column(String(6), nullable=False)
#     expires_at = Column(DateTime(timezone=True), nullable=False)
#     is_used = Column(Boolean, default=False)
    
#     # Default Fields
#     created_at = Column(DateTime(timezone=True), server_default=func.utcnow())
#     last_modified_at = Column(DateTime(timezone=True), onupdate=func.utcnow())
#     is_active = Column(Boolean, default=True)

#     user = relationship("User")

#     def __repr__(self):
#         return f"<OTP (id={self.id}, user_id={self.user_id}, expires_at={self.expires_at})>"

#     @staticmethod
#     def generate_otp(length: int = 6) -> str:
#         """Generates a random numeric OTP of given length."""
#         return ''.join(secrets.choice('0123456789') for _ in range(length))

#     def is_valid(self, provided_otp):
#         """Checks if the OTP is valid (not expired, not used, and matches the provided OTP)."""
#         expires_at = self.expires_at.replace(tzinfo=timezone.utc) if self.expires_at.tzinfo is None else self.expires_at
#         return not self.is_used and expires_at > datetime.now(timezone.utc) and self.otp_code == provided_otp

#     def hard_delete(self, db):
#         """Permanently deletes the OTP from the database."""
#         db.delete(self)
#         db.commit()

#     def soft_delete(self):
#         """Marks the OTP as inactive."""
#         self.is_active = False
#         self.last_modified_at = datetime.now(timezone.utc)


# # ? The PasswordReset model is used to store password reset codes for users.
# # ? It includes fields for the user ID, OTP code, expiration time, usage status,
# # ? creation time, last modified time, and active status.
# class PasswordReset(Base):
#     __tablename__ = "password_reset_codes"

#     # Primary Identity
#     id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
#     user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    
#     # Password Reset Details
#     otp_code = Column(String(6), nullable=False)
#     expires_at = Column(DateTime(timezone=True), nullable=False)
#     is_used = Column(Boolean, default=False)
    
#     # Default Fields
#     created_at = Column(DateTime(timezone=True), server_default=func.utcnow())
#     last_modified_at = Column(DateTime(timezone=True), onupdate=func.utcnow())
#     is_active = Column(Boolean, default=True)

#     user = relationship("User")

#     @staticmethod
#     def generate_otp(length: int = 6) -> str:
#         """Generates a random numeric OTP of given length."""
#         return ''.join(secrets.choice('0123456789') for _ in range(length))

#     def is_valid(self, provided_otp):
#         """Checks if the OTP is valid (not expired, not used, and matches the provided OTP)."""
#         expires_at = self.expires_at.replace(tzinfo=timezone.utc) if self.expires_at.tzinfo is None else self.expires_at
#         return (
#             not self.is_used and
#             self.is_active and
#             expires_at > datetime.now(timezone.utc) and
#             self.otp_code == provided_otp
#         )

#     def hard_delete(self, db):
#         """Permanently deletes the password reset code from the database."""
#         db.delete(self)
#         db.commit()

#     def soft_delete(self):
#         """Marks the password reset code as inactive."""
#         self.is_active = False
#         self.last_modified_at = datetime.now(timezone.utc)
# *********** ========== End ========== ***********         