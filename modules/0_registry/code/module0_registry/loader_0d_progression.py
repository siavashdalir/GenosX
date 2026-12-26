"""Parsers for 0D passive_survival_domains.json and evolutionary_progression_rules.json."""

from __future__ import annotations

import json
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping

from .affinity import validate_stat_weights
from .models_0b import VALID_REALM_LEVELS
from .models_0d import (
    FLORA_STRATA_IDS,
    PASSIVE_DOMAIN_IDS,
    PASSIVE_TRIGGERS,
    AbilityLayerSpec,
    CompanionLevel,
    EvolutionaryProgressionRules,
    FloraStratumSpec,
    NeuralProfileRules,
    OrganMultiplexingRule,
    PassiveSurvivalDomain,
)
from .validators import deep_freeze_json, reject_duplicate_id, require_finite, require_positive, require_unit_interval


def _known_stats(weights: Mapping[str, Any], stat_ids: set[str], label: str) -> None:
    unknown = set(weights) - stat_ids
    if unknown:
        raise ValueError(f"{label}: unknown 0D stats {sorted(unknown)}")


def _positive_map(raw: Mapping[str, Any], label: str) -> Mapping[str, float]:
    if not raw:
        raise ValueError(f"{label} must not be empty")
    return MappingProxyType({k: require_positive(v, f"{label}.{k}") for k, v in raw.items()})


def load_passive_domains(path: Path, stat_ids: set[str]):
    doc = json.loads(path.read_text(encoding="utf-8"))
    full_scale = _positive_map(doc["trigger_full_scale"], "trigger_full_scale")
    if set(full_scale) != {"temp_swing_K", "pressure_log10_atm"}:
        raise ValueError("trigger_full_scale keys are wrong")

    domains: dict[str, PassiveSurvivalDomain] = {}
    for raw in doc["domains"]:
        did = raw["id"]
        reject_duplicate_id(domains, did)
        triggers = _positive_map(raw["physical_trigger_weights"], did)
        if set(triggers) - set(PASSIVE_TRIGGERS):
            raise ValueError(f"{did}: unknown physical triggers")
        weights = validate_stat_weights(raw["stat_weights"], did)
        _known_stats(weights, stat_ids, did)
        mediums = frozenset(raw["supported_mediums"])
        if not mediums or mediums - VALID_REALM_LEVELS:
            raise ValueError(f"{did}: invalid supported_mediums")
        domains[did] = PassiveSurvivalDomain(
            id=did,
            physical_trigger_weights=triggers,
            stat_weights=weights,
            supported_mediums=mediums,
            polymer_modifiers=_positive_map(raw["polymer_modifiers"], did),
            name=str(raw.get("name", did)),
            description=str(raw.get("description", "")),
            emergent_params=deep_freeze_json(raw.get("emergent_params", {})),
        )
    if set(domains) != PASSIVE_DOMAIN_IDS:
        raise ValueError("passive_survival_domains must define exactly the 16 domains")
    return MappingProxyType(domains), full_scale


