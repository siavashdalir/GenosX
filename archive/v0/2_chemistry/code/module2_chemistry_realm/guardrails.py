from __future__ import annotations

import hashlib
import json
import math
import random
from collections.abc import Iterable, Mapping
from types import MappingProxyType
from typing import Any

from .exceptions import GuardrailViolationError, NonFiniteValueError

JsonPrimitive = str | int | float | bool | None


def assert_finite(value: float, field_name: str = "value") -> float:
    """Validate that a numeric scalar is finite (rejecting NaN and +/-Inf)."""
    f = float(value)
    if not math.isfinite(f):
        raise NonFiniteValueError(f"Non-finite numeric value in '{field_name}': {value!r}")
    return f


def clamp(value: float, low: float, high: float) -> float:
    f = assert_finite(value, "clamp_input")
    return max(low, min(high, f))


def deterministic_rng(world_seed: int, scope: str, entity_id: str = "") -> random.Random:
    """Create a platform-independent deterministic RNG from world seed and identifiers."""
    digest = hashlib.sha256(f"{int(world_seed)}|{scope}|{entity_id}".encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:16], "big", signed=False))


def _freeze_value(value: Any, *, field_path: str) -> Any:
    if value is None or isinstance(value, (bool, str, int)):
        return value
    if isinstance(value, float):
        return assert_finite(value, field_path)
    if isinstance(value, Mapping):
        frozen: dict[str, Any] = {}
        for k in sorted(value.keys(), key=lambda item: str(item)):
            key_str = str(k)
            frozen[key_str] = _freeze_value(value[k], field_path=f"{field_path}.{key_str}")
        return MappingProxyType(frozen)
    if isinstance(value, (list, tuple)):
        return tuple(
            _freeze_value(item, field_path=f"{field_path}[{idx}]")
            for idx, item in enumerate(value)
        )
    if isinstance(value, set):
        items = [_freeze_value(item, field_path=f"{field_path}{{set}}") for item in value]
        return tuple(sorted(items, key=lambda x: str(x)))
    return str(value)


def unfreeze_for_json(value: Any) -> Any:
    """Recursively convert frozen MappingProxyType/tuples back to plain JSON-serializable objects."""
    if isinstance(value, Mapping):
        return {str(k): unfreeze_for_json(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [unfreeze_for_json(item) for item in value]
    if isinstance(value, float):
        return assert_finite(value, "json_float")
    return value


def measure_depth(value: Any) -> int:
    """Compute container nesting depth (top-level Mapping is depth 1)."""
    if isinstance(value, Mapping):
        if not value:
            return 1
        return 1 + max(measure_depth(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        if not value:
            return 1
        return 1 + max(measure_depth(v) for v in value)
    return 0


def measure_json_bytes(value: Any) -> int:
    """Measure exact UTF-8 byte length of compact JSON serialization."""
    plain = unfreeze_for_json(value)
    encoded = json.dumps(plain, allow_nan=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return len(encoded)


def _collapse_to_depth(value: Any, remaining_depth: int) -> Any:
    if isinstance(value, Mapping):
        if remaining_depth <= 1:
            return json.dumps(unfreeze_for_json(value), allow_nan=False, separators=(",", ":"), sort_keys=True)
        return {
            str(k): _collapse_to_depth(v, remaining_depth - 1)
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        if remaining_depth <= 1:
            return json.dumps(unfreeze_for_json(value), allow_nan=False, separators=(",", ":"))
        return [_collapse_to_depth(item, remaining_depth - 1) for item in value]
    return value


def sanitize_and_freeze_emergent_params(
    raw: Mapping[str, Any] | None,
    *,
    mandatory_keys: Iterable[str] = (),
    max_depth: int = 4,
    max_bytes: int = 8192,
    prune_on_overflow: bool = True,
) -> MappingProxyType[str, Any]:
    """
    Enforce the Module 0/1/2 emergent_params guardrail:
      - Rejects NaN/Inf anywhere in the payload
      - Enforces max_depth <= 4 and UTF-8 JSON bytes <= 8192
      - Returns a deeply frozen MappingProxyType
    """
    if raw is None:
        return MappingProxyType({})
    if not isinstance(raw, Mapping):
        raise GuardrailViolationError(f"emergent_params must be a mapping, got {type(raw).__name__}")

    mandatory = set(mandatory_keys)
    working: dict[str, Any] = {}
    for k in sorted(raw.keys(), key=lambda x: str(x)):
        key_str = str(k)
        working[key_str] = _freeze_value(raw[k], field_path=f"emergent_params.{key_str}")

    if measure_depth(working) > max_depth:
        if not prune_on_overflow:
            raise GuardrailViolationError(
                f"emergent_params depth {measure_depth(working)} exceeds max_depth={max_depth}"
            )
        # First prune optional deep keys; if still too deep, collapse non-mandatory subtrees
        for key in sorted(list(working.keys()), reverse=True):
            if measure_depth(working) <= max_depth:
                break
            if key not in mandatory and measure_depth(working[key]) + 1 > max_depth:
                del working[key]
        if measure_depth(working) > max_depth:
            for key in list(working.keys()):
                if key not in mandatory and measure_depth(working[key]) + 1 > max_depth:
                    working[key] = _collapse_to_depth(working[key], max_depth - 1)
        if measure_depth(working) > max_depth:
            raise GuardrailViolationError(
                f"Mandatory emergent_params keys exceed max_depth={max_depth}"
            )

    if measure_json_bytes(working) > max_bytes:
        if not prune_on_overflow:
            raise GuardrailViolationError(
                f"emergent_params size {measure_json_bytes(working)} exceeds max_bytes={max_bytes}"
            )
        optional_keys = [k for k in working.keys() if k not in mandatory]
        # Prune largest optional keys first for deterministic minimum information loss
        optional_keys.sort(key=lambda k: (measure_json_bytes({k: working[k]}), k), reverse=True)
        for key in optional_keys:
            if measure_json_bytes(working) <= max_bytes:
                break
            del working[key]
        if measure_json_bytes(working) > max_bytes:
            raise GuardrailViolationError(
                f"Mandatory emergent_params keys exceed max_bytes={max_bytes}"
            )

    frozen = _freeze_value(working, field_path="emergent_params")
    assert isinstance(frozen, MappingProxyType)
    return frozen
