"""
Pydantic v2 schemas for the unified land-record data model.

Covers area measurements, location, land parcels, ownership,
encumbrances, extracted fields, and the top-level LandRecord
that normalises data across Indian states and languages.
"""
from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------

class DocumentType(str, Enum):
    """Known Indian land-document types."""

    KHASRA = "KHASRA"
    KHATAUNI = "KHATAUNI"
    RTC = "RTC"
    PATTA_CHITTA = "PATTA_CHITTA"
    PATTADAR_PASSBOOK = "PATTADAR_PASSBOOK"
    KCC_APPLICATION = "KCC_APPLICATION"
    UNKNOWN = "UNKNOWN"


# ---------------------------------------------------------------------------
# Value objects
# ---------------------------------------------------------------------------

class AreaMeasurement(BaseModel):
    """A land-area measurement with its unit."""

    value: float = Field(..., gt=0, description="Numeric area value")
    unit: Literal["ACRES", "GUNTAS", "HECTARES", "BIGHA", "SQ_METERS"] = Field(
        ..., description="Unit of measurement"
    )


class Location(BaseModel):
    """Geographic location of a land parcel."""

    village: str = Field(..., min_length=1, description="Village / town name")
    tehsil_taluk_mandal: str = Field(
        ..., min_length=1, description="Tehsil / Taluk / Mandal name"
    )
    district: str = Field(..., min_length=1, description="District name")
    state: str | None = Field(default=None, description="State name (inferred)")


class LandParcel(BaseModel):
    """Details of the physical land parcel."""

    survey_number: str = Field(
        ..., min_length=1, description="Survey / Khasra / Gata number"
    )
    khata_number: str | None = Field(
        default=None, description="Khata / Patta number"
    )
    area: AreaMeasurement | None = Field(
        default=None, description="Measured area of the parcel"
    )
    land_type: str | None = Field(
        default=None, description="Type of land (agricultural, barren, etc.)"
    )
    irrigation_source: str | None = Field(
        default=None, description="Source of irrigation, if any"
    )


class Ownership(BaseModel):
    """Ownership information."""

    owner_name: str = Field(..., min_length=1, description="Name of the owner")
    father_husband_name: str | None = Field(
        default=None, description="Father's / husband's name"
    )
    ownership_type: Literal["SOLE", "JOINT"] = Field(
        default="SOLE", description="Sole or joint ownership"
    )


class Encumbrance(BaseModel):
    """An encumbrance / charge on the land parcel."""

    type: str = Field(..., description="Encumbrance type (mortgage, lien, etc.)")
    details: str = Field(..., description="Free-text details")


# ---------------------------------------------------------------------------
# Extracted field (raw OCR → structured)
# ---------------------------------------------------------------------------

class ExtractedField(BaseModel):
    """A single field extracted from OCR text."""

    field_name: str = Field(..., description="Canonical field name")
    value: str = Field(..., description="Extracted value")
    confidence: float = Field(
        ..., ge=0.0, le=1.0, description="Extraction confidence (0–1)"
    )
    source_text: str | None = Field(
        default=None, description="Raw OCR snippet the value was extracted from"
    )


# ---------------------------------------------------------------------------
# Top-level record
# ---------------------------------------------------------------------------

class LandRecord(BaseModel):
    """
    Unified land record that normalises data from Khasra, Khatauni,
    RTC, Patta-Chitta, Pattadar Passbook, and KCC applications
    across Indian states.
    """

    document_id: str = Field(..., description="Unique processing identifier")
    document_type: str | None = Field(
        default=None, description="Detected document type"
    )
    source_state: str | None = Field(
        default=None, description="Inferred source state"
    )
    source_language: str = Field(
        ..., description="Primary language code (hin/tel/tam/kan/eng)"
    )

    location: Location | None = Field(default=None, description="Location details")
    land_parcel: LandParcel | None = Field(
        default=None, description="Land-parcel details"
    )
    ownership: Ownership | None = Field(
        default=None, description="Ownership details"
    )
    encumbrances: list[Encumbrance] = Field(
        default_factory=list, description="List of encumbrances"
    )
    extracted_fields: list[ExtractedField] = Field(
        default_factory=list, description="All raw extracted fields"
    )
    extraction_confidence: float = Field(
        default=0.0, ge=0.0, le=1.0,
        description="Overall extraction confidence (0–1)",
    )
