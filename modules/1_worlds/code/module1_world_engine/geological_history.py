"""Persistent, evidence-driven geological boundary detection.

Boundaries are candidate abiotic regime transitions derived from changes in
modeled state and/or temporally associated events. They are not Earth-like
chronostratigraphic labels or evidence of biological evolution.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
import math
from typing import Any, Iterable, Mapping


@dataclass(frozen=True, slots=True)
class GeologicalEvent:
    event_id: str
    age_myr: float
    event_type: str
    magnitude: float
    duration_myr: float
    spatial_fraction: float
    evidence: Mapping[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class GeologicalBoundary:
    age_myr: float
    rank: str
    transition_score: float
    contributing_event_ids: tuple[str, ...]
    state_changes: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


_STATE_SCALES = {
    "mantle_temperature_K": 2000.0,
    "surface_temperature_K": 300.0,
    "surface_pressure_atm": 1.0,
    "solvent_coverage": 1.0,
    "redox_score": 1.0,
    "tectonic_activity": 1.0,
    "magnetic_field_strength": 1.0,
}


def _finite(value: Any, field: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{field} must be finite")
    return number


def detect_geological_boundaries(
    events: Iterable[GeologicalEvent],
    state_history: Iterable[Mapping[str, Any]],
    *,
    period_threshold: float = 0.05,
    era_threshold: float = 0.15,
    eon_threshold: float = 0.30,
    minimum_persistence_myr: float = 5.0,
    minimum_boundary_spacing_myr: float = 100.0,
) -> list[GeologicalBoundary]:
    """Detect cumulative/persistent changes against the oldest sampled state.

    State history uses Myr-before-present and is sorted oldest-to-youngest.
    The score is a normalized engineering heuristic. It is cumulative against
    a baseline so gradual transitions are not missed by a per-step threshold.
    Threshold crossings must persist in later samples.
    """
    if not 0 < period_threshold <= era_threshold <= eon_threshold <= 1:
        raise ValueError("boundary thresholds must satisfy 0 < period <= era <= eon <= 1")
    if minimum_persistence_myr < 0 or minimum_boundary_spacing_myr < 0:
        raise ValueError("persistence and spacing must be non-negative")

    rows = sorted(
        (dict(row) for row in state_history),
        key=lambda row: _finite(row["age_myr"], "state age"),
        reverse=True,
    )
    if not rows:
        return []
    for row in rows:
        _finite(row["age_myr"], "state age")
    baseline = rows[0]
    evs = sorted(events, key=lambda event: event.age_myr, reverse=True)
    scored = []
    for row in rows:
        changes = []
        deltas = []
        for key, scale in _STATE_SCALES.items():
            if key not in baseline or key not in row:
                continue
            initial = _finite(baseline[key], key)
            current = _finite(row[key], key)
            delta = abs(current - initial) / max(scale, abs(initial), 1e-9)
            if delta >= period_threshold:
                changes.append(key)
                deltas.append(min(1.0, delta))
        score = max(deltas, default=0.0)
        scored.append((row, score, tuple(changes)))

    boundaries: list[GeologicalBoundary] = []
    max_score = max((score for _, score, _ in scored), default=0.0)
    band_count = int(max_score / period_threshold)
    last_boundary_age = float("inf")
    for band in range(1, band_count + 1):
        threshold = band * period_threshold
        candidate = next(
            ((row, score, changes) for row, score, changes in scored if score >= threshold),
            None,
        )
        if candidate is None:
            continue
        row, score, changes = candidate
        age = float(row["age_myr"])
        persistent = any(
            younger_score >= threshold
            and age - float(younger_row["age_myr"]) >= minimum_persistence_myr
            for younger_row, younger_score, _ in scored
            if float(younger_row["age_myr"]) < age
        )
        if not persistent:
            continue
        if last_boundary_age != float("inf") and last_boundary_age - age < minimum_boundary_spacing_myr:
            continue
        nearby = [
            event for event in evs
            if abs(float(event.age_myr) - age) <= max(10.0, float(event.duration_myr))
        ]
        rank = "EON" if score >= eon_threshold else "ERA" if score >= era_threshold else "PERIOD"
        boundaries.append(GeologicalBoundary(
            age_myr=age,
            rank=rank,
            transition_score=min(1.0, score),
            contributing_event_ids=tuple(event.event_id for event in nearby),
            state_changes=changes,
        ))
        last_boundary_age = age

    # Event-driven boundaries are admitted only when aggregate evidence is
    # spatially significant; crater diameter is not used as event duration.
    for event in evs:
        if any(abs(boundary.age_myr - event.age_myr) < minimum_boundary_spacing_myr
               for boundary in boundaries):
            continue
        event_score = (
            min(1.0, max(0.0, float(event.magnitude)))
            * math.sqrt(min(1.0, max(0.0, float(event.spatial_fraction))))
            * min(1.0, max(0.0, float(event.duration_myr)) / max(minimum_persistence_myr, 1e-9))
        )
        if event_score < period_threshold:
            continue
        boundaries.append(GeologicalBoundary(
            age_myr=float(event.age_myr),
            rank="EON" if event_score >= eon_threshold else "ERA" if event_score >= era_threshold else "PERIOD",
            transition_score=event_score,
            contributing_event_ids=(event.event_id,),
            state_changes=(),
        ))

    rank_order = {"PERIOD": 1, "ERA": 2, "EON": 3}
    boundaries.sort(key=lambda boundary: boundary.age_myr, reverse=True)
    collapsed: list[GeologicalBoundary] = []
    for boundary in boundaries:
        if collapsed and abs(collapsed[-1].age_myr - boundary.age_myr) < 1.0:
            if rank_order[boundary.rank] > rank_order[collapsed[-1].rank]:
                collapsed[-1] = boundary
        else:
            collapsed.append(boundary)
    return collapsed
