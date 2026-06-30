"""
Pattern-based field extraction from OCR text for Indian land records.

Supports Hindi (Devanagari), Telugu, Tamil, and Kannada keywords.
Extracts owner name, father's name, survey number, area, land type,
village, tehsil/taluk/mandal, and district.
"""
from __future__ import annotations

import re
from typing import Any

from models.schemas import ExtractedField

# ---------------------------------------------------------------------------
# Hindi numeral → Arabic conversion
# ---------------------------------------------------------------------------
_HINDI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def _hindi_to_arabic(text: str) -> str:
    return text.translate(_HINDI_DIGITS)


# ---------------------------------------------------------------------------
# Keyword dictionaries per language, per field
# ---------------------------------------------------------------------------
_FIELD_KEYWORDS: dict[str, dict[str, list[str]]] = {
    "owner_name": {
        "hin": ["नाम", "खातेदार", "स्वामी", "मालिक", "धारक", "भूमिधर"],
        "tel": ["పేరు", "పట్టాదార్", "యజమాని", "భూ యజమాని"],
        "tam": ["பெயர்", "பட்டாதாரர்", "உரிமையாளர்"],
        "kan": ["ಹೆಸರು", "ಖಾತೆದಾರ", "ಮಾಲೀಕ"],
        "eng": ["Name", "Owner", "Holder", "Pattadar"],
    },
    "father_name": {
        "hin": ["पिता", "पिता का नाम", "वालिद", "पति"],
        "tel": ["తండ్రి", "తండ్రి పేరు", "భర్త"],
        "tam": ["தந்தை", "தந்தை பெயர்", "கணவர்"],
        "kan": ["ತಂದೆ", "ತಂದೆ ಹೆಸರು", "ಗಂಡ"],
        "eng": ["Father", "S/O", "D/O", "W/O", "Husband"],
    },
    "survey_number": {
        "hin": ["खसरा", "गाटा", "खसरा संख्या", "गाटा संख्या", "भूखंड"],
        "tel": ["సర్వే నంబర్", "సర్వే", "సర్వే నం"],
        "tam": ["சர்வே எண்", "சர்வே", "புல எண்"],
        "kan": ["ಸರ್ವೆ ನಂ", "ಸರ್ವೆ", "ಹಿಸ್ಸಾ"],
        "eng": ["Survey", "Khasra", "Survey No", "Plot No", "Gata"],
    },
    "khata_number": {
        "hin": ["खाता", "खतौनी", "खाता संख्या"],
        "tel": ["ఖాతా", "ఖాతా నంబర్"],
        "tam": ["பட்டா", "பட்டா எண்"],
        "kan": ["ಖಾತಾ", "ಖಾತಾ ನಂ"],
        "eng": ["Khata", "Account", "Patta No"],
    },
    "area": {
        "hin": ["क्षेत्रफल", "रकबा", "एकड़", "हेक्टेयर", "बीघा", "गुंठा"],
        "tel": ["విస్తీర్ణం", "ఎకరాలు", "గుంటలు", "హెక్టార్లు"],
        "tam": ["பரப்பளவு", "ஏக்கர்", "ஹெக்டேர்", "செண்ட்"],
        "kan": ["ವಿಸ್ತೀರ್ಣ", "ಎಕರೆ", "ಗುಂಟೆ", "ಹೆಕ್ಟೇರ್"],
        "eng": ["Area", "Extent", "Acres", "Hectare", "Guntas"],
    },
    "land_type": {
        "hin": ["भूमि प्रकार", "भूमि", "कृषि", "सिंचित", "असिंचित", "बंजर"],
        "tel": ["భూమి రకం", "కృషి", "వ్యవసాయ", "తరి", "మాగాణి"],
        "tam": ["நில வகை", "நன்செய்", "புன்செய்", "விவசாய"],
        "kan": ["ಭೂಮಿ ವಿಧ", "ಕೃಷಿ", "ತೋಟ", "ಬರಡು"],
        "eng": ["Land Type", "Agricultural", "Irrigated", "Rain-fed", "Barren"],
    },
    "village": {
        "hin": ["ग्राम", "गांव", "गाँव", "मौजा"],
        "tel": ["గ్రామం", "గ్రామ"],
        "tam": ["கிராமம்", "கிராம"],
        "kan": ["ಗ್ರಾಮ", "ಹಳ್ಳಿ"],
        "eng": ["Village", "Town"],
    },
    "tehsil": {
        "hin": ["तहसील", "तालुका", "ब्लॉक"],
        "tel": ["మండలం", "మండల"],
        "tam": ["வட்டம்", "தாலுகா"],
        "kan": ["ತಾಲೂಕು", "ತಾಲೂಕ"],
        "eng": ["Tehsil", "Taluk", "Mandal", "Block"],
    },
    "district": {
        "hin": ["जिला", "ज़िला"],
        "tel": ["జిల్లా", "జిల్ల"],
        "tam": ["மாவட்டம்", "மாவட்ட"],
        "kan": ["ಜಿಲ್ಲೆ", "ಜಿಲ್ಲಾ"],
        "eng": ["District"],
    },
}

