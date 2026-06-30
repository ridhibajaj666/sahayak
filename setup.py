#!/usr/bin/env python3
"""
Sahayak — Setup & Verification Script
======================================
Run this script to verify your environment and prepare directories
for the Sahayak document verification pipeline.

Usage:
    python setup.py
"""

import os
import sys
import subprocess
import shutil
import platform

# ---------------------------------------------------------------------------
# ANSI colour helpers (gracefully degrade on terminals without support)
# ---------------------------------------------------------------------------
try:
    _color_supported = sys.stdout.isatty() and (
        platform.system() != "Windows" or "WT_SESSION" in os.environ
        or os.environ.get("TERM_PROGRAM") == "vscode"
    )
except Exception:
    _color_supported = False


def _c(code: str, text: str) -> str:
    if _color_supported:
        return f"\033[{code}m{text}\033[0m"
    return text


def green(t: str) -> str:
    return _c("32", t)


def red(t: str) -> str:
    return _c("31", t)


def yellow(t: str) -> str:
    return _c("33", t)


def cyan(t: str) -> str:
    return _c("36", t)


def bold(t: str) -> str:
    return _c("1", t)


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.join(BASE_DIR, "backend")
REQUIRED_DIRS = [
    os.path.join(BACKEND_DIR, "uploads"),
    os.path.join(BACKEND_DIR, "results"),
    os.path.join(BACKEND_DIR, "audit_logs"),
]

# Indic language codes Tesseract uses
INDIC_LANGS = {
    "hin": "Hindi",
    "mar": "Marathi",
    "ben": "Bengali",
    "tam": "Tamil",
    "tel": "Telugu",
    "kan": "Kannada",
    "guj": "Gujarati",
    "pan": "Punjabi (Gurmukhi)",
    "mal": "Malayalam",
    "ori": "Odia",
    "san": "Sanskrit",
    "urd": "Urdu",
}

MIN_PYTHON = (3, 10)

# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------

def check_python_version() -> bool:
    """Ensure Python >= 3.10."""
    ver = sys.version_info[:2]
    ok = ver >= MIN_PYTHON
    label = f"Python {ver[0]}.{ver[1]}"
    if ok:
        print(f"  {green('✓')} {label} (>= {MIN_PYTHON[0]}.{MIN_PYTHON[1]} required)")
    else:
        print(f"  {red('✗')} {label} — Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+ is required")
    return ok


def check_tesseract() -> tuple[bool, list[str]]:
    """Check Tesseract installation and list installed languages."""
    tess_cmd = shutil.which("tesseract")
    if tess_cmd is None:
        # Try common Windows paths
        win_paths = [
            r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        ]
        for p in win_paths:
            if os.path.isfile(p):
                tess_cmd = p
                break

    if tess_cmd is None:
        print(f"  {red('✗')} Tesseract OCR: NOT FOUND")
        return False, []

    # Get version
    try:
        res = subprocess.run([tess_cmd, "--version"], capture_output=True, text=True, timeout=10)
        version_line = (res.stdout or res.stderr).strip().split("\n")[0]
        print(f"  {green('✓')} Tesseract OCR: {version_line}")
    except Exception as exc:
        print(f"  {red('✗')} Tesseract OCR: error running — {exc}")
        return False, []

    # Get installed languages
    installed_langs: list[str] = []
    try:
        res = subprocess.run([tess_cmd, "--list-langs"], capture_output=True, text=True, timeout=10)
        raw = (res.stdout or res.stderr).strip().split("\n")
        installed_langs = [l.strip() for l in raw[1:] if l.strip()]
    except Exception:
        pass

    return True, installed_langs


def check_indic_langs(installed: list[str]) -> list[str]:
    """Report which Indic language packs are installed."""
    found = []
    for code, name in INDIC_LANGS.items():
        if code in installed:
            print(f"    {green('✓')} {name} ({code})")
            found.append(code)
        else:
            print(f"    {yellow('–')} {name} ({code}) — not installed")
    return found


def install_pip_deps() -> bool:
    """Install pip dependencies from requirements.txt if it exists."""
    req_path = os.path.join(BACKEND_DIR, "requirements.txt")
    if not os.path.isfile(req_path):
        req_path = os.path.join(BASE_DIR, "requirements.txt")
    if not os.path.isfile(req_path):
        print(f"  {yellow('–')} requirements.txt not found — skipping pip install")
        return True

    print(f"  Installing from {os.path.basename(req_path)} …")
    try:
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "-r", req_path, "--quiet"],
            stdout=subprocess.DEVNULL,
        )
        print(f"  {green('✓')} pip dependencies installed")
        return True
    except subprocess.CalledProcessError as exc:
        print(f"  {red('✗')} pip install failed (exit code {exc.returncode})")
        return False


def create_directories() -> None:
    """Create required directories."""
    for d in REQUIRED_DIRS:
        os.makedirs(d, exist_ok=True)
        rel = os.path.relpath(d, BASE_DIR)
        print(f"  {green('✓')} {rel}/")


