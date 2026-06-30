"""
Image tampering detection using three forensic techniques:

1. Error Level Analysis (ELA)
2. Noise consistency analysis
3. Copy-move detection (simplified block matching)

All processing is local — no cloud APIs.
"""
from __future__ import annotations

import io
from typing import Any

import numpy as np
from PIL import Image, ImageChops, ImageEnhance, ImageFilter


class TamperingDetector:
    """Three-pronged tampering detection for document images."""

    def __init__(
        self,
        ela_quality: int = 90,
        noise_block_size: int = 32,
        suspicious_threshold: int = 200,
    ) -> None:
        self.ela_quality = ela_quality
        self.noise_block_size = noise_block_size
        self.suspicious_threshold = suspicious_threshold

    # ------------------------------------------------------------------
    # 1. Error Level Analysis
    # ------------------------------------------------------------------

    def error_level_analysis(self, image_bytes: bytes) -> dict:
        """
        Perform ELA by re-compressing and computing pixel differences.

        Returns dict with ``ela_image`` (PIL), ``score`` (0-100),
        ``max_diff``, ``mean_diff``, ``suspicious_pct``.
        """
        original = Image.open(io.BytesIO(image_bytes)).convert("RGB")

        # Re-compress at specified quality
        buf = io.BytesIO()
        original.save(buf, "JPEG", quality=self.ela_quality)
        buf.seek(0)
        compressed = Image.open(buf).convert("RGB")

        # Pixel-wise difference
        ela_image = ImageChops.difference(original, compressed)

        # Scale to make differences visible
        extrema = ela_image.getextrema()
        max_diff = max(ex[1] for ex in extrema)
        if max_diff == 0:
            max_diff = 1
        scale = 255.0 / max_diff
        ela_image = ImageEnhance.Brightness(ela_image).enhance(scale)

        # Compute stats
        ela_arr = np.array(ela_image.convert("L"), dtype=np.float64)
        mean_diff = float(np.mean(ela_arr))
        std_diff = float(np.std(ela_arr))
        suspicious_pixels = int(np.sum(ela_arr > self.suspicious_threshold))
        total_pixels = ela_arr.size
        suspicious_pct = (suspicious_pixels / total_pixels) * 100 if total_pixels else 0

        # Score: higher = more suspicious (0-100)
        score = min(suspicious_pct * 5, 100.0)  # 20% suspicious pixels → 100 score

        return {
            "ela_image": ela_image,
            "score": round(score, 2),
            "max_diff": int(max_diff),
            "mean_diff": round(mean_diff, 2),
            "std_diff": round(std_diff, 2),
            "suspicious_pct": round(suspicious_pct, 2),
        }

    # ------------------------------------------------------------------
    # 2. Noise consistency analysis
    # ------------------------------------------------------------------

    def noise_consistency_analysis(self, image_bytes: bytes) -> dict:
        """
        Analyse noise patterns across blocks for inconsistencies.

        Tampered regions often have different noise characteristics.
        """
        img = Image.open(io.BytesIO(image_bytes)).convert("L")
        arr = np.array(img, dtype=np.float64)

        # Extract high-frequency noise via Laplacian approximation
        # Simple 3x3 Laplacian kernel
        from PIL import ImageFilter
        noise_img = img.filter(ImageFilter.Kernel(
            size=(3, 3),
            kernel=[-1, -1, -1, -1, 8, -1, -1, -1, -1],
            scale=1, offset=128,
        ))
        noise_arr = np.array(noise_img, dtype=np.float64) - 128.0

        # Divide into blocks and compute variance
        bs = self.noise_block_size
        h, w = noise_arr.shape
        block_vars: list[float] = []
        block_positions: list[tuple[int, int]] = []

        for y in range(0, h - bs + 1, bs):
            for x in range(0, w - bs + 1, bs):
                block = noise_arr[y:y + bs, x:x + bs]
                block_vars.append(float(np.var(block)))
                block_positions.append((x, y))

        if not block_vars:
            return {
                "score": 0.0,
                "inconsistent_blocks": 0,
                "total_blocks": 0,
                "noise_map": None,
            }

        var_arr = np.array(block_vars)
        mean_var = np.mean(var_arr)
        std_var = np.std(var_arr)

        # Z-score outlier detection
        inconsistent = 0
        if std_var > 0:
            z_scores = np.abs((var_arr - mean_var) / std_var)
            inconsistent = int(np.sum(z_scores > 2.0))

        total = len(block_vars)
        inconsistent_pct = (inconsistent / total) * 100 if total else 0

        # Build a noise variance map for heatmap generation
        rows = (h + bs - 1) // bs
        cols = (w + bs - 1) // bs
        noise_map = np.zeros((rows, cols), dtype=np.float64)
        idx = 0
        for r in range(rows):
            for c in range(cols):
                if idx < len(block_vars):
                    noise_map[r, c] = block_vars[idx]
                    idx += 1

        score = min(inconsistent_pct * 3, 100.0)

        return {
            "score": round(score, 2),
            "inconsistent_blocks": inconsistent,
            "total_blocks": total,
            "noise_map": noise_map,
        }

    # ------------------------------------------------------------------
    # 3. Copy-move detection (simplified)
    # ------------------------------------------------------------------

    def copy_move_detection(self, image_bytes: bytes) -> dict:
        """
        Simplified copy-move forgery detection using block matching.

        Divides image into blocks, computes features, and finds
        suspiciously similar blocks at different locations.
        """
        img = Image.open(io.BytesIO(image_bytes)).convert("L")
        arr = np.array(img, dtype=np.float64)

        block_size = 16
        stride = 8
        h, w = arr.shape

        # Extract block features (mean, std, gradient magnitude)
        features: list[tuple[float, float, float]] = []
        positions: list[tuple[int, int]] = []

        for y in range(0, h - block_size + 1, stride):
            for x in range(0, w - block_size + 1, stride):
                block = arr[y:y + block_size, x:x + block_size]
                mean = float(np.mean(block))
                std = float(np.std(block))
                # Gradient magnitude (simplified)
                gx = float(np.mean(np.abs(np.diff(block, axis=1))))
                features.append((mean, std, gx))
                positions.append((x, y))

        # Find duplicates: blocks with very similar features but far apart
        duplicate_count = 0
        suspicious_regions: list[dict] = []

        if len(features) > 1:
            feat_arr = np.array(features)
            # Only check a sample to keep it fast
            sample_size = min(len(features), 2000)
            indices = np.random.choice(len(features), sample_size, replace=False)

            for i in indices:
                diffs = np.abs(feat_arr - feat_arr[i])
                similarities = np.sum(diffs, axis=1)

                for j in range(len(features)):
                    if i == j:
                        continue
                    if similarities[j] < 2.0:  # Very similar
                        # Check if spatially distant
                        dx = abs(positions[i][0] - positions[j][0])
                        dy = abs(positions[i][1] - positions[j][1])
                        if dx > block_size * 2 or dy > block_size * 2:
                            duplicate_count += 1
                            if len(suspicious_regions) < 10:
                                suspicious_regions.append({
                                    "region_1": {"x": positions[i][0], "y": positions[i][1]},
                                    "region_2": {"x": positions[j][0], "y": positions[j][1]},
                                })

        # Score based on duplicate density
        total_blocks = len(features) or 1
        dup_ratio = duplicate_count / total_blocks
        score = min(dup_ratio * 500, 100.0)

        return {
            "score": round(score, 2),
            "suspicious_regions": suspicious_regions,
            "duplicate_count": duplicate_count,
        }

    # ------------------------------------------------------------------
    # Full analysis
    # ------------------------------------------------------------------

    def full_analysis(self, image_bytes: bytes) -> dict:
        """
        Run all three detection methods and produce a combined result.

        Returns a dict compatible with the API ``TamperingResult`` response.
        """
        details: list[str] = []

        # ELA
        try:
            ela = self.error_level_analysis(image_bytes)
            ela_score = ela["score"]
            details.append(f"ELA: {ela['suspicious_pct']:.1f}% suspicious pixels")
        except Exception as exc:
            ela = {"score": 0, "ela_image": None}
            ela_score = 0
            details.append(f"ELA analysis failed: {exc}")

        # Noise
        try:
            noise = self.noise_consistency_analysis(image_bytes)
            noise_score = noise["score"]
            details.append(
                f"Noise: {noise['inconsistent_blocks']}/{noise['total_blocks']} inconsistent blocks"
            )
        except Exception as exc:
            noise = {"score": 0, "noise_map": None}
            noise_score = 0
            details.append(f"Noise analysis failed: {exc}")

        # Copy-move
        try:
            cm = self.copy_move_detection(image_bytes)
            cm_score = cm["score"]
            details.append(f"Copy-move: {cm['duplicate_count']} potential duplicates")
        except Exception as exc:
            cm = {"score": 0}
            cm_score = 0
            details.append(f"Copy-move detection failed: {exc}")

        # Weighted combination
        combined = 0.5 * ela_score + 0.3 * noise_score + 0.2 * cm_score

        if combined < 30:
            risk_level = "CLEAN"
        elif combined < 60:
            risk_level = "SUSPICIOUS"
        else:
            risk_level = "LIKELY_TAMPERED"

        return {
            "tampering_score": round(combined, 2),
            "risk_level": risk_level,
            "ela_score": round(ela_score, 2),
            "noise_score": round(noise_score, 2),
            "copy_move_score": round(cm_score, 2),
            "details": details,
            # Keep internal data for heatmap generator
            "_ela_image": ela.get("ela_image"),
            "_noise_map": noise.get("noise_map"),
            "_suspicious_regions": cm.get("suspicious_regions", []),
        }
