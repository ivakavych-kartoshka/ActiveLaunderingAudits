"""Library logging setup (no print in library code)."""
from __future__ import annotations

import logging
from pathlib import Path


def get_logger(name: str = "active_laundering_audits") -> logging.Logger:
    return logging.getLogger(name)


def configure(level: int = logging.INFO, log_file: str | Path | None = None) -> None:
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if log_file is not None:
        Path(log_file).parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))
    logging.basicConfig(level=level, format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                        handlers=handlers, force=True)