def generate_sample_image() -> None:
    """
    Generate a simple sample test image with Devanagari text using Pillow.
    Useful for quick demo / smoke-testing the OCR pipeline.
    """
    sample_path = os.path.join(BACKEND_DIR, "uploads", "sample_land_record.png")
    if os.path.isfile(sample_path):
        print(f"  {yellow('–')} Sample image already exists — skipping")
        return

    try:
        from PIL import Image, ImageDraw, ImageFont  # type: ignore
    except ImportError:
        print(f"  {yellow('–')} Pillow not installed — skipping sample image generation")
        return

    width, height = 800, 600
    img = Image.new("RGB", (width, height), color=(255, 253, 245))
    draw = ImageDraw.Draw(img)

    # Try to load a Devanagari-supporting font; fall back to default
    font = None
    font_small = None
    candidate_fonts = [
        "NotoSansDevanagari-Regular.ttf",
        "NotoSans-Regular.ttf",
        "mangal.ttf",
        "arial.ttf",
    ]
    for fname in candidate_fonts:
        try:
            font = ImageFont.truetype(fname, 28)
            font_small = ImageFont.truetype(fname, 20)
            break
        except (OSError, IOError):
            continue

    if font is None:
        font = ImageFont.load_default()
        font_small = font

    # Draw a border
    draw.rectangle([10, 10, width - 10, height - 10], outline=(100, 60, 20), width=3)

    # Header
    draw.text((30, 30), "भूमि अभिलेख / Land Record", fill=(50, 30, 10), font=font)
    draw.line([(30, 70), (width - 30, 70)], fill=(100, 60, 20), width=2)

    # Sample fields
    fields = [
        ("खसरा नं. (Khasra No.):", "142/3"),
        ("गाँव (Village):", "रामपुर (Rampur)"),
        ("तहसील (Tehsil):", "सदर (Sadar)"),
        ("जिला (District):", "लखनऊ (Lucknow)"),
        ("क्षेत्रफल (Area):", "2.5 एकड़ (Acres)"),
        ("स्वामी (Owner):", "राम प्रसाद (Ram Prasad)"),
        ("पिता (Father):", "श्री शिव प्रसाद (Shri Shiv Prasad)"),
        ("फसल (Crop):", "गेहूँ (Wheat)"),
    ]

    y = 90
    for label, value in fields:
        draw.text((40, y), label, fill=(80, 40, 10), font=font_small)
        draw.text((350, y), value, fill=(20, 20, 100), font=font_small)
        y += 40

    # Footer
    draw.line([(30, height - 60), (width - 30, height - 60)], fill=(100, 60, 20), width=1)
    draw.text(
        (30, height - 50),
        "Generated by Sahayak setup.py — for testing purposes only",
        fill=(150, 150, 150),
        font=font_small,
    )

    img.save(sample_path)
    print(f"  {green('✓')} Sample image generated: uploads/sample_land_record.png")


# ---------------------------------------------------------------------------
# Tesseract installation instructions
# ---------------------------------------------------------------------------

def print_tesseract_instructions() -> None:
    print()
    print(bold(yellow("  ── Tesseract Installation Instructions ──")))
    print()
    if platform.system() == "Windows":
        print("  Windows:")
        print("    1. Download the installer from:")
        print(cyan("       https://github.com/UB-Mannheim/tesseract/wiki"))
        print("    2. During installation, check the box for additional")
        print("       language packs (Hindi, Marathi, Bengali, etc.).")
        print("    3. Add Tesseract to your system PATH:")
        print("       - Default install path: C:\\Program Files\\Tesseract-OCR")
        print("       - Add this to your PATH environment variable")
        print("    4. Verify: open a new terminal and run:")
        print(cyan("       tesseract --version"))
    else:
        print("  Linux (Debian/Ubuntu):")
        print(cyan("    sudo apt install tesseract-ocr"))
        print(cyan("    sudo apt install tesseract-ocr-hin tesseract-ocr-mar tesseract-ocr-ben"))
        print()
        print("  macOS (Homebrew):")
        print(cyan("    brew install tesseract"))
        print(cyan("    brew install tesseract-lang"))
    print()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    print()
    print(bold("═" * 60))
    print(bold("  Sahayak — Setup & Verification"))
    print(bold("═" * 60))
    print()

    all_ok = True

    # 1. Python version
    print(bold("  [1/6] Python Version"))
    if not check_python_version():
        all_ok = False
    print()

    # 2. Tesseract
    print(bold("  [2/6] Tesseract OCR"))
    tess_ok, installed_langs = check_tesseract()
    if not tess_ok:
        all_ok = False
    print()

    # 3. Indic language packs
    print(bold("  [3/6] Indic Language Packs"))
    if tess_ok:
        found_langs = check_indic_langs(installed_langs)
        if not found_langs:
            print(f"    {yellow('⚠')}  No Indic language packs installed.")
            print("       OCR will only work with English text.")
    else:
        print(f"    {yellow('–')} Skipped (Tesseract not found)")
    print()

    # 4. pip dependencies
    print(bold("  [4/6] Python Dependencies"))
    if not install_pip_deps():
        all_ok = False
    print()

    # 5. Directories
    print(bold("  [5/6] Directory Structure"))
    create_directories()
    print()

    # 6. Sample image
    print(bold("  [6/6] Sample Test Image"))
    generate_sample_image()
    print()

    # Summary
    print(bold("═" * 60))
    if all_ok and tess_ok:
        print(green(bold("  ✓ Setup complete! All checks passed.")))
        print()
        print("  To start Sahayak:")
        print(cyan("    cd backend"))
        print(cyan("    uvicorn main:app --reload --port 8000"))
        print()
        print(f"  Then open {cyan('http://localhost:8000')}")
    elif all_ok and not tess_ok:
        print(yellow(bold("  ⚠ Setup mostly complete. Tesseract is missing.")))
        print_tesseract_instructions()
        print("  After installing Tesseract, run this script again.")
    else:
        print(red(bold("  ✗ Setup encountered errors. See above.")))
    print(bold("═" * 60))
    print()


if __name__ == "__main__":
    main()
