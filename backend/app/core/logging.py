"""
Structured logging setup using Loguru.
Provides JSON-structured logs in production, human-readable in development.
"""
from __future__ import annotations

import logging
import sys

from loguru import logger


def setup_logging(log_level: str = "INFO", log_file: str | None = None) -> None:
    """Configure Loguru with console and optional file sinks."""
    logger.remove()

    # Console sink
    logger.add(
        sys.stdout,
        level=log_level,
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
            "<level>{message}</level>"
        ),
        colorize=True,
        backtrace=True,
        diagnose=True,
    )

    # File sink (JSON for production parsing)
    if log_file:
        import os
        os.makedirs(os.path.dirname(log_file), exist_ok=True)
        logger.add(
            log_file,
            level=log_level,
            format="{time} | {level} | {name}:{function}:{line} | {message}",
            rotation="100 MB",
            retention="30 days",
            compression="gz",
            serialize=True,
            backtrace=True,
            diagnose=False,
        )

    # Redirect stdlib logging to loguru
    class InterceptHandler(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            try:
                level = logger.level(record.levelname).name
            except ValueError:
                level = record.levelno  # type: ignore[assignment]
            frame, depth = sys._getframe(6), 6
            while frame and frame.f_code.co_filename == logging.__file__:
                frame = frame.f_back  # type: ignore[assignment]
                depth += 1
            logger.opt(depth=depth, exception=record.exc_info).log(level, record.getMessage())

    logging.basicConfig(handlers=[InterceptHandler()], level=0, force=True)


# Initialise with defaults immediately so imports work before setup_logging() is called
try:
    from app.core.config import settings
    setup_logging(log_level=settings.LOG_LEVEL, log_file=settings.LOG_FILE)
except Exception:
    setup_logging()

__all__ = ["logger", "setup_logging"]
