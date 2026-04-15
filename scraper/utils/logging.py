"""
Structured logging setup using structlog.
Supports 'console' (human-readable, coloured) and 'json' modes.
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path

import structlog


def setup_logging(level: str = "INFO", fmt: str = "console", log_dir: str = "./logs") -> None:
    """
    Call once at startup. Configures both standard logging and structlog.

    Args:
        level:   Python log level string, e.g. "DEBUG", "INFO", "WARNING".
        fmt:     "console" for coloured human output; "json" for machine output.
        log_dir: Directory to write log files into.
    """
    Path(log_dir).mkdir(parents=True, exist_ok=True)

    log_level = getattr(logging, level.upper(), logging.INFO)

    # Processors shared between console and json modes
    shared_processors: list = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
    ]

    if fmt == "json":
        renderer = structlog.processors.JSONRenderer()
    else:
        renderer = structlog.dev.ConsoleRenderer(colors=True)

    structlog.configure(
        processors=shared_processors
        + [
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    formatter = structlog.stdlib.ProcessorFormatter(
        processor=renderer,
        foreign_pre_chain=shared_processors,
    )

    root_handler = logging.StreamHandler(sys.stdout)
    root_handler.setFormatter(formatter)

    # File handler for all logs
    file_handler = logging.FileHandler(
        Path(log_dir) / "scraper.log", encoding="utf-8"
    )
    file_handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            processor=structlog.processors.JSONRenderer(),
            foreign_pre_chain=shared_processors,
        )
    )

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(root_handler)
    root.addHandler(file_handler)
    root.setLevel(log_level)

    # Silence noisy libraries
    for noisy in ("scrapy", "twisted", "playwright", "httpx", "asyncio"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    return structlog.get_logger(name)


class FailedURLLogger:
    """Append failed URLs with reasons to a dedicated log file."""

    def __init__(self, path: str = "./logs/failed_urls.log") -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        self._path = p

    def log(self, url: str, reason: str) -> None:
        with open(self._path, "a", encoding="utf-8") as f:
            f.write(f"{url}\t{reason}\n")
