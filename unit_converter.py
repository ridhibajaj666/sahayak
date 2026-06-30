"""
Area unit conversions for Indian land records.

Supports acres, guntas, hectares, bigha, and square meters.
"""
from __future__ import annotations

# Conversion factors to square meters (canonical base unit)
_TO_SQ_METERS: dict[str, float] = {
    "SQ_METERS": 1.0,
    "ACRES": 4046.8564224,
    "GUNTAS": 101.17141056,   # 1 acre = 40 guntas → 1 gunta = 4046.86 / 40
    "HECTARES": 10_000.0,
    "BIGHA": 2529.2852640,    # 1 bigha ≈ 0.625 acres (UP/Bihar standard)
}


def convert_area(value: float, from_unit: str, to_unit: str) -> float:
    """
    Convert an area *value* from *from_unit* to *to_unit*.

    Units are case-insensitive and accept both ``'ACRES'`` and ``'acres'``.
    Raises ``ValueError`` for unknown units.
    """
    from_key = from_unit.upper()
    to_key = to_unit.upper()

    if from_key not in _TO_SQ_METERS:
        raise ValueError(f"Unknown source unit: {from_unit}")
    if to_key not in _TO_SQ_METERS:
        raise ValueError(f"Unknown target unit: {to_unit}")

    # value → sq meters → target
    sq_meters = value * _TO_SQ_METERS[from_key]
    return sq_meters / _TO_SQ_METERS[to_key]


def normalize_to_hectares(value: float, unit: str) -> float:
    """Convenience: convert *value* in *unit* to hectares."""
    return convert_area(value, unit, "HECTARES")
