"""
OpenCV image preprocessing pipeline for handwritten document OCR.

Pipeline: load → grayscale → denoise → CLAHE → binarize → deskew → cleanup.
Each step is timed for audit logging.
"""
from __future__ import annotations

import io
import time
from typing import Any

import cv2
import numpy as np


class DocumentPreprocessor:
    """Complete preprocessing pipeline for handwritten document OCR."""

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------

    @staticmethod
    def load_image(image_input: str | bytes) -> np.ndarray:
        """
        Load an image from a file path or raw bytes.
        Returns a BGR ``numpy`` array.
        """
        if isinstance(image_input, (bytes, bytearray)):
            arr = np.frombuffer(image_input, dtype=np.uint8)
            img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        else:
            img = cv2.imread(str(image_input))

        if img is None:
            raise ValueError("Could not decode the provided image.")
        return img

    # ------------------------------------------------------------------
    # Individual steps
    # ------------------------------------------------------------------

    @staticmethod
    def to_grayscale(image: np.ndarray) -> np.ndarray:
        """Convert a BGR image to grayscale."""
        if len(image.shape) == 2:
            return image
        return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    @staticmethod
    def denoise(
        gray: np.ndarray,
        h: int = 10,
        template_window: int = 7,
        search_window: int = 21,
    ) -> np.ndarray:
        """
        Remove noise while preserving fine pen strokes.
        ``fastNlMeansDenoising`` is preferred over Gaussian blur for
        handwritten documents.
        """
        return cv2.fastNlMeansDenoising(
            gray, None, h=h,
            templateWindowSize=template_window,
            searchWindowSize=search_window,
        )

    @staticmethod
    def enhance_contrast(
        image: np.ndarray,
        clip_limit: float = 2.0,
        tile_grid: tuple[int, int] = (8, 8),
    ) -> np.ndarray:
        """
        Apply CLAHE (Contrast Limited Adaptive Histogram Equalization).
        Handles uneven lighting across the page.
        """
        clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=tile_grid)
        return clahe.apply(image)

    @staticmethod
    def binarize(
        image: np.ndarray,
        block_size: int = 11,
        C: int = 2,
    ) -> np.ndarray:
        """
        Convert to pure black/white using adaptive Gaussian thresholding.
        Preferred over global Otsu for handwritten documents with variable ink.
        """
        return cv2.adaptiveThreshold(
            image, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            block_size, C,
        )

    @staticmethod
    def deskew(image: np.ndarray, binary: np.ndarray) -> tuple[np.ndarray, float]:
        """
        Correct document skew/tilt. Returns ``(deskewed_image, angle_degrees)``.
        """
        inverted = cv2.bitwise_not(binary)
        coords = np.column_stack(np.where(inverted > 0))

        if len(coords) < 100:
            return image, 0.0

        angle = cv2.minAreaRect(coords)[-1]
        if angle < -45:
            angle = -(90 + angle)
        else:
            angle = -angle

        if abs(angle) < 0.5:
            return image, angle

        h, w = image.shape[:2]
        center = (w // 2, h // 2)
        M = cv2.getRotationMatrix2D(center, angle, 1.0)
        deskewed = cv2.warpAffine(
            image, M, (w, h),
            flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_REPLICATE,
        )
        return deskewed, angle

    @staticmethod
    def morphological_cleanup(
        binary: np.ndarray,
        kernel_size: tuple[int, int] = (2, 2),
    ) -> np.ndarray:
        """Remove speckles and fill small gaps in characters."""
        kernel = np.ones(kernel_size, np.uint8)
        cleaned = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel)
        cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_CLOSE, kernel)
        return cleaned

    # ------------------------------------------------------------------
    # Full pipeline
    # ------------------------------------------------------------------

    def full_pipeline(self, image_input: str | bytes) -> np.ndarray:
        """
        Run the complete preprocessing pipeline.

        Accepts a file path or raw image bytes.
        Returns the final preprocessed image as a numpy array ready for OCR.

        The ``steps`` attribute is populated with timing info after each call.
        """
        self._steps: list[dict[str, Any]] = []

        def _timed(name: str, fn, *args, **kwargs):
            t0 = time.perf_counter()
            result = fn(*args, **kwargs)
            elapsed = (time.perf_counter() - t0) * 1000
            self._steps.append({"name": name, "duration_ms": round(elapsed, 2)})
            return result

        original = _timed("load_image", self.load_image, image_input)
        gray = _timed("grayscale", self.to_grayscale, original)
        denoised = _timed("denoise", self.denoise, gray)
        enhanced = _timed("enhance_contrast", self.enhance_contrast, denoised)
        binary = _timed("binarize", self.binarize, enhanced)
        deskewed, angle = _timed("deskew", self.deskew, enhanced, binary)

        # Re-process the deskewed image
        if abs(angle) >= 0.5:
            deskewed_gray = self.to_grayscale(deskewed) if len(deskewed.shape) == 3 else deskewed
            denoised2 = self.denoise(deskewed_gray)
            enhanced2 = self.enhance_contrast(denoised2)
            final = self.binarize(enhanced2)
        else:
            final = binary

        final = _timed("morphological_cleanup", self.morphological_cleanup, final)

        self._skew_angle = angle
        return final

    @property
    def steps(self) -> list[dict[str, Any]]:
        return getattr(self, "_steps", [])

    @property
    def skew_angle(self) -> float:
        return getattr(self, "_skew_angle", 0.0)
