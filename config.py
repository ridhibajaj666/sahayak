"""
Configuration and constants for the Sahayak backend pipeline.

Auto-detects Tesseract installation, defines supported languages,
file constraints, and ensures required directories exist on import.
"""
from __future__ import annotations

import shutil
from pathlib import Path

# ---------------------------------------------------------------------------
# Path helpers
# ---------------------------------------------------------------------------
_BACKEND_DIR = Path(__file__).resolve().parent
BASE_DIR = _BACKEND_DIR

# ---------------------------------------------------------------------------
# Tesseract configuration – auto-detect on Windows / PATH
# ---------------------------------------------------------------------------
_WINDOWS_TESSERACT = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")

if _WINDOWS_TESSERACT.is_file():
    TESSERACT_CMD: str = str(_WINDOWS_TESSERACT)
elif shutil.which("tesseract"):
    TESSERACT_CMD = shutil.which("tesseract")  # type: ignore[assignment]
else:
    # Fallback – will fail at runtime if Tesseract is not installed
    TESSERACT_CMD = "tesseract"

# ---------------------------------------------------------------------------
# Supported Indic languages (Tesseract lang codes → display names)
# ---------------------------------------------------------------------------
SUPPORTED_LANGUAGES: dict[str, str] = {
    "hin": "Hindi (Devanagari)",
    "tel": "Telugu",
    "tam": "Tamil",
    "kan": "Kannada",
    "eng": "English",
}

# ---------------------------------------------------------------------------
# Directory layout (relative to backend/)
# ---------------------------------------------------------------------------
UPLOAD_DIR: Path = _BACKEND_DIR / "uploads"
RESULTS_DIR: Path = _BACKEND_DIR / "results"
AUDIT_DIR: Path = _BACKEND_DIR / "audit"

for _dir in (UPLOAD_DIR, RESULTS_DIR, AUDIT_DIR):
    _dir.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# File-upload constraints
# ---------------------------------------------------------------------------
MAX_FILE_SIZE: int = 20 * 1024 * 1024  # 20 MB
ALLOWED_EXTENSIONS: set[str] = {".jpg", ".jpeg", ".png", ".tiff", ".tif", ".bmp"}

# ---------------------------------------------------------------------------
# Processing
# ---------------------------------------------------------------------------
PROCESSING_TIMEOUT: int = 30  # seconds
