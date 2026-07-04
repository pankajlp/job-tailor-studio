from __future__ import annotations
import re
from pathlib import Path
from docx import Document
from pypdf import PdfReader
from .config import ALLOWED_RESUME_EXTENSIONS, MAX_UPLOAD_BYTES, UPLOADS


def clean_text(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_text(path: Path) -> str:
    ext = path.suffix.lower()
    if ext == ".pdf":
        text = "\n".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)
    elif ext == ".docx":
        doc = Document(str(path))
        blocks = [p.text for p in doc.paragraphs]
        blocks.extend(" | ".join(cell.text for cell in row.cells) for table in doc.tables for row in table.rows)
        text = "\n".join(blocks)
    elif ext == ".txt":
        text = path.read_text(encoding="utf-8", errors="replace")
    else:
        raise ValueError("Resume must be PDF, DOCX, or TXT")
    text = clean_text(text)
    if len(text) < 80:
        raise ValueError("Could not extract enough resume text; scanned PDFs need OCR before upload")
    return text[:120000]


def save_upload(file_storage) -> tuple[Path, str]:
    original = Path(file_storage.filename or "resume").name
    ext = Path(original).suffix.lower()
    if ext not in ALLOWED_RESUME_EXTENSIONS:
        raise ValueError("Resume must be PDF, DOCX, or TXT")
    raw = file_storage.read(MAX_UPLOAD_BYTES + 1)
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ValueError("Resume exceeds the 10 MB limit")
    import hashlib
    digest = hashlib.sha256(raw).hexdigest()[:16]
    path = UPLOADS / f"{digest}{ext}"
    path.write_bytes(raw)
    return path, extract_text(path)


SECTION_NAMES = ("summary", "profile", "skills", "experience", "employment", "education", "projects", "certifications")


def parse_sections(text: str) -> dict:
    result = {"header": [], "summary": [], "skills": [], "experience": [], "education": [], "projects": [], "certifications": []}
    current = "header"
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        normalized = re.sub(r"[^a-z ]", "", line.lower()).strip()
        hit = next((s for s in SECTION_NAMES if normalized == s or normalized.startswith(s + " ")), None)
        if hit:
            current = "experience" if hit == "employment" else "summary" if hit == "profile" else hit
            continue
        result.setdefault(current, []).append(line)
    return result

