from __future__ import annotations

import logging
import sys

from loguru import logger

from app.core.config import settings


class InterceptHandler(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        try:
            level: str | int = logger.level(record.levelname).name
        except ValueError:
            level = record.levelno
        frame: object | None = logging.currentframe()
        depth = 2
        while frame and getattr(frame, "f_code", None) and frame.f_code.co_filename == logging.__file__:  # type: ignore[attr-defined]
            frame = frame.f_back  # type: ignore[attr-defined]
            depth += 1
        logger.opt(depth=depth, exception=record.exc_info).log(level, record.getMessage())


def configure_logging() -> None:
    logger.remove()
    logger.add(sys.stdout, level=settings.log_level, enqueue=True)
    logging.basicConfig(handlers=[InterceptHandler()], level=settings.log_level, force=True)
    for noisy in ("uvicorn", "uvicorn.access", "uvicorn.error", "sqlalchemy.engine"):
        logging.getLogger(noisy).handlers = [InterceptHandler()]
        logging.getLogger(noisy).propagate = False
