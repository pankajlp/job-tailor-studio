from __future__ import annotations
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
UPLOADS = DATA / "uploads"
OUTPUT = ROOT / "output"
CONFIG = ROOT / "config"
DB = DATA / "app.db"

for directory in (DATA, UPLOADS, OUTPUT, CONFIG):
    directory.mkdir(parents=True, exist_ok=True)

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
ALLOWED_RESUME_EXTENSIONS = {".pdf", ".docx", ".txt"}
SECRET_KEY = os.environ.get("JOB_TAILOR_SECRET", os.urandom(32).hex())

