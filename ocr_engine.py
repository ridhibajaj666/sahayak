"""
Tesseract OCR wrapper with Indic language support.

Handles text extraction, structured data with bounding boxes,
and orientation/script detection.  Gracefully degrades when
Tesseract is not installed.
"""
from __future__ import annotations

import subprocess
from typing import Any

import cv2
import numpy as np

try:
    import pytesseract
    from pytesseract import Output
    _PYTESSERACT_AVAILABLE = True
except ImportError:
    _PYTESSERACT_AVAILABLE = False

from config import TESSERACT_CMD, SUPPORTED_LANGUAGES


class OCREngine:
    """Wrapper around Tesseract for Indic document OCR."""

    def __init__(self) -> None:
        self._available = False
        self._version: str | None = None

        if not _PYTESSERACT_AVAILABLE:
            return

        # Point pytesseract to the configured binary
        pytesseract.pytesseract.tesseract_cmd = str(TESSERACT_CMD)

        # Verify installation
        try:
            result = subprocess.run(
                [str(TESSERACT_CMD), "--version"],
                capture_output=True, text=True, timeout=10,
            )
            if result.returncode == 0 or result.stdout:
                self._available = True
                self._version = (result.stdout or result.stderr).strip().split("\n")[0]
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
            pass

    # ------------------------------------------------------------------
    # Status helpers
    # ------------------------------------------------------------------

    def is_available(self) -> bool:
        return self._available

    def get_version(self) -> str | None:
        return self._version

    def get_installed_languages(self) -> list[str]:
        if not self._available:
            return []
        try:
            result = subprocess.run(
                [str(TESSERACT_CMD), "--list-langs"],
                capture_output=True, text=True, timeout=10,
            )
            lines = (result.stdout or result.stderr).strip().split("\n")
            return [lang.strip() for lang in lines[1:] if lang.strip()]
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
            return []

    # ------------------------------------------------------------------
    # Image helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _to_pil(image: Any):
        """Convert numpy array to PIL Image for pytesseract."""
        from PIL import Image as PILImage

        if isinstance(image, np.ndarray):
            if len(image.shape) == 2:
                return PILImage.fromarray(image)
            return PILImage.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
        return image  # assume already PIL

    # ------------------------------------------------------------------
    # OCR methods
    # ------------------------------------------------------------------

    def extract_text(
        self,
        image: Any,
        lang: str = "hin",
        config: str = "--oem 3 --psm 6",
    ) -> str:
        """
        Extract plain text from *image* using Tesseract.

        *image* may be a numpy array or PIL Image.
        *lang* is a Tesseract language code (e.g. ``'hin'``, ``'tel+eng'``).
        """
        if not self._available:
            raise RuntimeError("Tesseract OCR is not available.")

        pil_img = self._to_pil(image)
        text = pytesseract.image_to_string(pil_img, lang=lang, config=config)
        return text.strip()

    def extract_structured(
        self,
        image: Any,
        lang: str = "hin",
        config: str = "--oem 3 --psm 6",
        min_confidence: int = 0,
    ) -> dict:
        """
        Extract structured data with bounding boxes and per-word confidence.

        Returns a dict with:
        - ``words``: list of word dicts (text, confidence, bbox)
        - ``mean_confidence``: average confidence across accepted words
        - ``word_count``: total accepted words
        """
        if not self._available:
            raise RuntimeError("Tesseract OCR is not available.")

        pil_img = self._to_pil(image)
        data = pytesseract.image_to_data(
            pil_img, lang=lang, config=config, output_type=Output.DICT,
        )

        words: list[dict] = []
        confidences: list[float] = []

        n = len(data["text"])
        for i in range(n):
            conf = int(data["conf"][i])
            word = data["text"][i].strip()
            if conf >= min_confidence and word:
                words.append({
                    "text": word,
                    "confidence": conf,
                    "bbox": {
                        "x": data["left"][i],
                        "y": data["top"][i],
                        "w": data["width"][i],
                        "h": data["height"][i],
                    },
                    "block": data["block_num"][i],
                    "line": data["line_num"][i],
                })
                confidences.append(conf)

        mean_conf = sum(confidences) / len(confidences) if confidences else 0.0

        return {
            "words": words,
            "mean_confidence": round(mean_conf, 2),
            "word_count": len(words),
        }

    def detect_orientation(self, image: Any) -> dict:
        """
        Detect page orientation and script using Tesseract OSD.
        Returns a dict with orientation, script, and confidence info.
        """
        if not self._available:
            return {"error": "Tesseract not available"}

        pil_img = self._to_pil(image)
        try:
            osd = pytesseract.image_to_osd(pil_img)
            result: dict[str, Any] = {}
            for line in osd.strip().split("\n"):
                if ":" in line:
                    key, val = line.split(":", 1)
                    result[key.strip().lower().replace(" ", "_")] = val.strip()
            return result
        except Exception as exc:
            return {"error": str(exc)}
