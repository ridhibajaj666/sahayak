"""
Cross-state schema normalisation for Indian land records.

Maps state-specific field names and units to a unified ``LandRecord`` schema.
"""
from __future__ import annotations

import re
import uuid
from typing import Any

from models.schemas import (
    AreaMeasurement, Encumbrance, ExtractedField, LandParcel,
    LandRecord, Location, Ownership,
)

# ---------------------------------------------------------------------------
# Language → likely state
# ---------------------------------------------------------------------------
_LANG_STATE_MAP: dict[str, str] = {
    "hin": "Uttar Pradesh",   # Could also be MP, Rajasthan, Bihar …
    "tel": "Telangana",
    "tam": "Tamil Nadu",
    "kan": "Karnataka",
}

# ---------------------------------------------------------------------------
# Document-type detection keywords
# ---------------------------------------------------------------------------
_DOC_TYPE_KEYWORDS: dict[str, list[str]] = {
    "KHASRA": ["खसरा", "khasra", "field book"],
    "KHATAUNI": ["खतौनी", "khatauni", "record of rights"],
    "RTC": ["rtc", "pahani", "record of rights tenancy"],
    "PATTA_CHITTA": ["பட்டா", "சிட்டா", "patta", "chitta"],
    "PATTADAR_PASSBOOK": ["పట్టాదార్", "passbook", "pattadar"],
    "KCC_APPLICATION": ["kcc", "kisan credit", "किसान क्रेडिट"],
}

# ---------------------------------------------------------------------------
# Area unit keywords per language
# ---------------------------------------------------------------------------
_AREA_UNIT_KEYWORDS: dict[str, str] = {
    "एकड़": "ACRES", "acre": "ACRES", "acres": "ACRES",
    "हेक्टेयर": "HECTARES", "hectare": "HECTARES", "hectares": "HECTARES", "हे": "HECTARES",
    "बीघा": "BIGHA", "bigha": "BIGHA",
    "गुंठा": "GUNTAS", "guntas": "GUNTAS", "gunta": "GUNTAS", "గుంటలు": "GUNTAS",
    "ఎకరాలు": "ACRES", "ஏக்கர்": "ACRES", "ಎಕರೆ": "ACRES",
    "హెక్టార్లు": "HECTARES", "ஹெக்டேர்": "HECTARES", "ಹೆಕ್ಟೇರ್": "HECTARES",
    "ಗುಂಟೆ": "GUNTAS",
    "sq.m": "SQ_METERS", "sq m": "SQ_METERS", "वर्गमीटर": "SQ_METERS",
}


class SchemaNormalizer:
    """Normalise extracted fields from any state format into a unified LandRecord."""

    # ------------------------------------------------------------------
    # Detection helpers
    # ------------------------------------------------------------------

    def detect_document_type(
        self,
        fields: list[ExtractedField | dict],
        language: str,
    ) -> str:
        """Detect document type from extracted fields and language."""
        all_text = " ".join(
            (f.get("value", "") if isinstance(f, dict) else f.value)
            + " "
            + (f.get("source_text", "") or "" if isinstance(f, dict) else f.source_text or "")
            for f in fields
        ).lower()

        for doc_type, keywords in _DOC_TYPE_KEYWORDS.items():
            for kw in keywords:
                if kw.lower() in all_text:
                    return doc_type

        # Fallback based on language
        defaults = {"hin": "KHATAUNI", "tel": "PATTADAR_PASSBOOK", "tam": "PATTA_CHITTA", "kan": "RTC"}
        return defaults.get(language, "UNKNOWN")

    def detect_state(
        self,
        fields: list[ExtractedField | dict],
        language: str,
    ) -> str | None:
        return _LANG_STATE_MAP.get(language)

    # ------------------------------------------------------------------
    # Area parsing
    # ------------------------------------------------------------------

    def normalize_area_unit(self, value: str, language: str) -> AreaMeasurement | None:
        """Parse an area string like ``'2.5 एकड़'`` into an ``AreaMeasurement``."""
        if not value:
            return None

        # Extract number
        numbers = re.findall(r"\d+(?:\.\d+)?", value)
        if not numbers:
            return None

        numeric = float(numbers[0])

        # Detect unit
        lower = value.lower()
        detected_unit = "ACRES"  # default
        for keyword, unit in _AREA_UNIT_KEYWORDS.items():
            if keyword.lower() in lower:
                detected_unit = unit
                break

        return AreaMeasurement(value=numeric, unit=detected_unit)

    # ------------------------------------------------------------------
    # Main normalisation
    # ------------------------------------------------------------------

    def normalize_fields(
        self,
        fields: list[ExtractedField | dict],
        language: str,
    ) -> list[dict]:
        """
        Map extracted fields to the unified schema.

        Returns a list of normalised field dicts (for compatibility with main.py).
        Also populates ``self.land_record`` with a full ``LandRecord`` object.
        """
        if not fields:
            return []

        # Build a lookup: field_name → value
        lookup: dict[str, str] = {}
        raw_fields: list[ExtractedField] = []
        for f in fields:
            if isinstance(f, dict):
                name = f.get("field_name", f.get("name", ""))
                val = f.get("value", "")
                conf = f.get("confidence", 0.5)
                src = f.get("source_text")
                ef = ExtractedField(
                    field_name=name, value=val, confidence=conf, source_text=src,
                )
            else:
                ef = f
                name = ef.field_name
                val = ef.value

            lookup[name] = val
            raw_fields.append(ef)

        # Build sub-models
        location = None
        if any(k in lookup for k in ("village", "tehsil", "district")):
            location = Location(
                village=lookup.get("village", "—"),
                tehsil_taluk_mandal=lookup.get("tehsil", "—"),
                district=lookup.get("district", "—"),
                state=self.detect_state(raw_fields, language),
            )

        area = self.normalize_area_unit(lookup.get("area", ""), language)

        parcel = None
        if "survey_number" in lookup:
            parcel = LandParcel(
                survey_number=lookup["survey_number"],
                khata_number=lookup.get("khata_number"),
                area=area,
                land_type=lookup.get("land_type"),
                irrigation_source=None,
            )

        ownership = None
        if "owner_name" in lookup:
            ownership = Ownership(
                owner_name=lookup["owner_name"],
                father_husband_name=lookup.get("father_name"),
            )

        doc_type = self.detect_document_type(raw_fields, language)

        self.land_record = LandRecord(
            document_id=str(uuid.uuid4()),
            document_type=doc_type,
            source_state=self.detect_state(raw_fields, language),
            source_language=language,
            location=location,
            land_parcel=parcel,
            ownership=ownership,
            encumbrances=[],
            extracted_fields=raw_fields,
            extraction_confidence=self._avg_confidence(raw_fields),
        )

        # Return normalised field dicts for main.py compatibility
        normalised: list[dict] = []
        for ef in raw_fields:
            normalised.append({
                "field_name": ef.field_name,
                "value": ef.value,
                "confidence": ef.confidence,
                "source_text": ef.source_text,
            })
        return normalised

    @staticmethod
    def _avg_confidence(fields: list[ExtractedField]) -> float:
        if not fields:
            return 0.0
        return round(sum(f.confidence for f in fields) / len(fields), 3)
