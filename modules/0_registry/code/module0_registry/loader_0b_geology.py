"""Parser and validator for the hierarchical 0B geologic/perturbation contract."""

from __future__ import annotations

import json
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping

from .models_0b import (
    PERTURBATION_IDS,
    CanonicalEonArchetype,
    EonSlot,
    GeologicTimescale,
    PerturbationDescriptor,
)
from .validators import (
    deep_freeze_json,
    reject_duplicate_id,
    require_finite,
    require_positive,
    require_unit_interval,
)

BIOME_STRATA = frozenset(
    {
        "surface", "ocean", "atmosphere", "subsurface", "abyssal", "coastal",
        "lithic", "vent", "shallow_subsurface", "deep_trench", "alpine_ridge", "all",
    }
)
REFUGIA_TYPES = frozenset({"deep_trench", "subsurface", "vent"})


def _range(raw: Any, label: str, *, strictly_positive: bool = False) -> tuple[float, float]:
    if not isinstance(raw, (list, tuple)) or len(raw) != 2:
        raise ValueError(f"{label}: expected a two-value range")
    lo, hi = (require_finite(v, label) for v in raw)
    if lo < 0.0 or lo > hi or (strictly_positive and lo <= 0.0):
        raise ValueError(f"{label}: invalid range [{lo}, {hi}]")
    return lo, hi


def _count_range(raw: Any, label: str) -> tuple[int, int]:
    lo, hi = _range(raw, label)
    if lo < 1 or lo != int(lo) or hi != int(hi):
        raise ValueError(f"{label}: counts must be positive integers")
    return int(lo), int(hi)


