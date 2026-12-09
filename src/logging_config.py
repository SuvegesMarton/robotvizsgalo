"""Centralized logging setup for DocSupportTool.

Configures a console handler (INFO+) and a rotating file handler
(``logs/app.log``). Loggers are module-scoped via
``logging.getLogger(__name__)``. Never log secrets, raw PDF bytes, or full
document/summary text.
"""

from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler

import config

_LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
_configured = False


def setup_logging() -> None:
    """Configure root logging handlers once. Safe to call multiple times."""
    global _configured
    if _configured:
        return

    root = logging.getLogger()
    root.setLevel(logging.DEBUG)

    formatter = logging.Formatter(_LOG_FORMAT)

    console = logging.StreamHandler()
    console.setLevel(logging.INFO)
    console.setFormatter(formatter)
    root.addHandler(console)

    try:
        os.makedirs(config.LOG_DIR, exist_ok=True)
        file_handler = RotatingFileHandler(
            config.LOG_FILE,
            maxBytes=config.LOG_MAX_BYTES,
            backupCount=config.LOG_BACKUP_COUNT,
            encoding="utf-8",
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        root.addHandler(file_handler)
    except OSError:
        # If the log file cannot be created, keep console logging only.
        root.warning("Could not create log file at %s", config.LOG_FILE)

    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    logging.getLogger("werkzeug").propagate = False

    _configured = True