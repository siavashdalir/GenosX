"""Numeric sanitizers, epsilon bounds, and emergent_params immutability/size guardrails."""

from __future__ import annotations

import json
import math
from collections.abc import Mapping, Sequence
from types import MappingProxyType
from typing import Any

from module3_evolution_engine.constants import (
    EPSILON,
    MAX_EMERGENT_BYTES,
    MAX_EMERGENT_DEPTH,
)


class EmergentParamsError(ValueError):
    """Raised when emergent_params violates depth, byte size, type, or finiteness constraints."""


def ensure_finite(value: float, name: str = "value", default: float | None = None) -> float:
    """Validate that a numeric value is finite; fallback only if default is explicitly provided."""
    try:
        fval = float(value)
    except (TypeError, ValueError) as exc:
        if default is not None:
            return float(default)
        raise ValueError(f"Non-numeric value for {name}: {value!r}") from exc

    if not math.isfinite(fval):
        if default is not None:
            return float(default)
        raise ValueError(f"Non-finite value ({fval}) encountered for {name}")
    return fval


def clamp(value: float, low: float, high: float) -> float:
    """Clamp finite float into [low, high]."""
    fval = ensure_finite(value, "clamp_input")
    if fval < low:
        return float(low)
    if fval > high:
        return float(high)
    return fval


def epsilon_floor(value: float, floor: float = EPSILON) -> float:
    """Ensure positive divisor >= floor."""
    fval = ensure_finite(value, "divisor", default=floor)
    return fval if fval >= floor else floor


def safe_div(numerator: float, denominator: float, floor: float = EPSILON) -> float:
    """Division guarded by epsilon_floor and finiteness checks."""
    num = ensure_finite(numerator, "numerator", default=0.0)
    den = epsilon_floor(abs(ensure_finite(denominator, "denominator", default=floor)), floor=floor)
    result = num / den
    return ensure_finite(result, "safe_div_result", default=0.0)


def _sanitize_for_emergent(
    obj: Any,
    depth: int,
    max_depth: int,
) -> Any:
    """Recursively validate finiteness, depth, and convert dicts to MappingProxyType."""
    if depth > max_depth:
        raise EmergentParamsError(f"emergent_params exceeds max_depth={max_depth}")

    if obj is None or isinstance(obj, (bool, str, int)):
        return obj

    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise EmergentParamsError(f"emergent_params rejects non-finite float: {obj!r}")
        return obj

    if isinstance(obj, Mapping):
        if depth + 1 > max_depth and len(obj) > 0:
            raise EmergentParamsError(f"emergent_params mapping exceeds max_depth={max_depth}")
        frozen: dict[str, Any] = {}
        for k, v in obj.items():
            key_str = str(k)
            frozen[key_str] = _sanitize_for_emergent(v, depth + 1, max_depth)
        return MappingProxyType(frozen)

    if isinstance(obj, Sequence) and not isinstance(obj, (bytes, bytearray)):
        if depth + 1 > max_depth and len(obj) > 0:
            raise EmergentParamsError(f"emergent_params sequence exceeds max_depth={max_depth}")
        return tuple(_sanitize_for_emergent(item, depth + 1, max_depth) for item in obj)

    raise EmergentParamsError(f"Unsupported type inside emergent_params: {type(obj).__name__}")


def thaw_emergent_params(obj: Any) -> Any:
    """Convert frozen MappingProxyType/tuple structure back to JSON-serializable dict/list."""
    if isinstance(obj, Mapping):
        return {str(k): thaw_emergent_params(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [thaw_emergent_params(item) for item in obj]
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise EmergentParamsError(f"Non-finite float in emergent_params: {obj!r}")
        return obj
    return obj


def validate_emergent_params(
    params: Mapping[str, Any] | None,
    *,
    max_depth: int = MAX_EMERGENT_DEPTH,
    max_bytes: int = MAX_EMERGENT_BYTES,
) -> MappingProxyType[str, Any]:
    """Validate and freeze emergent_params against depth, byte size, and NaN/Inf invariants."""
    raw = params if params is not None else {}
    if not isinstance(raw, Mapping):
        raise EmergentParamsError(f"emergent_params must be a mapping, got {type(raw).__name__}")

    frozen = _sanitize_for_emergent(raw, depth=0, max_depth=max_depth)
    plain = thaw_emergent_params(frozen)
    encoded = json.dumps(plain, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    if len(encoded) > max_bytes:
        raise EmergentParamsError(
            f"emergent_params serialized size {len(encoded)} exceeds max_bytes={max_bytes}"
        )
    return frozen


def freeze_emergent_params(
    params: Mapping[str, Any] | None,
    *,
    max_depth: int = MAX_EMERGENT_DEPTH,
    max_bytes: int = MAX_EMERGENT_BYTES,
    prune_optional_keys: Sequence[str] = (),
) -> MappingProxyType[str, Any]:
    """Validate emergent_params, optionally pruning low-priority telemetry keys if oversized."""
    working = dict(params or {})
    try:
        return validate_emergent_params(working, max_depth=max_depth, max_bytes=max_bytes)
    except EmergentParamsError:
        for opt_key in prune_optional_keys:
            if opt_key in working:
                working.pop(opt_key, None)
                try:
                    return validate_emergent_params(working, max_depth=max_depth, max_bytes=max_bytes)
                except EmergentParamsError:
                    continue
        raise