def load_geology(
    path: Path,
) -> tuple[GeologicTimescale, Mapping[str, PerturbationDescriptor]]:
    doc = json.loads(path.read_text(encoding="utf-8"))
    if doc.get("schema_version") != "0B.3.0":
        raise ValueError("geologic_timescale_and_perturbations.json must use schema 0B.3.0")
    ts = doc["timescale"]

    slots: list[EonSlot] = []
    seen_slots: set[str] = set()
    for raw in ts["eon_slots"]:
        eid = str(raw["id"]).strip()
        reject_duplicate_id(seen_slots, eid)
        seen_slots.add(eid)
        duration = _range(raw["duration_myr_range"], f"{eid}.duration_myr_range", strictly_positive=True)
        gate_requirements = tuple(str(v) for v in raw["biotic_gate_requirements"])
        slot = EonSlot(
            id=eid,
            required=bool(raw["required"]),
            era_bearing=bool(raw["era_bearing"]),
            biotic_allowed=bool(raw["biotic_allowed"]),
            duration_myr_range=duration,
            redox_marker=str(raw["redox_marker"]),
            catalytic_marker=str(raw["catalytic_marker"]),
            biotic_gate_requirements=gate_requirements,
        )
        if slot.biotic_allowed and not gate_requirements:
            raise ValueError(f"{eid}: biotic eons need explicit gate requirements")
        if not slot.era_bearing and slot.biotic_allowed:
            raise ValueError(f"{eid}: a non-era-bearing eon cannot allow biotic evolution")
        slots.append(slot)

    eon_count = _count_range(ts["eon_count_range"], "eon_count_range")
    era_count = _count_range(
        ts["eras_per_era_bearing_eon_range"], "eras_per_era_bearing_eon_range"
    )
    period_count = _count_range(ts["periods_per_era_range"], "periods_per_era_range")
    era_duration = _range(ts["era_duration_myr_range"], "era_duration_myr_range", strictly_positive=True)
    period_duration = _range(
        ts["period_duration_myr_range"], "period_duration_myr_range", strictly_positive=True
    )

    thresholds = {
        name: require_unit_interval(ts["boundary_severity_thresholds"][name], name)
        for name in ("PERIOD", "ERA", "EON")
    }
    if not thresholds["PERIOD"] < thresholds["ERA"] < thresholds["EON"]:
        raise ValueError("boundary thresholds must increase PERIOD < ERA < EON")

    gates_raw = ts["abiotic_to_biotic_gate"]
    if gates_raw.get("requires_stable_solvent") is not True:
        raise ValueError("Abiotic-to-biotic gate must require a stable solvent")
    if gates_raw.get("requires_persistent_energy_gradient") is not True:
        raise ValueError("Abiotic-to-biotic gate must require a persistent energy gradient")
    gates = dict(gates_raw)
    for key in ("minimum_redox_transition_score", "minimum_catalytic_network_score"):
        gates[key] = require_unit_interval(gates[key], key)

    markers_raw = ts["transition_markers"]
    if set(markers_raw) != {"redox_transition", "catalytic_transition", "biotic_gate"}:
        raise ValueError("transition_markers must define redox_transition, catalytic_transition, biotic_gate")
    for key in ("redox_transition", "catalytic_transition"):
        if not markers_raw[key] or any(not str(v).strip() for v in markers_raw[key]):
            raise ValueError(f"transition_markers.{key} cannot be empty")
    if not str(markers_raw["biotic_gate"]).strip():
        raise ValueError("transition_markers.biotic_gate cannot be empty")

    bottleneck = {
        name: require_unit_interval(ts["bottleneck_severity_thresholds"][name], name)
        for name in ("minor", "major", "mass_extinction")
    }
    if not bottleneck["minor"] < bottleneck["major"] < bottleneck["mass_extinction"]:
        raise ValueError("bottleneck thresholds must increase minor < major < mass_extinction")

    lo, hi = eon_count
    required_count = sum(slot.required for slot in slots)
    if not (required_count <= lo and len(slots) >= hi):
        raise ValueError("eon_slots cannot satisfy eon_count_range")
    minimum_period_stack = period_count[0] * period_duration[0]
    minimum_era_stack = max(era_duration[0], minimum_period_stack)
    minimum_eon_stack = era_count[0] * minimum_era_stack
    for slot in slots:
        if slot.era_bearing and slot.duration_myr_range[1] < minimum_eon_stack:
            raise ValueError(f"{slot.id}: too short to hold the minimum era/period hierarchy")

    archetypes: list[CanonicalEonArchetype] = []
    seen_archetypes: set[str] = set()
    for index, raw in enumerate(ts.get("canonical_eon_archetypes", [])):
        eid = str(raw["id"]).strip()
        reject_duplicate_id(seen_archetypes, eid)
        seen_archetypes.add(eid)
        order_index = int(raw["order_index"])
        if order_index != index:
            raise ValueError("canonical_eon_archetypes must be sorted by contiguous order_index")
        archetype = CanonicalEonArchetype(
            id=eid,
            name=str(raw["name"]),
            order_index=order_index,
            duration_myr_range=_range(raw["duration_myr_range"], f"{eid}.duration_myr_range", strictly_positive=True),
            eras_per_eon=_count_range(raw["eras_per_eon"], f"{eid}.eras_per_eon"),
            periods_per_era=_count_range(raw["periods_per_era"], f"{eid}.periods_per_era"),
            abiotic_to_biotic_gate=bool(raw["abiotic_to_biotic_gate"]),
            redox_transition_marker=str(raw["redox_transition_marker"]),
            catalytic_transition_marker=str(raw["catalytic_transition_marker"]),
            bottleneck_severity_threshold=require_unit_interval(raw["bottleneck_severity_threshold"], f"{eid}.bottleneck_severity_threshold"),
            emergent_params=deep_freeze_json(raw.get("emergent_params", {})),
        )
        archetypes.append(archetype)
    if archetypes:
        if len(archetypes) != eon_count[1]:
            raise ValueError("canonical_eon_archetypes must cover the maximum configured eon count")
        if any(a.eras_per_eon[0] < era_count[0] or a.periods_per_era[0] < period_count[0] for a in archetypes):
            raise ValueError("canonical eon archetype hierarchy is below global era/period bounds")
        if archetypes[0].abiotic_to_biotic_gate:
            raise ValueError("the first canonical eon archetype must remain pre-biotic")

    timescale = GeologicTimescale(
        eon_count_range=eon_count,
        eras_per_era_bearing_eon_range=era_count,
        periods_per_era_range=period_count,
        era_duration_myr_range=era_duration,
        period_duration_myr_range=period_duration,
        boundary_severity_thresholds=MappingProxyType(thresholds),
        eon_slots=tuple(slots),
        abiotic_to_biotic_gate=deep_freeze_json(gates),
        transition_markers=deep_freeze_json(markers_raw),
        bottleneck_severity_thresholds=MappingProxyType(bottleneck),
        canonical_eon_archetypes=tuple(archetypes),
    )

    perturbations: dict[str, PerturbationDescriptor] = {}
    raw_perturbations = doc["perturbations"]
    if not isinstance(raw_perturbations, list):
        raise ValueError("perturbations must be a list of descriptors")
    for raw in raw_perturbations:
        pid = str(raw["id"])
        reject_duplicate_id(perturbations, pid)
        strata = tuple(str(v) for v in raw["affected_biome_strata"])
        if not strata or set(strata) - BIOME_STRATA:
            raise ValueError(f"{pid}: invalid physical affected_biome_strata {strata}")
        severity = _range(raw["severity_range"], f"{pid}.severity_range")
        if severity[1] > 1.0:
            raise ValueError(f"{pid}: severity_range must lie within [0, 1]")
        duration = _range(raw["duration_myr_range"], f"{pid}.duration_myr_range", strictly_positive=True)
        refugia_raw = raw["refugia_survival_bias"]
        if set(refugia_raw) != REFUGIA_TYPES:
            raise ValueError(f"{pid}: refugia_survival_bias must define {sorted(REFUGIA_TYPES)}")
        refugia = MappingProxyType(
            {k: require_unit_interval(v, f"{pid}.refugia_survival_bias.{k}") for k, v in refugia_raw.items()}
        )
        connection = raw["biome_connectivity_modifier"]
        mode = str(connection["mode"]).upper()
        if mode not in {"OPEN", "CLOSE", "NEUTRAL"}:
            raise ValueError(f"{pid}: connectivity mode must be OPEN, CLOSE, or NEUTRAL")
        magnitude = require_unit_interval(connection["magnitude"], f"{pid}.connectivity_magnitude")
        if mode == "NEUTRAL" and magnitude != 0.0:
            raise ValueError(f"{pid}: NEUTRAL connectivity must have zero magnitude")
        perturbations[pid] = PerturbationDescriptor(
            id=pid,
            severity_range=severity,
            duration_myr_range=duration,
            affected_biome_strata=strata,
            refugia_survival_bias=refugia,
            depth_attenuation=require_unit_interval(raw["depth_attenuation"], f"{pid}.depth_attenuation"),
            biome_connectivity_mode=mode,
            biome_connectivity_magnitude=magnitude,
            realm_bleed_multiplier=require_positive(raw["realm_bleed_multiplier"], f"{pid}.realm_bleed_multiplier"),
            name=str(raw.get("name", pid)),
            source_affected_biome_strata=tuple(str(v) for v in raw.get("source_affected_biome_strata", ())),
            source_severity_range=_range(raw["source_severity_range"], f"{pid}.source_severity_range") if raw.get("source_severity_range") else None,
            source_duration_myr_range=_range(raw["source_duration_myr_range"], f"{pid}.source_duration_myr_range", strictly_positive=True) if raw.get("source_duration_myr_range") else None,
            source_refugia_survival_bias=require_unit_interval(raw["source_refugia_survival_bias"], f"{pid}.source_refugia_survival_bias") if isinstance(raw.get("source_refugia_survival_bias"), (int, float)) else None,
            source_biome_connectivity_modifier=require_finite(raw["source_biome_connectivity_modifier"], f"{pid}.source_biome_connectivity_modifier") if isinstance(raw.get("source_biome_connectivity_modifier"), (int, float)) else None,
            emergent_params=deep_freeze_json(raw.get("emergent_params", {})),
        )
    if set(perturbations) != PERTURBATION_IDS:
        raise ValueError("perturbations must define exactly the 8 standard descriptors")
    return timescale, MappingProxyType(perturbations)
