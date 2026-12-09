from __future__ import annotations

import os

from dotenv import load_dotenv


# --- Default prompts --------------------------------------------------------
DEFAULT_PDF_FOCUS = prompt = """
Keress jellemzőket és összegezd 5-8 mondatban a következő szempontok mentén:
Megjelenés, nagymozgás, együttműködési szint, kapcsolódás felnőttekhez, 
kapcsolódás kortársakhoz, érzelmek, beszéd, finommotorika, feladatvégzés, 
tanulás (olvasás, írás, matematika, egyéb tantárgyak, önállóság, tanulási technika), 
tanulmányi eredmények, kapott fejlesztés.
Ha van további releváns információ, ami a fenti szempontokon kívül esik, említsd meg.
Személyes alapadatok, intézményi adatok nem kellenek.
"""

DEFAULT_SPEECH_FOCUS =  """
Az elhangzó jellemzőket összegezd 5-8 mondatban a következő szempontok mentén:
együttműködési szint, feladattudat, bevonhatóság, feladattartás,
viselkedés kétszemélyes feladathelyzetben, munkatempó, munkamód, figyelem, 
beszéd/nyelvi képességek általánosságban, fegyelmezés/megnyugtatás lehetősége; 
segítség/visszajelzés iránti igény, ezek hatása a teljesítményre; 
érzelmi reakciók; szokatlan magatartásformák.
Példamondatok:
A tanuló vizsgálati helyzetbe vonható, feladattudata kialakult, feladathelyzetben tartható.
Kétszemélyes helyzetben viselkedése életkorának megfelelő, együttműködő. 
Munkatempója átlagos, a feladatokat kellő körültekintéssel értelmezi és végzi. 
Figyelme felkelthető, terelhető és terhelhető. 
Beszéde alakilag és tartalmilag életkori szintjének megfelelő. 
A feltett kérdésekre adekvátan válaszol. 
Verbális megerősítést gyakran igényel, ezek teljesítményének fenntartásához elengedhetetlenek. 
Érzelmi reakciói életkorának megfelelőek: 
barátságos, a pozitív visszajelzésnek örül, kudarctűrő képessége megfelelő. 
Szokatlan magatartásformák a vizsgálati helyzetben nem jelentkeztek.
                        """

# --- Environment ------------------------------------------------------------
# Repo root is the parent of the src/ directory this file lives in.
_SRC_DIR = os.path.dirname(os.path.abspath(__file__))
_ROOT_DIR = os.path.dirname(_SRC_DIR)
# Load .env from the repository root (does not override existing env vars).
load_dotenv(os.path.join(_ROOT_DIR, ".env"))

# --- Gemini -----------------------------------------------------------------
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = ["gemini-3.8-flash"][0]  # default to flash

# --- Server -----------------------------------------------------------------
HOST = "127.0.0.1"
PORT = int(os.environ.get("DOCSUPPORTTOOL_PORT", "5000"))

# --- Upload limits ----------------------------------------------------------
MAX_SIZE = 25 * 1024 * 1024  # 25 MB per file

# --- Testing ----------------------------------------------------------------
TESTING = False

# --- Logging ----------------------------------------------------------------
LOG_DIR = os.path.join(_ROOT_DIR, "logs")
LOG_FILE = os.path.join(LOG_DIR, "app.log")
LOG_MAX_BYTES = 1 * 1024 * 1024  # 1 MB per file
LOG_BACKUP_COUNT = 3
