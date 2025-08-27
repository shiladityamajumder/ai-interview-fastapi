# core/logging.py

# =========================== #
#         Logging Setup       #
# =========================== #

import os
import sys
import json
import logging
import logging.handlers
from datetime import datetime
import pytz

from core.config import settings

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
        }

        if record.exc_info:
            record_dict["exception"] = self.formatException(record.exc_info)

        if settings.ENVIRONMENT == "production":
            return json.dumps(record_dict, ensure_ascii=False)

        return super().format(record)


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

    # =========================== #
    # Console Handler (dev/test)  #
    # =========================== #
    if settings.ENVIRONMENT in ["development", "testing"]:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.DEBUG)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    # =========================== #
    # Combined Application Log    #
    # =========================== #
    log_file_path = os.path.join(settings.LOG_DIR, settings.LOG_FILE)
    combined_handler = logging.handlers.RotatingFileHandler(
        filename=log_file_path,
        maxBytes=settings.LOG_MAX_BYTES,
        backupCount=settings.LOG_BACKUP_COUNT,
        encoding="utf-8"
    )
    combined_handler.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
    combined_handler.setFormatter(formatter)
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
    """
    Returns a logger instance with the given module name.
    :param name: Module-specific name
    :return: Logger instance
    """
    return logging.getLogger(f"ai_interview.{name}")
