"""
Sahayak API — Rural Document Verification
==========================================
AI-powered assistant for processing and verifying handwritten Indian land documents.
Provides OCR, field extraction, schema normalization, validation, and tampering detection
through a layered processing pipeline.
"""

from fastapi import FastAPI, UploadFile, File, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from starlette.concurrency import run_in_threadpool
import uuid
import os
import time
import traceback
import subprocess
import shutil
import json
from datetime import datetime, timezone

from config import (
    TESSERACT_CMD, SUPPORTED_LANGUAGES, UPLOAD_DIR, RESULTS_DIR, AUDIT_DIR,
    MAX_FILE_SIZE, ALLOWED_EXTENSIONS, BASE_DIR
)
from models.schemas import LandRecord, ExtractedField
from models.responses import (
    OCRResult, TamperingResult, ValidationResult, ProcessingStep,
    FullProcessingResult, HealthResponse
)
from pipeline.preprocessor import DocumentPreprocessor
from pipeline.ocr_engine import OCREngine
from pipeline.field_extractor import FieldExtractor
from pipeline.schema_normalizer import SchemaNormalizer
from pipeline.validator import DataValidator
from pipeline.tampering_detector import TamperingDetector
from pipeline.heatmap_generator import HeatmapGenerator
from pipeline.audit_logger import AuditLogger
from utils.language_detect import detect_script, get_dominant_script

# ---------------------------------------------------------------------------
# App Setup
# ---------------------------------------------------------------------------
app = FastAPI(
    title="Sahayak API — Rural Document Verification",
    description=(
        "AI-powered assistant for processing and verifying handwritten Indian "
        "land documents. Performs OCR on Indic scripts, extracts key fields, "
        "normalizes schemas, validates data, and detects tampering — all locally "
        "without external LLM dependencies."
    ),
    version="1.0.0",
)

# CORS — permissive for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8000",
        "http://localhost:3000",
        "http://127.0.0.1:8000",
        "http://127.0.0.1:5500",
        "*",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static file mounts
FRONTEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))
if os.path.isdir(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

if os.path.isdir(RESULTS_DIR):
    app.mount("/results", StaticFiles(directory=RESULTS_DIR), name="results")

# ---------------------------------------------------------------------------
# Pipeline Component Instances
# ---------------------------------------------------------------------------
preprocessor = DocumentPreprocessor()
ocr_engine = OCREngine()
field_extractor = FieldExtractor()
schema_normalizer = SchemaNormalizer()
validator = DataValidator()
tampering_detector = TamperingDetector()
heatmap_generator = HeatmapGenerator()
audit_logger = AuditLogger()

# ---------------------------------------------------------------------------
# Tesseract Availability Check
# ---------------------------------------------------------------------------

def _check_tesseract() -> dict:
    """Check if Tesseract OCR is available and gather version info."""
    info = {
        "installed": False,
        "version": None,
        "languages": [],
        "path": TESSERACT_CMD,
    }
    try:
        result = subprocess.run(
            [TESSERACT_CMD, "--version"],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0 or result.stdout:
            version_line = (result.stdout or result.stderr).strip().split("\n")[0]
            info["installed"] = True
            info["version"] = version_line
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        pass

    if info["installed"]:
        try:
            result = subprocess.run(
                [TESSERACT_CMD, "--list-langs"],
                capture_output=True, text=True, timeout=10
            )
            raw = (result.stdout or result.stderr).strip().split("\n")
            # First line is the header; remaining lines are language codes
            info["languages"] = [lang.strip() for lang in raw[1:] if lang.strip()]
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
            pass

    return info


_tesseract_info = _check_tesseract()

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_json_safe(obj):
    """Recursively strip non-JSON-serializable objects (PIL, numpy) from a dict."""
    if isinstance(obj, dict):
        safe = {}
        for k, v in obj.items():
            if k.startswith('_'):  # drop internal keys like _ela_image, _noise_map
                continue
            safe[k] = _make_json_safe(v)
        return safe
    elif isinstance(obj, (list, tuple)):
        return [_make_json_safe(item) for item in obj]
    elif isinstance(obj, float):
        if obj != obj:  # NaN check
            return 0.0
        return obj
    elif isinstance(obj, (str, int, bool, type(None))):
        return obj
    else:
        return str(obj)  # fallback for numpy, PIL, etc.


# ---------------------------------------------------------------------------

def _validate_upload(file: UploadFile) -> None:
    """Validate uploaded file extension and size."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided.")
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {ALLOWED_EXTENSIONS}"
        )


def _ensure_directories() -> None:
    """Create required directories if they don't exist."""
    for d in [UPLOAD_DIR, RESULTS_DIR, AUDIT_DIR]:
        os.makedirs(d, exist_ok=True)


async def _read_upload(file: UploadFile) -> bytes:
    """Read upload bytes and enforce size limit."""
    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum size is {MAX_FILE_SIZE // (1024 * 1024)} MB."
        )
    return contents


# ---------------------------------------------------------------------------
# Synchronous Full Pipeline (runs via run_in_threadpool)
# ---------------------------------------------------------------------------

def run_full_pipeline(
    file_bytes: bytes,
    filename: str,
    language: str,
    document_type: str,
    document_id: str,
) -> dict:
    """
    Synchronous function that executes the complete 3-layer pipeline.
    Called via ``run_in_threadpool`` so it doesn't block the event loop.
    """
    steps: list[dict] = []
    overall_start = time.time()
    ocr_text = ""
    ocr_confidence = 0.0
    structured_data: dict = {}
    fields: list[dict] = []
    normalized_fields: list[dict] = []
    validation_result_dict: dict = {}
    tampering_result_dict: dict = {}
    heatmap_path: str | None = None
    detected_language = language if language != "auto" else "hin"

    # ── Layer 1 — Preprocessing & OCR ──────────────────────────────────
    step_start = time.time()
    try:
        # Preprocess image
        preprocessed = preprocessor.full_pipeline(file_bytes)

        # Auto-detect language if needed
        if language == "auto":
            try:
                quick_text = ocr_engine.extract_text(preprocessed, "hin+eng")
                detected_language = detect_script(quick_text) or "hin"
            except Exception:
                detected_language = "hin"

        # OCR extraction
        ocr_text = ocr_engine.extract_text(preprocessed, detected_language)
        structured_data = ocr_engine.extract_structured(preprocessed, detected_language)
        ocr_confidence = structured_data.get("mean_confidence", 0.0)

        steps.append({
            "name": "Preprocessing & OCR",
            "status": "completed",
            "duration": round(time.time() - step_start, 3),
            "details": {
                "language_detected": detected_language,
                "text_length": len(ocr_text),
                "confidence": ocr_confidence,
            }
        })
        audit_logger.log_step(document_id, "layer_1_ocr", "completed", {
            "language": detected_language,
            "confidence": ocr_confidence,
        })
    except Exception as exc:
        steps.append({
            "name": "Preprocessing & OCR",
            "status": "failed",
            "duration": round(time.time() - step_start, 3),
            "details": {"error": str(exc)},
        })
        audit_logger.log_step(document_id, "layer_1_ocr", "failed", {"error": str(exc)})

    # ── Layer 2 — Field Extraction & Verification ──────────────────────
    step_start = time.time()
    try:
        fields_raw = field_extractor.extract_fields(ocr_text, detected_language)
        fields = [f if isinstance(f, dict) else f.model_dump() for f in fields_raw] if fields_raw else []

        normalized_raw = schema_normalizer.normalize_fields(fields, detected_language)
        normalized_fields = (
            [f if isinstance(f, dict) else f.model_dump() for f in normalized_raw]
            if normalized_raw else []
        )

        # Use the LandRecord built by the schema normalizer, or build a minimal one
        if hasattr(schema_normalizer, 'land_record') and schema_normalizer.land_record:
            land_record = schema_normalizer.land_record
            land_record.document_id = document_id
        else:
            land_record = LandRecord(
                document_id=document_id,
                source_language=detected_language,
                extracted_fields=[],
                extraction_confidence=0.0,
            )
        validation_result_dict = validator.validate_record(land_record)
        if not isinstance(validation_result_dict, dict):
            validation_result_dict = validation_result_dict.__dict__

        steps.append({
            "name": "Field Extraction & Verification",
            "status": "completed",
            "duration": round(time.time() - step_start, 3),
            "details": {
                "fields_found": len(fields),
                "normalized_fields": len(normalized_fields),
                "validation_score": validation_result_dict.get("score", 0),
            }
        })
        audit_logger.log_step(document_id, "layer_2_extraction", "completed", {
            "fields": len(fields),
            "validation_score": validation_result_dict.get("score", 0),
        })
    except Exception as exc:
        steps.append({
            "name": "Field Extraction & Verification",
            "status": "failed",
            "duration": round(time.time() - step_start, 3),
            "details": {"error": str(exc)},
        })
        audit_logger.log_step(document_id, "layer_2_extraction", "failed", {"error": str(exc)})

    # ── Layer 3 — Tampering Detection ──────────────────────────────────
    step_start = time.time()
    try:
        tampering_result_dict = tampering_detector.full_analysis(file_bytes)
        if not isinstance(tampering_result_dict, dict):
            tampering_result_dict = tampering_result_dict.__dict__

        # Generate heatmap
        heatmap_data = heatmap_generator.generate_heatmap(
            file_bytes, tampering_result_dict
        )
        if heatmap_data is not None:
            heatmap_filename = f"{document_id}_heatmap.png"
            heatmap_path = heatmap_generator.save_heatmap(
                heatmap_data, RESULTS_DIR, heatmap_filename
            )

        steps.append({
            "name": "Tampering Detection",
            "status": "completed",
            "duration": round(time.time() - step_start, 3),
            "details": {
                "tampering_score": tampering_result_dict.get("tampering_score", 0),
                "heatmap_generated": heatmap_path is not None,
            }
        })
        audit_logger.log_step(document_id, "layer_3_tampering", "completed", {
            "tampering_score": tampering_result_dict.get("tampering_score", 0),
        })
    except Exception as exc:
        steps.append({
            "name": "Tampering Detection",
            "status": "failed",
            "duration": round(time.time() - step_start, 3),
            "details": {"error": str(exc)},
        })
        audit_logger.log_step(document_id, "layer_3_tampering", "failed", {"error": str(exc)})

    # ── Compute Verdict ────────────────────────────────────────────────
    tampering_score = tampering_result_dict.get("tampering_score", 0)
    validation_score = validation_result_dict.get("score", 0)

    if tampering_score > 60:
        verdict = "REJECTED"
    elif tampering_score > 30 or validation_score < 50:
        verdict = "SUSPICIOUS"
    else:
        verdict = "APPROVED"

    # Weighted confidence: 40% validation, 30% OCR, 30% inverse-tampering
    verdict_confidence = round(
        (validation_score * 0.4)
        + (ocr_confidence * 0.3)
        + ((100 - tampering_score) * 0.3),
        2
    )

    # ── Finalize Audit Trail ───────────────────────────────────────────
    total_duration = round(time.time() - overall_start, 3)
    audit_logger.finalize(document_id, {
        "verdict": verdict,
        "confidence": verdict_confidence,
        "total_duration": total_duration,
        "filename": filename,
        "language": detected_language,
        "document_type": document_type,
    })

    return {
        "document_id": document_id,
        "filename": filename,
        "language": detected_language,
        "document_type": document_type,
        "ocr": {
            "raw_text": ocr_text,
            "confidence": ocr_confidence,
            "structured_data": structured_data,
        },
        "fields": normalized_fields,
        "validation": validation_result_dict,
        "tampering": tampering_result_dict,
        "heatmap_url": f"/results/{os.path.basename(heatmap_path)}" if heatmap_path else None,
        "verdict": verdict,
        "verdict_confidence": verdict_confidence,
        "processing_steps": steps,
        "total_duration": total_duration,
        "processed_at": datetime.now(timezone.utc).isoformat(),
    }


# ---------------------------------------------------------------------------
# Startup Event
# ---------------------------------------------------------------------------

@app.on_event("startup")
async def startup_event():
    banner = """
    ======================================================
    |   ____    _    _   _    _    __   __    _    _  __  |
    |  / ___|  / \\  | | | |  / \\   \\ \\ / /   / \\  | |/ /  |
    |  \\___ \\ / _ \\ | |_| | / _ \\   \\ V /   / _ \\ | ' /   |
    |   ___) / ___ \\|  _  |/ ___ \\   | |   / ___ \\| . \\   |
    |  |____/_/   \\_\\_| |_/_/   \\_\\  |_|  /_/   \\_\\_|\\_\\  |
    |                                                      |
    |     AI-Powered Rural Document Verification           |
    ======================================================
    """
    try:
        print(banner)
    except (UnicodeEncodeError, OSError):
        print("  SAHAYAK -- AI-Powered Rural Document Verification")

    # Create required directories
    _ensure_directories()

    # Log Tesseract status
    try:
        if _tesseract_info["installed"]:
            print(f"  [OK] Tesseract OCR: {_tesseract_info['version']}")
            print(f"  [OK] Languages installed: {', '.join(_tesseract_info['languages'])}")
        else:
            print("  [!!] Tesseract OCR: NOT FOUND")
            print("    Install Tesseract and add it to PATH.")
            print("    Windows: https://github.com/UB-Mannheim/tesseract/wiki")

        # Log available Sahayak-supported languages
        available = [
            code for code in SUPPORTED_LANGUAGES
            if code in _tesseract_info.get("languages", [])
        ]
        if available:
            names = [SUPPORTED_LANGUAGES[c] for c in available]
            print(f"  [OK] Sahayak languages available: {', '.join(names)}")
        else:
            print("  [!!] No Indic language packs found for Sahayak.")

        print()
    except (UnicodeEncodeError, OSError):
        pass


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/", include_in_schema=False)
async def serve_frontend():
    """Serve the frontend index.html."""
    index_path = os.path.join(FRONTEND_DIR, "index.html")
    if os.path.isfile(index_path):
        return FileResponse(index_path)
    return JSONResponse(
        {"message": "Sahayak API is running. Frontend not found at expected path."},
        status_code=200,
    )


@app.get("/api/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint — reports Tesseract status and system readiness."""
    tess = _check_tesseract()  # refresh every call
    return HealthResponse(
        status="healthy" if tess["installed"] else "degraded",
        tesseract_installed=tess["installed"],
        tesseract_version=tess["version"],
        tesseract_languages=tess["languages"],
        supported_languages=list(SUPPORTED_LANGUAGES.keys()),
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


@app.get("/api/languages")
async def get_languages():
    """Return the dictionary of supported languages."""
    return JSONResponse(content=SUPPORTED_LANGUAGES)


# ── Full Pipeline ──────────────────────────────────────────────────────────

@app.post("/api/process")
async def process_document(
    file: UploadFile = File(...),
    language: str = Query("auto", description="OCR language code or 'auto'"),
    document_type: str = Query("auto", description="Document type or 'auto'"),
):
    """
    Full processing pipeline. Accepts an image of a land document and returns
    OCR text, extracted fields, validation results, tampering analysis,
    heatmap URL, and a final verdict.

    Degrades gracefully if Tesseract is not installed — OCR will return empty
    text but tampering detection and heatmaps will still function.
    """
    _validate_upload(file)
    file_bytes = await _read_upload(file)

    document_id = str(uuid.uuid4())
    _ensure_directories()

    # Persist the upload
    safe_name = f"{document_id}_{file.filename}"
    upload_path = os.path.join(UPLOAD_DIR, safe_name)
    with open(upload_path, "wb") as f:
        f.write(file_bytes)

    try:
        result = await run_in_threadpool(
            run_full_pipeline,
            file_bytes,
            file.filename or "unknown",
            language,
            document_type,
            document_id,
        )
        return JSONResponse(content=_make_json_safe(result))
    except Exception as exc:
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Processing failed: {str(exc)}"
        )


# ── OCR Only ──────────────────────────────────────────────────────────────

@app.post("/api/ocr")
async def ocr_only(
    file: UploadFile = File(...),
    language: str = Query("auto", description="OCR language code or 'auto'"),
):
    """Run only preprocessing + OCR on the uploaded image."""
    if not _tesseract_info["installed"]:
        raise HTTPException(
            status_code=503,
            detail="Tesseract OCR is not installed. Cannot perform OCR.",
        )

    _validate_upload(file)
    file_bytes = await _read_upload(file)

    try:
        preprocessed = preprocessor.full_pipeline(file_bytes)

        if language == "auto":
            try:
                quick_text = ocr_engine.extract_text(preprocessed, "hin+eng")
                language = detect_script(quick_text) or "hin"
            except Exception:
                language = "hin"

        raw_text = ocr_engine.extract_text(preprocessed, language)
        structured = ocr_engine.extract_structured(preprocessed, language)

        return JSONResponse(content={
            "raw_text": raw_text,
            "confidence": structured.get("mean_confidence", 0.0),
            "language": language,
            "structured_data": structured,
        })
    except Exception as exc:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"OCR failed: {str(exc)}")


# ── Tampering Only ────────────────────────────────────────────────────────

@app.post("/api/tampering")
async def tampering_only(file: UploadFile = File(...)):
    """Run only tampering detection + heatmap generation on the uploaded image."""
    _validate_upload(file)
    file_bytes = await _read_upload(file)

    document_id = str(uuid.uuid4())
    _ensure_directories()

    try:
        result = tampering_detector.full_analysis(file_bytes)
        if not isinstance(result, dict):
            result = result.__dict__

        heatmap_url = None
        try:
            heatmap_data = heatmap_generator.generate_heatmap(file_bytes, result)
            if heatmap_data is not None:
                heatmap_filename = f"{document_id}_heatmap.png"
                heatmap_path = heatmap_generator.save_heatmap(
                    heatmap_data, RESULTS_DIR, heatmap_filename
                )
                if heatmap_path:
                    heatmap_url = f"/results/{heatmap_filename}"
        except Exception:
            pass  # heatmap generation is best-effort

        result["heatmap_url"] = heatmap_url
        return JSONResponse(content=_make_json_safe(result))
    except Exception as exc:
        traceback.print_exc()
        raise HTTPException(
            status_code=500, detail=f"Tampering detection failed: {str(exc)}"
        )


# ── Audit Endpoints ───────────────────────────────────────────────────────

@app.get("/api/audit/{document_id}")
async def get_audit(document_id: str):
    """Return the full audit trail JSON for a given document_id."""
    try:
        audit_data = audit_logger.get_audit(document_id)
        if audit_data is None:
            raise HTTPException(status_code=404, detail="Audit record not found.")
        return JSONResponse(content=audit_data)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve audit: {str(exc)}")


@app.get("/api/audits")
async def list_audits():
    """Return a list of all audit summaries."""
    try:
        audits = audit_logger.list_audits()
        return JSONResponse(content=audits)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to list audits: {str(exc)}")