def load_progression(path: Path, stat_ids: set[str]) -> EvolutionaryProgressionRules:
    doc = json.loads(path.read_text(encoding="utf-8"))

    layers = tuple(
        AbilityLayerSpec(
            layer=int(r["layer"]),
            id=str(r["id"]),
            min_abilities=int(r["min_abilities"]),
            max_abilities=int(r["max_abilities"]),
            open_ended=bool(r["open_ended"]),
            scales_with_biome_stress=bool(r.get("scales_with_biome_stress", r["open_ended"])),
            description=str(r.get("description", "")),
        )
        for r in doc["ability_layers"]
    )
    if [x.layer for x in layers] != [1, 2, 3, 4, 5, 6]:
        raise ValueError("ability_layers must be layers 1..6 in order")
    if any(not 1 <= x.min_abilities <= x.max_abilities for x in layers):
        raise ValueError("ability layer bounds are invalid")
    if any(
        hi.min_abilities > lo.min_abilities or hi.max_abilities > lo.max_abilities
        for lo, hi in zip(layers, layers[1:])
    ):
        raise ValueError("ability layers must taper upward")
    if layers[0].min_abilities < 4 or layers[5].max_abilities > 3:
        raise ValueError("layer 1 needs >= 4 abilities and layer 6 allows <= 3")

    organ_raw = doc["organ_multiplexing"]
    capacity = {k: int(v) for k, v in organ_raw["slot_capacity"].items()}
    ceiling = int(organ_raw["max_consolidated_organs"])
    organs = OrganMultiplexingRule(
        max_consolidated_organs=ceiling,
        slot_capacity=MappingProxyType(capacity),
        primitives_per_organ=int(organ_raw["primitives_per_organ"]),
        mechanism_category_slots=MappingProxyType(dict(organ_raw["mechanism_category_slots"])),
        exotic_slot=str(organ_raw["exotic_slot"]),
        role_to_organ_slot=MappingProxyType(dict(organ_raw.get("role_to_organ_slot", {}))),
    )
    used_slots = set(organs.mechanism_category_slots.values()) | set(organs.role_to_organ_slot.values()) | {organs.exotic_slot}
    if ceiling > 24 or sum(capacity.values()) > ceiling or min(capacity.values()) < 1:
        raise ValueError("organ slot capacities must be positive and total <= 24")
    if used_slots - set(capacity) or organs.primitives_per_organ < 1:
        raise ValueError("organ multiplexing references an unknown slot")

    levels: dict[str, CompanionLevel] = {}
    for n in range(1, 7):
        raw = doc["companion_progression_tree"][f"level_{n}"]
        levels[f"level_{n}"] = CompanionLevel(
            level=n,
            unlocked_layers=tuple(int(v) for v in raw["unlocked_layers"]),
            required_bond_fraction=require_unit_interval(raw["required_bond_fraction"], "bond"),
            stat_expression_scale=require_unit_interval(raw["stat_expression_scale"], "scale"),
            xp_threshold=int(raw.get("xp_threshold", 0)),
            unlocked_ability_layer=int(raw.get("unlocked_ability_layer", n)),
            stat_multiplier=require_positive(raw.get("stat_multiplier", 1.0), "stat_multiplier"),
            organ_slot_bonus=int(raw.get("organ_slot_bonus", 0)),
            unlock_descriptor=str(raw.get("unlock_descriptor", "")),
        )
        if levels[f"level_{n}"].xp_threshold < 0 or levels[f"level_{n}"].organ_slot_bonus < 0:
            raise ValueError(f"level_{n}: XP threshold and organ-slot bonus must be non-negative")
        if not 1 <= levels[f"level_{n}"].unlocked_ability_layer <= 6:
            raise ValueError(f"level_{n}: unlocked ability layer must be 1..6")
    ordered_levels = [levels[f"level_{n}"] for n in range(1, 7)]
    if ordered_levels[0].xp_threshold != 0 or any(
        b.xp_threshold <= a.xp_threshold for a, b in zip(ordered_levels, ordered_levels[1:])
    ):
        raise ValueError("companion XP thresholds must start at 0 and increase strictly")
    if any(b.unlocked_ability_layer < a.unlocked_ability_layer for a, b in zip(ordered_levels, ordered_levels[1:])):
        raise ValueError("companion unlocked ability layers must be non-decreasing")

    np_raw = doc["neural_profile"]
    for key in ("reference_stats", "iq_stat_weights", "eq_stat_weights"):
        _known_stats(np_raw[key], stat_ids, f"neural_profile.{key}")
    if set(np_raw["iq_stat_weights"]) - set(np_raw["reference_stats"]):
        raise ValueError("neural_profile is missing reference stats")
    neural = NeuralProfileRules(
        reference_stats=_positive_map(np_raw["reference_stats"], "reference_stats"),
        iq_stat_weights=validate_stat_weights(np_raw["iq_stat_weights"], "iq_stat_weights"),
        eq_stat_weights=validate_stat_weights(np_raw["eq_stat_weights"], "eq_stat_weights"),
        reference_nerve_velocity_m_s=require_positive(
            np_raw["reference_nerve_velocity_m_s"], "reference_nerve_velocity"
        ),
        velocity_exponent=require_positive(np_raw["velocity_exponent"], "velocity_exponent"),
        reference_metabolic_drag=require_positive(
            np_raw["reference_metabolic_drag"], "reference_drag"
        ),
        drag_sensitivity=require_positive(np_raw["drag_sensitivity"], "drag_sensitivity"),
        compensation_strengths=MappingProxyType(
            {
                k: require_unit_interval(np_raw["compensation_strengths"][k], k)
                for k in ("ganglia_clustering", "em_ionic_relay", "endosymbiotic_neural_hub")
            }
        ),
        min_iq_equivalent=require_finite(np_raw["tech_gate"]["min_iq_equivalent"], "iq_gate"),
        min_coordination_norm=require_unit_interval(
            np_raw["tech_gate"]["min_coordination_norm"], "coordination_gate"
        ),
        min_tech_potential_norm=require_unit_interval(
            np_raw["tech_gate"]["min_tech_potential_norm"], "tech_gate"
        ),
    )

    flora: dict[str, FloraStratumSpec] = {}
    for fid, raw in doc["flora_strata"].items():
        spec = FloraStratumSpec(
            id=fid,
            max_organs=int(raw["max_organs"]),
            min_layer1_abilities=int(raw["min_layer1_abilities"]),
            min_layer1_defense_abilities=int(raw["min_layer1_defense_abilities"]),
            max_fractal_depth=int(raw["max_fractal_depth"]),
            max_specular_cap=require_unit_interval(raw["max_specular_cap"], fid),
            max_triangles_lod0=int(raw["max_triangles_lod0"]),
            lod_billboard_distance_m=require_positive(raw["lod_billboard_distance_m"], fid),
            name=str(raw.get("name", fid)),
            primary_functional_nodes=tuple(str(v) for v in raw.get("primary_functional_nodes", ())),
            emergent_params=deep_freeze_json(raw.get("emergent_params", {})),
        )
        if not 1 <= spec.max_organs <= ceiling or spec.max_triangles_lod0 < 1:
            raise ValueError(f"{fid}: organ or render budget out of bounds")
        if not 0 <= spec.min_layer1_defense_abilities <= spec.min_layer1_abilities:
            raise ValueError(f"{fid}: defense requirement exceeds layer-1 minimum")
        flora[fid] = spec
    if set(flora) != FLORA_STRATA_IDS:
        raise ValueError("flora_strata must define exactly the 6 strata")
    if flora["ACTIVE_DEFENSE_CARNIVOROUS"].min_layer1_defense_abilities < 4:
        raise ValueError("active-defense flora require >= 4 layer-1 defense abilities")

    return EvolutionaryProgressionRules(
        ability_layers=layers,
        scaling_weights=validate_stat_weights(doc["scaling_weights"], "scaling_weights"),
        organ_multiplexing=organs,
        companion_levels=MappingProxyType(levels),
        neural_profile=neural,
        flora_strata=MappingProxyType(flora),
        iq_eq_calibration=deep_freeze_json(np_raw.get("gemini_reference_calibration", {})),
    )
