"""Small logging setup shared by CLI and experiments.

The library intentionally does not call ``basicConfig`` on import.  Embedding
applications keep control of their own logging; the CLI configures it once.
"""

from __future__ import annotations

import logging
from typing import Literal

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


def configure_logging(level: str | int = "INFO") -> None:
    """Configure a compact, timestamped stderr handler for command-line use."""
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO)
        if isinstance(level, str)
        else level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%H:%M:%S",
    )


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
