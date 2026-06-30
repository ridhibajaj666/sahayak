"""
API response models for the Sahayak processing pipeline.
"""
from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


class OCRResult(BaseModel):
    """OCR extraction result."""
    text: str = ""
    language: str = "hin"
    confidence: float = 0.0
    word_count: int = 0
    skew_angle: float = 0.0
    words: list[dict] | None = None


class TamperingResult(BaseModel):
    """Tampering detection result."""
    risk_score: float = 0.0
    risk_level: Literal["CLEAN", "SUSPICIOUS", "LIKELY_TAMPERED"] = "CLEAN"
    ela_score: float = 0.0
    noise_score: float = 0.0
    copy_move_score: float = 0.0
    heatmap_url: str | None = None
    details: list[str] = Field(default_factory=list)


class ValidationResult(BaseModel):
    """Data validation result."""
    score: float = 0.0
    is_valid: bool = False
    issues: list[str] = Field(default_factory=list)
    field_scores: dict[str, float] = Field(default_factory=dict)


class ProcessingStep(BaseModel):
    """A single pipeline processing step."""
    step_name: str
    status: str = "pending"
    duration_ms: float = 0.0
    details: dict | None = None


class FullProcessingResult(BaseModel):
    """Complete result from the full processing pipeline."""
    document_id: str
    verdict: Literal["APPROVED", "SUSPICIOUS", "REJECTED"] = "SUSPICIOUS"
    verdict_confidence: float = 0.0
    ocr_result: OCRResult | None = None
    land_record: dict | None = None
    tampering_result: TamperingResult | None = None
    validation_result: ValidationResult | None = None
    processing_steps: list[ProcessingStep] = Field(default_factory=list)
    total_processing_time_ms: float = 0.0
    timestamp: str = ""


class HealthResponse(BaseModel):
    """Health check response."""
    status: str = "healthy"
    tesseract_version: str | None = None
    tesseract_installed: bool = False
    tesseract_languages: list[str] = Field(default_factory=list)
    supported_languages: list[str] = Field(default_factory=list)
    timestamp: str = ""
