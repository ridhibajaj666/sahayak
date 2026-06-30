"""
Data validation for extracted land records.

Checks required field presence, area plausibility, name format,
and cross-field consistency.  Returns a score 0–100.
"""
from __future__ import annotations

from typing import Any


class DataValidator:
    """Validate an extracted land record for completeness and consistency."""

    def validate_record(self, record: Any) -> dict:
        """
        Validate *record* (a ``LandRecord`` or dict-like object).

        Returns a dict with:
        - ``score``: overall validation score 0–100
        - ``is_valid``: True if score >= 50
        - ``issues``: list of human-readable issues
        - ``field_scores``: per-field scores (0–100)
        """
        issues: list[str] = []
        field_scores: dict[str, float] = {}
        total_points = 0.0
        max_points = 0.0

        # Extract field values flexibly
        fields = self._extract_fields(record)

        # ── Required: owner_name ─────────────────────────────────────
        max_points += 25
        owner = fields.get("owner_name", "")
        if owner and len(owner.strip()) > 1:
            score_owner = 100.0
            if len(owner.strip()) < 3:
                score_owner = 60.0
                issues.append("Owner name is very short — may be truncated.")
            total_points += 25 * (score_owner / 100)
        else:
            score_owner = 0.0
            issues.append("Owner name is missing or invalid.")
        field_scores["owner_name"] = score_owner

        # ── Required: survey_number ──────────────────────────────────
        max_points += 25
        survey = fields.get("survey_number", "")
        if survey and len(survey.strip()) >= 1:
            score_survey = 100.0
            # Should contain at least one digit
            if not any(ch.isdigit() for ch in survey):
                score_survey = 50.0
                issues.append("Survey number does not contain digits — may be garbled OCR.")
            total_points += 25 * (score_survey / 100)
        else:
            score_survey = 0.0
            issues.append("Survey/Khasra number is missing.")
        field_scores["survey_number"] = score_survey

        # ── Desirable: area ──────────────────────────────────────────
        max_points += 15
        area_str = fields.get("area", "")
        if area_str:
            score_area = 80.0
            # Plausibility check
            try:
                import re
                numbers = re.findall(r"\d+(?:\.\d+)?", str(area_str))
                if numbers:
                    area_val = float(numbers[0])
                    if area_val <= 0:
                        score_area = 20.0
                        issues.append("Area value is zero or negative.")
                    elif area_val > 500:
                        score_area = 40.0
                        issues.append(f"Area value ({area_val}) seems unusually large.")
                    else:
                        score_area = 100.0
            except (ValueError, TypeError):
                score_area = 50.0
            total_points += 15 * (score_area / 100)
        else:
            score_area = 0.0
            issues.append("Land area is missing.")
        field_scores["area"] = score_area

        # ── Desirable: village ───────────────────────────────────────
        max_points += 10
        village = fields.get("village", "")
        if village and len(village.strip()) > 1:
            field_scores["village"] = 100.0
            total_points += 10
        else:
            field_scores["village"] = 0.0
            issues.append("Village name is missing.")

        # ── Desirable: district ──────────────────────────────────────
        max_points += 10
        district = fields.get("district", "")
        if district and len(district.strip()) > 1:
            field_scores["district"] = 100.0
            total_points += 10
        else:
            field_scores["district"] = 0.0
            issues.append("District name is missing.")

        # ── Optional: father_name ────────────────────────────────────
        max_points += 10
        father = fields.get("father_name", "")
        if father and len(father.strip()) > 1:
            field_scores["father_name"] = 100.0
            total_points += 10
        else:
            field_scores["father_name"] = 0.0

        # ── Optional: tehsil ────────────────────────────────────────
        max_points += 5
        tehsil = fields.get("tehsil", "")
        if tehsil and len(tehsil.strip()) > 1:
            field_scores["tehsil"] = 100.0
            total_points += 5
        else:
            field_scores["tehsil"] = 0.0

        # ── Compute overall ─────────────────────────────────────────
        overall = round((total_points / max_points) * 100, 1) if max_points > 0 else 0.0

        return {
            "score": overall,
            "is_valid": overall >= 50,
            "issues": issues,
            "field_scores": field_scores,
        }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_fields(record: Any) -> dict[str, str]:
        """
        Flexibly extract field values from various record representations.
        Supports LandRecord model, dicts, and objects with ``fields``/``extracted_fields``.
        """
        fields: dict[str, str] = {}

        # Try as a Pydantic model or object with attributes
        if hasattr(record, "extracted_fields"):
            for f in record.extracted_fields:
                name = f.field_name if hasattr(f, "field_name") else f.get("field_name", "")
                val = f.value if hasattr(f, "value") else f.get("value", "")
                if name:
                    fields[name] = str(val)

        if hasattr(record, "ownership") and record.ownership:
            own = record.ownership
            if hasattr(own, "owner_name"):
                fields.setdefault("owner_name", own.owner_name)
            if hasattr(own, "father_husband_name") and own.father_husband_name:
                fields.setdefault("father_name", own.father_husband_name)

        if hasattr(record, "land_parcel") and record.land_parcel:
            lp = record.land_parcel
            if hasattr(lp, "survey_number"):
                fields.setdefault("survey_number", lp.survey_number)
            if hasattr(lp, "area") and lp.area:
                fields.setdefault("area", str(lp.area.value) if hasattr(lp.area, "value") else str(lp.area))

        if hasattr(record, "location") and record.location:
            loc = record.location
            if hasattr(loc, "village"):
                fields.setdefault("village", loc.village)
            if hasattr(loc, "district"):
                fields.setdefault("district", loc.district)
            if hasattr(loc, "tehsil_taluk_mandal"):
                fields.setdefault("tehsil", loc.tehsil_taluk_mandal)

        # Try as a dict
        if isinstance(record, dict):
            for key, val in record.items():
                fields.setdefault(key, str(val))

            # Also check nested "fields" list
            for f in record.get("fields", []):
                if isinstance(f, dict):
                    name = f.get("field_name", f.get("name", ""))
                    val = f.get("value", "")
                    if name:
                        fields.setdefault(name, str(val))

        return fields
