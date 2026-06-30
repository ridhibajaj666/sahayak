"""
Visual heatmap overlay generation for tampering analysis.

Combines ELA and noise results into a colour-coded overlay
(green=clean, yellow=moderate, red=suspicious) on the original document.
"""
from __future__ import annotations

import io
import os
from typing import Any

import numpy as np
from PIL import Image


def _apply_colormap(intensity: np.ndarray) -> np.ndarray:
    """
    Map a 0–255 grayscale intensity array to a green→yellow→red RGB array.
    """
    h, w = intensity.shape
    rgb = np.zeros((h, w, 3), dtype=np.uint8)

    norm = intensity.astype(np.float64) / 255.0

    # Red channel: increases with intensity
    rgb[:, :, 0] = np.clip(norm * 2 * 255, 0, 255).astype(np.uint8)
    # Green channel: decreases after midpoint
    rgb[:, :, 1] = np.clip((1 - norm) * 2 * 255, 0, 255).astype(np.uint8)
    # Blue channel: stays low
    rgb[:, :, 2] = 20

    return rgb


class HeatmapGenerator:
    """Generate tampering heatmap overlays."""

    def generate_heatmap(
        self,
        original_bytes: bytes,
        tampering_result: dict,
        alpha: float = 0.4,
    ) -> bytes | None:
        """
        Create a heatmap overlay on the original image.

        ``tampering_result`` should be the dict from ``TamperingDetector.full_analysis``,
        which includes ``_ela_image`` (PIL Image) and ``_noise_map`` (numpy array).

        Returns PNG bytes, or ``None`` if no analysis data is available.
        """
        try:
            original = Image.open(io.BytesIO(original_bytes)).convert("RGB")
            w, h = original.size

            # Start with a blank intensity map
            intensity = np.zeros((h, w), dtype=np.float64)
            has_data = False

            # ── ELA contribution ──────────────────────────────────────
            ela_image = tampering_result.get("_ela_image")
            if ela_image is not None:
                ela_resized = ela_image.convert("L").resize((w, h), Image.BILINEAR)
                intensity += np.array(ela_resized, dtype=np.float64) * 0.6
                has_data = True

            # ── Noise map contribution ────────────────────────────────
            noise_map = tampering_result.get("_noise_map")
            if noise_map is not None and noise_map.size > 0:
                # Upscale noise map to image size
                noise_img = Image.fromarray(
                    np.clip(noise_map / (np.max(noise_map) + 1e-6) * 255, 0, 255).astype(np.uint8)
                )
                noise_resized = noise_img.resize((w, h), Image.NEAREST)
                intensity += np.array(noise_resized, dtype=np.float64) * 0.4
                has_data = True

            if not has_data:
                return None

            # Normalise to 0-255
            max_val = np.max(intensity)
            if max_val > 0:
                intensity = (intensity / max_val * 255).astype(np.uint8)
            else:
                intensity = intensity.astype(np.uint8)

            # Apply colourmap
            heatmap_rgb = _apply_colormap(intensity)
            heatmap_pil = Image.fromarray(heatmap_rgb, "RGB").resize((w, h))

            # Blend with original
            blended = Image.blend(original, heatmap_pil, alpha=alpha)

            # Save to bytes
            buf = io.BytesIO()
            blended.save(buf, "PNG")
            return buf.getvalue()

        except Exception:
            return None

    @staticmethod
    def save_heatmap(
        heatmap_bytes: bytes,
        results_dir: str | os.PathLike,
        filename: str,
    ) -> str | None:
        """
        Save heatmap PNG to ``results_dir/filename``.
        Returns the full file path, or ``None`` on failure.
        """
        try:
            os.makedirs(str(results_dir), exist_ok=True)
            path = os.path.join(str(results_dir), filename)
            with open(path, "wb") as f:
                f.write(heatmap_bytes)
            return path
        except Exception:
            return None
