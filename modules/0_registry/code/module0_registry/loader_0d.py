"""Thread-safe atomic snapshot loader and topological DAG validator for Module 0D."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from types import MappingProxyType

from .evaluators_0d import CircularStatDependencyError, validate_stat_dag_topological
from .models_0d import (
    CaptureMinigameTemplate,
    EcologicalInteractionRule,
    MacroTraitRule,
    RegistrySnapshot0D,
    StatDefinition,
    TierCompoundingConfig,
)
from .loader_0d_progression import load_passive_domains, load_progression
from .validators import (
    RegistryLoadError,
    parse_emergent_params,
    reject_duplicate_id,
    require_finite,
    require_positive,
    require_unit_interval,
)


class Module0Registry0D:
    """Manages immutable 0D snapshots with topological DAG verification."""

    def __init__(self, data_dir: str | Path) -> None:
        self._data_dir = Path(data_dir)
        self._swap_lock = threading.Lock()
        self._snapshot: RegistrySnapshot0D | None = None

    @property
    def snapshot(self) -> RegistrySnapshot0D:
        if self._snapshot is None:
            raise RuntimeError("Module0Registry0D has not been loaded yet")
        return self._snapshot

    def load(self, strict: bool = True) -> RegistrySnapshot0D:
        quarantine: list[str] = []
        try:
            stat_doc = json.loads((self._data_dir / "stat_taxonomy.json").read_text(encoding="utf-8"))
            eco_doc = json.loads(
                (self._data_dir / "ecological_interaction_rules.json").read_text(encoding="utf-8")
            )
            mini_doc = json.loads(
                (self._data_dir / "capture_minigame_templates.json").read_text(encoding="utf-8")
            )

            stats: dict[str, StatDefinition] = {}
            for raw in stat_doc["stats"]:
                sid = str(raw["id"]).strip()
                reject_duplicate_id(stats, sid)
                emergent, warn = parse_emergent_params(raw.get("emergent_params"))
                if warn:
                    quarantine.append(f"stat:{sid}: {warn}")
                stats[sid] = StatDefinition(
                    id=sid,
                    name=str(raw["name"]).strip(),
                    min_tier=int(raw["min_tier"]),
                    parent_stat_ids=tuple(raw["parent_stat_ids"]),
                    base_scale=require_positive(float(raw["base_scale"]), "base_scale"),
                    max_soft_cap=require_positive(float(raw["max_soft_cap"]), "max_soft_cap"),
                    metabolic_cost_weight=require_unit_interval(
                        float(raw["metabolic_cost_weight"]), "metabolic_cost_weight"
                    ),
                    emergent_params=emergent,
                )

            if "locomotion_speed" not in stats or "reaction_time" not in stats:
                raise ValueError("stat_taxonomy must explicitly separate locomotion_speed and reaction_time")

            topo_order = validate_stat_dag_topological(stats)

            comp_raw = stat_doc["tier_compounding_equations"]
            ipw = comp_raw["intelligence_pressure_weights"]
            eb = comp_raw["extinction_backlash"]
            tier_cfg = TierCompoundingConfig(
                perception_weight=require_unit_interval(float(ipw["perception_weight"]), "perception_weight"),
                evasion_weight=require_unit_interval(float(ipw["evasion_weight"]), "evasion_weight"),
                metabolic_surplus_weight=require_unit_interval(
                    float(ipw["metabolic_surplus_weight"]), "metabolic_surplus_weight"
                ),
                brain_tax_coefficient=require_positive(
                    float(eb["brain_tax_coefficient"]), "brain_tax_coefficient"
                ),
                brain_tax_exponent=require_positive(
                    float(eb["brain_tax_exponent"]), "brain_tax_exponent"
                ),
                defense_cover_stats=tuple(eb["defense_cover_stats"]),
                surplus_buffer_weight=require_unit_interval(
                    float(eb["surplus_buffer_weight"]), "surplus_buffer_weight"
                ),
            )

            macros: list[MacroTraitRule] = []
            for raw_m in stat_doc["macro_trait_thresholds"]:
                req_stats = tuple(raw_m["required_stats"])
                if set(req_stats) - set(stats.keys()):
                    raise ValueError(f"Macro trait references unknown stat: {req_stats}")
                emergent, warn = parse_emergent_params(raw_m.get("emergent_params"))
                if warn:
                    quarantine.append(f"macro:{raw_m['macro_trait_id']}: {warn}")
                macros.append(
                    MacroTraitRule(
                        macro_trait_id=str(raw_m["macro_trait_id"]),
                        required_stats=req_stats,
                        min_organ_cluster_count=int(raw_m["min_organ_cluster_count"]),
                        min_normalized_threshold=require_unit_interval(
                            float(raw_m["min_normalized_threshold"]), "min_normalized_threshold"
                        ),
                        granted_bonus_tag=str(raw_m["granted_bonus_tag"]),
                        emergent_params=emergent,
                    )
                )

            vuln_axes = tuple(eco_doc["vulnerability_vector_axes"])
            purity_axes = tuple(eco_doc["survival_dna_purity_axes"])

            eco_rules: dict[str, EcologicalInteractionRule] = {}
            for raw_e in eco_doc["interaction_modes"]:
                eid = str(raw_e["id"])
                reject_duplicate_id(eco_rules, eid)
                if raw_e["purity_axis"] not in purity_axes:
                    raise ValueError(f"Unknown purity_axis: {raw_e['purity_axis']}")
                bad_stats = set(raw_e["stat_weights"].keys()) - set(stats.keys())
                if bad_stats:
                    raise ValueError(f"Ecological rule {eid} references unknown stats: {bad_stats}")
                emergent, warn = parse_emergent_params(raw_e.get("emergent_params"))
                if warn:
                    quarantine.append(f"eco:{eid}: {warn}")
                eco_rules[eid] = EcologicalInteractionRule(
                    id=eid,
                    description=str(raw_e["description"]),
                    purity_axis=str(raw_e["purity_axis"]),
                    base_logit_bias=require_finite(float(raw_e["base_logit_bias"]), "base_logit_bias"),
                    vulnerability_dot_weight=require_finite(
                        float(raw_e["vulnerability_dot_weight"]), "vulnerability_dot_weight"
                    ),
                    purity_bonus_weight=require_finite(
                        float(raw_e["purity_bonus_weight"]), "purity_bonus_weight"
                    ),
                    stat_weights=MappingProxyType(
                        {k: require_finite(float(v), k) for k, v in raw_e["stat_weights"].items()}
                    ),
                    fatigue_backlash_factor=require_unit_interval(
                        float(raw_e["fatigue_backlash_factor"]), "fatigue_backlash_factor"
                    ),
                    emergent_params=emergent,
                )

            minigames: dict[str, CaptureMinigameTemplate] = {}
            for raw_t in mini_doc["templates"]:
                tid = str(raw_t["id"])
                reject_duplicate_id(minigames, tid)
                gov = str(raw_t["governing_stat_id"])
                if gov not in stats:
                    raise ValueError(f"Minigame {tid} references unknown stat {gov}")
                emergent, warn = parse_emergent_params(raw_t.get("emergent_params"))
                if warn:
                    quarantine.append(f"minigame:{tid}: {warn}")
                minigames[tid] = CaptureMinigameTemplate(
                    id=tid,
                    governing_stat_id=gov,
                    name=str(raw_t["name"]),
                    mechanic_type=str(raw_t["mechanic_type"]),
                    base_window_ms=require_positive(float(raw_t["base_window_ms"]), "base_window_ms"),
                    stat_window_gain_ms_per_point=require_finite(
                        float(raw_t["stat_window_gain_ms_per_point"]),
                        "stat_window_gain_ms_per_point",
                    ),
                    base_clue_count=int(raw_t["base_clue_count"]),
                    stat_clue_threshold=require_positive(
                        float(raw_t["stat_clue_threshold"]), "stat_clue_threshold"
                    ),
                    base_decoy_count=int(raw_t["base_decoy_count"]),
                    difficulty_penalty_slope=require_unit_interval(
                        float(raw_t["difficulty_penalty_slope"]), "difficulty_penalty_slope"
                    ),
                    emergent_params=emergent,
                )

            if strict and quarantine:
                raise ValueError(f"Strict validation failed: {quarantine}")

            domains, full_scale = load_passive_domains(
                self._data_dir / "passive_survival_domains.json", set(stats)
            )
            progression = load_progression(
                self._data_dir / "evolutionary_progression_rules.json", set(stats)
            )

            staged = RegistrySnapshot0D(
                passive_domains=domains,
                trigger_full_scale=full_scale,
                progression=progression,
                schema_version=str(stat_doc.get("schema_version", "0D.1.0")),
                stats=MappingProxyType(stats),
                topological_order=topo_order,
                tier_compounding=tier_cfg,
                macro_traits=tuple(macros),
                vulnerability_axes=vuln_axes,
                purity_axes=purity_axes,
                ecological_rules=MappingProxyType(eco_rules),
                minigame_templates=MappingProxyType(minigames),
                quarantine_reasons=tuple(quarantine),
                is_fallback=False,
            )
            with self._swap_lock:
                self._snapshot = staged
            return staged

        except CircularStatDependencyError:
            raise
        except Exception as exc:
            raise RegistryLoadError(f"0D load failed: {exc}") from exc
