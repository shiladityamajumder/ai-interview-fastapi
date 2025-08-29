# core/logging.py

# =========================== #
#        Standard Imports     #
# =========================== #
from datetime import datetime
import json
import logging
import logging.handlers
import os
import pytz
from logging.handlers import TimedRotatingFileHandler
import sys

# =========================== #
#       Internal Imports      #
# =========================== #
from core.config import settings
from core.request_context import get_request_id


# =========================== #
#     Timezone Configuration  #
# =========================== #

# Set timezone for log timestamps
UTC = pytz.timezone(settings.TIMEZONE)


# =========================== #
#     Custom Log Formatter    #
# =========================== #

class UTCFormatter(logging.Formatter):
    """
    Custom log formatter that formats timestamps in UTC timezone.
    - Outputs structured JSON in production.
    - Uses human-readable format in development/testing.
    """

    def formatTime(self, record, datefmt=None):
        """Override to format time in UTC timezone."""
        dt = datetime.fromtimestamp(record.created, tz=pytz.UTC)
        return dt.strftime(datefmt) if datefmt else dt.isoformat()

    def format(self, record):
        """Format log record into either JSON (prod) or console string (dev/test)."""
        record_dict = {
            "timestamp": self.formatTime(record, "%Y-%m-%d %H:%M:%S %Z"),
            "level": record.levelname,
            "name": record.name,
            "message": record.getMessage(),
            "filename": record.filename,
            "funcName": record.funcName,
            "lineno": record.lineno,
            "request_id": getattr(record, "request_id", None),
        }

        if record.exc_info:
            record_dict["exception"] = self.formatException(record.exc_info)

        if settings.ENVIRONMENT == "production":
            return json.dumps(record_dict, ensure_ascii=False)

        # For dev/test use the human friendly formatter (with request_id)
        base = super().format(record)
        # append request_id for easier reading
        rid = getattr(record, "request_id", None)
        if rid:
            return f"{base} (request_id={rid})"
        return base


# =========================== #
#   Request ID Log Filter     #
# =========================== #
class RequestIdFilter(logging.Filter):
    """Inject request_id from contextvar into logs."""
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = getattr(record, "request_id", None) or get_request_id()
        return True


# =========================== #
#   Level-based File Filter   #
# =========================== #

class LevelFilter(logging.Filter):
    """Filter logs to only include a specific level."""
    def __init__(self, level):
        self.level = level

    def filter(self, record: logging.LogRecord) -> bool:
        return record.levelno == self.level


# =========================== #
#         Setup Logging       #
# =========================== #

def setup_logging():
    """
    Configures application-wide logging:
    - Console logging in development/testing.
    - Rotating file logging for INFO, WARNING, ERROR separately.
    - Combined log file in all environments.
    """
    logger = logging.getLogger()
    logger.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
    logger.handlers.clear()

    # Choose formatter
    if settings.ENVIRONMENT == "production":
        formatter = UTCFormatter()
    else:
        formatter = UTCFormatter(
            fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s (%(filename)s:%(lineno)d)",
            datefmt="%Y-%m-%d %H:%M:%S %Z"
        )

    # RequestID filter instance
    request_id_filter = RequestIdFilter()

    # =========================== #
    # Console Handler (dev/test)  #
    # =========================== #
    if settings.ENVIRONMENT in ["development", "testing"]:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.DEBUG)
        console_handler.setFormatter(formatter)
        console_handler.addFilter(request_id_filter)
        logger.addHandler(console_handler)

    # =========================== #
    # Combined Application Log    #
    # =========================== #
    os.makedirs(settings.LOG_DIR, exist_ok=True)
    log_file_path = os.path.join(settings.LOG_DIR, settings.LOG_FILE)
    combined_handler = logging.handlers.RotatingFileHandler(
        filename=log_file_path,
        maxBytes=settings.LOG_MAX_BYTES,
        backupCount=settings.LOG_BACKUP_COUNT,
        encoding="utf-8"
    )
    combined_handler.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
    combined_handler.setFormatter(formatter)
    combined_handler.addFilter(request_id_filter)
    logger.addHandler(combined_handler)

    # =========================== #
    # Separate Level Log Files    #
    # =========================== #
    level_logs = {
        logging.INFO: "info.log",
        logging.WARNING: "warning.log",
        logging.ERROR: "error.log",
        logging.CRITICAL: "critical.log",
    }

    for level, filename in level_logs.items():
        handler = logging.handlers.RotatingFileHandler(
            filename=os.path.join(settings.LOG_DIR, filename),
            maxBytes=settings.LOG_MAX_BYTES,
            backupCount=settings.LOG_BACKUP_COUNT,
            encoding="utf-8"
        )
        handler.setLevel(level)
        handler.addFilter(LevelFilter(level))
        handler.setFormatter(formatter)
        handler.addFilter(request_id_filter)
        logger.addHandler(handler)


# =========================== #
#         Initialize Log      #
# =========================== #

setup_logging()

# Named logger for main application
app_logger = logging.getLogger("ai_interview")


# =========================== #
#       Logger Factory        #
# =========================== #

def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:  # Prevent duplicate handlers
        return logger

    logger.setLevel(settings.LOG_LEVEL.upper())

    # Formatter (structured + request_id)
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | [RequestID=%(request_id)s] %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console Handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    console_handler.addFilter(RequestIdFilter())
    logger.addHandler(console_handler)

    # File Handler (rotates daily, keeps 30 days)
    file_handler = TimedRotatingFileHandler(
        filename=f"{settings.LOG_DIR}/{settings.LOG_FILE}",
        when="midnight",
        interval=1,
        backupCount=30,
        encoding="utf-8",
        utc=True,
    )
    file_handler.setFormatter(formatter)
    file_handler.addFilter(RequestIdFilter())
    logger.addHandler(file_handler)

    return logger
