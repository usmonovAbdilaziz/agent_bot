"""Structured logging with JSON output and error tracking."""
import logging
import sys
import time
import traceback
from typing import Any, Dict, Optional
from datetime import datetime
import json


class JSONFormatter(logging.Formatter):
    """JSON formatli log formatter."""

    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }

        if record.exc_info:
            log_data["exception"] = {
                "type": record.exc_info[0].__name__,
                "message": str(record.exc_info[1]),
                "traceback": traceback.format_exception(*record.exc_info),
            }

        if hasattr(record, "extra"):
            log_data.update(record.extra)

        return json.dumps(log_data, ensure_ascii=False)


class AppLogger:
    """Application logger with structured logging."""

    def __init__(self, name: str = "qadam", level: int = logging.INFO):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(level)

        # Console handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(level)

        # JSON formatter
        formatter = JSONFormatter()
        console_handler.setFormatter(formatter)

        self.logger.addHandler(console_handler)

    def info(self, message: str, **extra: Any) -> None:
        """Info level log."""
        self.logger.info(message, extra={"extra": extra})

    def warning(self, message: str, **extra: Any) -> None:
        """Warning level log."""
        self.logger.warning(message, extra={"extra": extra})

    def error(self, message: str, exc_info: bool = False, **extra: Any) -> None:
        """Error level log."""
        self.logger.error(message, exc_info=exc_info, extra={"extra": extra})

    def debug(self, message: str, **extra: Any) -> None:
        """Debug level log."""
        self.logger.debug(message, extra={"extra": extra})

    def critical(self, message: str, exc_info: bool = False, **extra: Any) -> None:
        """Critical level log."""
        self.logger.critical(message, exc_info=exc_info, extra={"extra": extra})

    def log_api_call(self, method: str, endpoint: str, status_code: int, duration: float, **extra: Any) -> None:
        """API call log."""
        self.info(
            "API call",
            method=method,
            endpoint=endpoint,
            status_code=status_code,
            duration_ms=round(duration * 1000, 2),
            **extra
        )

    def log_database_query(self, query: str, duration: float, rows_affected: Optional[int] = None, **extra: Any) -> None:
        """Database query log."""
        self.debug(
            "Database query",
            query=query[:200],  # Truncate long queries
            duration_ms=round(duration * 1000, 2),
            rows_affected=rows_affected,
            **extra
        )

    def log_user_action(self, uid: int, action: str, **extra: Any) -> None:
        """User action log."""
        self.info(
            "User action",
            user_id=uid,
            action=action,
            **extra
        )

    def log_error_with_context(self, error: Exception, context: Dict[str, Any]) -> None:
        """Error with context log."""
        self.error(
            f"Error: {type(error).__name__}",
            exc_info=True,
            error_type=type(error).__name__,
            error_message=str(error),
            context=context
        )


# Global logger instance
logger = AppLogger()


class ErrorHandler:
    """Centralized error handling."""

    def __init__(self, app_logger: AppLogger):
        self.logger = app_logger

    async def handle_telegram_error(self, error: Exception, context: Dict[str, Any]) -> Optional[str]:
        """Telegram API error handling."""
        error_name = type(error).__name__

        if error_name == "TelegramForbiddenError":
            self.logger.warning("User blocked the bot", **context)
            return "user_blocked"
        elif error_name == "TelegramRetryAfter":
            retry_after = getattr(error, "retry_after", 60)
            self.logger.warning("Rate limited by Telegram", retry_after=retry_after, **context)
            return f"retry_after:{retry_after}"
        elif error_name == "TelegramAPIError":
            self.logger.log_error_with_context(error, context)
            return "api_error"
        else:
            self.logger.log_error_with_context(error, context)
            return "unknown_error"

    async def handle_database_error(self, error: Exception, context: Dict[str, Any]) -> Optional[str]:
        """Database error handling."""
        error_name = type(error).__name__

        if "OperationalError" in error_name or "DatabaseError" in error_name:
            self.logger.log_error_with_context(error, context)
            return "database_error"
        else:
            self.logger.log_error_with_context(error, context)
            return "unknown_error"

    async def handle_web_error(self, error: Exception, context: Dict[str, Any]) -> Optional[str]:
        """Web API error handling."""
        error_name = type(error).__name__

        if "TimeoutError" in error_name:
            self.logger.warning("Request timeout", **context)
            return "timeout"
        elif "ConnectionError" in error_name:
            self.logger.warning("Connection error", **context)
            return "connection_error"
        else:
            self.logger.log_error_with_context(error, context)
            return "unknown_error"


def setup_logging(level: str = "INFO") -> AppLogger:
    """Setup logging configuration."""
    log_level = getattr(logging, level.upper(), logging.INFO)
    return AppLogger(level=log_level)