# Flatten for quick "all languages" lookup
_ALL_KEYWORDS: dict[str, list[str]] = {}
for field, lang_map in _FIELD_KEYWORDS.items():
    combined: list[str] = []
    for kws in lang_map.values():
        combined.extend(kws)
    _ALL_KEYWORDS[field] = combined


# ---------------------------------------------------------------------------
# Extraction
# ---------------------------------------------------------------------------

class FieldExtractor:
    """Extract structured fields from OCR text using keyword-based patterns."""

    def extract_fields(
        self, text: str, language: str = "hin"
    ) -> list[ExtractedField]:
        """
        Scan *text* for known field labels and extract the value that follows.

        Returns a list of ``ExtractedField`` objects.
        """
        if not text or not text.strip():
            return []

        # Normalise
        text_clean = _hindi_to_arabic(text)
        lines = text_clean.split("\n")
        fields: list[ExtractedField] = []
        found_fields: set[str] = set()

        for field_name, lang_map in _FIELD_KEYWORDS.items():
            # Collect keywords for the requested language + English fallback
            keywords = list(lang_map.get(language, []))
            if language != "eng":
                keywords.extend(lang_map.get("eng", []))

            for keyword in keywords:
                if field_name in found_fields:
                    break

                for line in lines:
                    if keyword.lower() in line.lower():
                        value = self._extract_value_after_keyword(line, keyword)
                        if value:
                            confidence = self._compute_confidence(value, field_name)
                            fields.append(ExtractedField(
                                field_name=field_name,
                                value=value,
                                confidence=confidence,
                                source_text=line.strip(),
                            ))
                            found_fields.add(field_name)
                            break

        # Also try extracting numbers that might be survey/area
        if "survey_number" not in found_fields:
            numbers = self.extract_numbers(text_clean)
            if numbers:
                fields.append(ExtractedField(
                    field_name="survey_number",
                    value=numbers[0],
                    confidence=0.3,
                    source_text=None,
                ))

        return fields

    @staticmethod
    def _extract_value_after_keyword(line: str, keyword: str) -> str:
        """Extract text after a keyword, handling separators like : — - etc."""
        idx = line.lower().find(keyword.lower())
        if idx == -1:
            return ""

        after = line[idx + len(keyword):]
        # Strip common separators
        after = re.sub(r"^[\s:;\-—–=।|]+", "", after)
        value = after.strip()

        # Take up to the next separator or end of line
        match = re.match(r"^([^|।;]+)", value)
        if match:
            value = match.group(1).strip()

        return value

    @staticmethod
    def extract_numbers(text: str) -> list[str]:
        """Extract all number-like tokens from *text*."""
        # Match sequences that look like numbers (integers, decimals)
        return re.findall(r"\d+(?:\.\d+)?", _hindi_to_arabic(text))

    @staticmethod
    def _compute_confidence(value: str, field_name: str) -> float:
        """Heuristic confidence based on value quality."""
        if not value:
            return 0.0

        conf = 0.6  # base

        # Longer values for name fields are more reliable
        if field_name in ("owner_name", "father_name", "village", "district", "tehsil"):
            if len(value) > 3:
                conf += 0.2
            if len(value) > 8:
                conf += 0.1

        # Numeric fields benefit from containing digits
        if field_name in ("survey_number", "khata_number", "area"):
            if any(ch.isdigit() for ch in value):
                conf += 0.25

        return min(conf, 1.0)
