"""Canonical 16-axis affinity schema shared by 0A polymers and 0C primitives."""

from __future__ import annotations

import math
from types import MappingProxyType
from typing import Any, Mapping, Sequence

AFFINITY_AXES: tuple[str, ...] = (
    "thermal_cryogenic",
    "thermal_temperate",
    "thermal_torrid",
    "pressure_low_vac",
    "pressure_ambient",
    "pressure_abyssal_supercritical",
    "medium_air_aerosol",
    "medium_liquid_solvent",
    "medium_solid_lithic",
    "medium_plasma_em",
    "metabolic_coupling",
    "cognitive_signal_coupling",
    "defensive_shell_role",
    "predatory_harvester_role",
    "mobility_locomotion_role",
    "realm_bleed_sensitivity",
)
AFFINITY_DIM = len(AFFINITY_AXES)
L2_TOLERANCE = 1e-4


def l2_norm(vector: Sequence[float]) -> float:
    return math.sqrt(sum(v * v for v in vector))


def l2_normalize(vector: Sequence[float]) -> tuple[float, ...]:
    norm = l2_norm(vector)
    if not math.isfinite(norm) or norm <= 0.0:
        raise ValueError("affinity vector must be finite and non-zero")
    return tuple(float(v) / norm for v in vector)


def validate_affinity_vector(raw: Any, label: str) -> tuple[float, ...]:
    """Stored vectors must already be unit length; they are never silently rescaled."""
    if not isinstance(raw, (list, tuple)) or len(raw) != AFFINITY_DIM:
        raise ValueError(f"{label}: affinity_vector must have {AFFINITY_DIM} entries")
    vector = tuple(float(v) for v in raw)
    if any(not math.isfinite(v) or v < 0.0 for v in vector):
        raise ValueError(f"{label}: affinity weights must be finite and >= 0")
    norm = l2_norm(vector)
    if abs(norm - 1.0) > L2_TOLERANCE:
        raise ValueError(f"{label}: affinity_vector L2 norm is {norm:.6f}, expected 1.0")
    return vector


def validate_axis_header(raw: Any, label: str) -> None:
    if tuple(raw) != AFFINITY_AXES:
        raise ValueError(f"{label}: affinity_axes does not match the canonical 16-axis order")


def validate_stat_weights(raw: Any, label: str) -> Mapping[str, float]:
    if not isinstance(raw, dict) or not raw:
        raise ValueError(f"{label}: stat_scaling_weights must be a non-empty object")
    weights = {str(k): float(v) for k, v in raw.items()}
    if any(not math.isfinite(v) or v <= 0.0 for v in weights.values()):
        raise ValueError(f"{label}: stat weights must be finite and > 0")
    if abs(sum(weights.values()) - 1.0) > 1e-6:
        raise ValueError(f"{label}: stat weights must sum to 1.0")
    return MappingProxyType(weights)
