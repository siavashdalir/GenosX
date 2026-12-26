"""Finite-value validation, physics clamping, and emergent_params sanitization."""

from __future__ import annotations

import json
import math
from types import MappingProxyType
from typing import Any

MAX_EMERGENT_DEPTH = 4
MAX_EMERGENT_BYTES = 8192

MIN_KELVIN = 1.0
MAX_KELVIN = 15000.0
MIN_PRESSURE_ATM = 1e-9
MAX_PRESSURE_ATM = 1e6
MIN_ORBITAL_AU = 0.01
MAX_ORBITAL_AU = 500.0
MIN_MASS_EARTH = 1e-4
MAX_MASS_EARTH = 5000.0
MIN_RADIUS_EARTH = 0.05
MAX_RADIUS_EARTH = 50.0


def clamp_finite(
    value: float,
    low: float,
    high: float,
    default: float | None = None,
) -> float:
    """Clamp value into [low, high], guarding against NaN and Inf."""
    fallback = low if default is None else default
    try:
        num = float(value)
    except (TypeError, ValueError):
        return float(max(low, min(high, fallback)))
    if not math.isfinite(num):
        if math.isnan(num):
            return float(max(low, min(high, fallback)))
        return float(high if num > 0 else low)
    if num < low:
        return float(low)
    if num > high:
        return float(high)
    return float(num)


def ensure_finite(value: float, default: float = 0.0) -> float:
    """Return float(value) if finite, otherwise finite default."""
    try:
        num = float(value)
    except (TypeError, ValueError):
        return float(default)
    return float(num) if math.isfinite(num) else float(default)


def _sanitize_value(value: Any, depth: int) -> Any:
    if depth > MAX_EMERGENT_DEPTH:
        raise ValueError(f"emergent_params exceeded max_depth={MAX_EMERGENT_DEPTH}")
    if value is None or isinstance(value, (bool, str, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("NaN/Inf is forbidden in emergent_params")
        return value
    if isinstance(value, (list, tuple)):
        return tuple(_sanitize_value(v, depth + 1) for v in value)
    if isinstance(value, (dict, MappingProxyType)):
        cleaned: dict[str, Any] = {}
        for k, v in value.items():
            key = str(k)
            try:
                cleaned[key] = _sanitize_value(v, depth + 1)
            except ValueError:
                # Strip non-finite leaf scalars; re-raise structural depth errors if needed
                if isinstance(v, float) and not math.isfinite(v):
                    continue
                raise
        return MappingProxyType(cleaned)
    return str(value)


def _unfreeze_for_json(obj: Any) -> Any:
    if isinstance(obj, MappingProxyType):
        return {k: _unfreeze_for_json(v) for k, v in obj.items()}
    if isinstance(obj, dict):
        return {k: _unfreeze_for_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_unfreeze_for_json(v) for v in obj]
    return obj


def sanitize_emergent_params(raw: dict[str, Any] | MappingProxyType[str, Any] | None) -> MappingProxyType[str, Any]:
    """Enforce MappingProxyType, max_depth=4, max_bytes=8192, and NaN/Inf rejection."""
    if not raw:
        return MappingProxyType({})
    frozen = _sanitize_value(dict(raw), depth=1)
    if not isinstance(frozen, MappingProxyType):
        frozen = MappingProxyType({})

    encoded = json.dumps(_unfreeze_for_json(frozen), sort_keys=True).encode("utf-8")
    if len(encoded) <= MAX_EMERGENT_BYTES:
        return frozen

    # Deterministic truncation if caller passed oversized emergent metadata
    trimmed: dict[str, Any] = {}
    for key in sorted(frozen.keys()):
        candidate = {**trimmed, key: frozen[key]}
        cand_bytes = len(json.dumps(_unfreeze_for_json(candidate), sort_keys=True).encode("utf-8"))
        if cand_bytes <= MAX_EMERGENT_BYTES:
            trimmed[key] = frozen[key]
        else:
            break
    return MappingProxyType(trimmed)


def emergent_to_dict(params: MappingProxyType[str, Any] | dict[str, Any]) -> dict[str, Any]:
    """Convert frozen MappingProxyType back to plain JSON-serializable dict."""
    return _unfreeze_for_json(params)
