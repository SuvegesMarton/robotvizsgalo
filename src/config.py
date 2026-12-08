"""Central configuration for DocSupportTool.

Loads the local ``.env`` file (which holds the Gemini API key) and exposes
constants used across the app. The ``.env`` file lives at the repository root,
one level above ``src/``, and is git-ignored.
"""

from __future__ import annotations

import os

from dotenv import load_dotenv


# --- Default prompts --------------------------------------------------------
DEFAULT_PDF_FOCUS = "Foglald ossze a legfontosabb megallapitasokat, donteseket es kritikus adatokat."
DEFAULT_SPEECH_FOCUS = "Foglald ossze a legfontosabb megallapitasokat, donteseket es kritikus adatokat vagy meroszamokat."

# --- Environment ------------------------------------------------------------
# Repo root is the parent of the src/ directory this file lives in.
_SRC_DIR = os.path.dirname(os.path.abspath(__file__))
_ROOT_DIR = os.path.dirname(_SRC_DIR)
# Load .env from the repository root (does not override existing env vars).
load_dotenv(os.path.join(_ROOT_DIR, ".env"))

# --- Gemini -----------------------------------------------------------------
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = ["gemini-3.5-flash-lite"][0]  # default to flash

# --- Server -----------------------------------------------------------------
HOST = "127.0.0.1"
PORT = int(os.environ.get("DOCSUPPORTTOOL_PORT", "5000"))

# --- Upload limits ----------------------------------------------------------
MAX_SIZE = 25 * 1024 * 1024  # 25 MB per file

# --- Testing ----------------------------------------------------------------
TESTING = True

# --- Logging ----------------------------------------------------------------
LOG_DIR = os.path.join(_ROOT_DIR, "logs")
LOG_FILE = os.path.join(LOG_DIR, "app.log")
LOG_MAX_BYTES = 1 * 1024 * 1024  # 1 MB per file
LOG_BACKUP_COUNT = 3
