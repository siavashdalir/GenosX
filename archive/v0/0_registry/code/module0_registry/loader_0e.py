"""Thread-safe atomic snapshot loader and validator for Module 0E."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from types import MappingProxyType

from .models_0e import (
    VALID_ANATOMY_BIAS_MODES,
    AnatomyBiasProfile,
    FloraPerformanceDefaults,
    HeroArchetypeSpec,
    HumanHostArchetype,
    KinematicGraceAttractors,
    RegistrySnapshot0E,
    TopologicalAttractors,
)
from .validators import parse_emergent_params, require_finite, require_positive, require_unit_interval


def build_fallback_snapshot_0e(
    reasons: tuple[str, ...] = (),
) -> RegistrySnapshot0E:
    """Minimal deterministic fallback for 0E."""
    hero = HeroArchetypeSpec(
        id="Quadruped_Mammal",
        symmetry_mode="BILATERAL",
        preferred_limb_pairs=2,
        upright_spine_bias=0.15,
        cranial_elevation_ratio=0.62,
        default_gait_key="QUADRUPED_TROT",
    )
    profile = AnatomyBiasProfile(
        mode="RELATABLE_ALIEN",
        description="Fallback Relatable Alien Profile",
        topological=TopologicalAttractors(0.72, 0.38, 0.18, 0.68, 1, 6, 2, 0.52, 0.78),
        kinematic_grace=KinematicGraceAttractors(
            gait_phase_offsets=MappingProxyType({"QUADRUPED_TROT": (0.0, 0.5, 0.5, 0.0)}),
            head_eye_stabilization_weight=0.74,
            spine_s_curve_anticipation_weight=0.78,
            breathing_motion_weight=0.70,
            tail_counterbalance_weight=0.75,
            purity_posture_weights=MappingProxyType({"Predation": 0.5, "Evasion": 0.5}),
            beauty_critic_grace_floor=0.60,
        ),
        flora_defaults=FloraPerformanceDefaults(True, 0.22, 4, 0.40, 55.0),
    )
    return RegistrySnapshot0E(
        schema_version="0E.fallback",
        universal_functional_nodes=(
            "CORE_CHASSIS",
            "LOCOMOTION_APPENDAGE",
            "SENSORY_CLUSTER",
            "HARVESTER_MANIPULATOR",
            "METABOLIC_ENGINE",
            "EXOTIC_CONDUIT",
        ),
        hero_archetypes=MappingProxyType({"Quadruped_Mammal": hero}),
        human_host_archetype=HumanHostArchetype(
            hero_archetype_id="Quadruped_Mammal",
            predator_seed_enabled=True,
            co_evolution_seed_role="FALLBACK",
            baseline_stats=MappingProxyType({"mass": 70.0}),
        ),
        bias_profiles=MappingProxyType({"RELATABLE_ALIEN": profile}),
        quarantine_reasons=reasons,
        is_fallback=True,
    )


class Module0Registry0E:
    """Manages immutable 0E snapshots with cross-checks against 0D stats/purity axes."""

    def __init__(
        self,
        data_dir: str | Path,
        valid_0d_stats: set[str] | None = None,
        valid_0d_purity_axes: set[str] | None = None,
    ) -> None:
        self._data_dir = Path(data_dir)
        self._valid_0d_stats = valid_0d_stats
        self._valid_0d_purity_axes = valid_0d_purity_axes
        self._swap_lock = threading.Lock()
        self._snapshot: RegistrySnapshot0E | None = None

    @property
    def snapshot(self) -> RegistrySnapshot0E:
        if self._snapshot is None:
            raise RuntimeError("Module0Registry0E has not been loaded yet")
        return self._snapshot

    def load(self, strict: bool = False) -> RegistrySnapshot0E:
        quarantine: list[str] = []
        try:
            doc = json.loads((self._data_dir / "anatomy_bias_db.json").read_text(encoding="utf-8"))
            nodes = tuple(doc["universal_functional_nodes"])

            heroes: dict[str, HeroArchetypeSpec] = {}
            for hid, raw_h in doc["shrinkwrap_hero_archetypes"].items():
                emergent, warn = parse_emergent_params(raw_h.get("emergent_params"))
                if warn:
                    quarantine.append(f"hero:{hid}: {warn}")
                heroes[hid] = HeroArchetypeSpec(
                    id=hid,
                    symmetry_mode=str(raw_h["symmetry_mode"]),
                    preferred_limb_pairs=int(raw_h["preferred_limb_pairs"]),
                    upright_spine_bias=require_unit_interval(
                        float(raw_h["upright_spine_bias"]), "upright_spine_bias"
                    ),
                    cranial_elevation_ratio=require_unit_interval(
                        float(raw_h["cranial_elevation_ratio"]), "cranial_elevation_ratio"
                    ),
                    default_gait_key=str(raw_h["default_gait_key"]),
                    emergent_params=emergent,
                )

            host_raw = doc["human_host_archetype"]
            host_hero = str(host_raw["hero_archetype_id"])
            if host_hero not in heroes:
                raise ValueError(f"human_host_archetype references unknown hero: {host_hero}")
            host_stats = {
                k: require_finite(float(v), f"host_stat[{k}]")
                for k, v in host_raw["baseline_stats"].items()
            }
            if self._valid_0d_stats is not None:
                bad = set(host_stats.keys()) - self._valid_0d_stats
                if bad:
                    raise ValueError(f"human_host_archetype unknown 0D stats: {sorted(bad)}")
            host_ep, warn = parse_emergent_params(host_raw.get("emergent_params"))
            if warn:
                quarantine.append(f"host: {warn}")
            human_host = HumanHostArchetype(
                hero_archetype_id=host_hero,
                predator_seed_enabled=bool(host_raw["predator_seed_enabled"]),
                co_evolution_seed_role=str(host_raw["co_evolution_seed_role"]),
                baseline_stats=MappingProxyType(host_stats),
                emergent_params=host_ep,
            )

            profiles: dict[str, AnatomyBiasProfile] = {}
            for mode, raw_p in doc["bias_modes"].items():
                if mode not in VALID_ANATOMY_BIAS_MODES:
                    raise ValueError(f"Invalid anatomy bias mode: {mode}")
                t_raw = raw_p["topological_attractors"]
                k_raw = raw_p["kinematic_and_grace_attractors"]
                f_raw = raw_p["flora_performance_defaults"]

                min_lp = int(t_raw["min_limb_pairs"])
                max_lp = int(t_raw["max_limb_pairs"])
                pref_lp = int(t_raw["preferred_limb_pairs"])
                if not (0 <= min_lp <= pref_lp <= max_lp):
                    raise ValueError(f"Invalid limb pair bounds in {mode}")

                purity_weights = {
                    ax: require_unit_interval(float(w), f"{mode}.purity[{ax}]")
                    for ax, w in k_raw["purity_posture_weights"].items()
                }
                if self._valid_0d_purity_axes is not None:
                    bad_axes = set(purity_weights.keys()) - self._valid_0d_purity_axes
                    if bad_axes:
                        raise ValueError(f"Unknown 0D purity axes in {mode}: {sorted(bad_axes)}")

                gaits = {
                    gk: tuple(require_unit_interval(float(ph), gk) for ph in phases)
                    for gk, phases in k_raw["gait_phase_offsets"].items()
                }

                ep, warn = parse_emergent_params(raw_p.get("emergent_params"))
                if warn:
                    quarantine.append(f"mode:{mode}: {warn}")

                profiles[mode] = AnatomyBiasProfile(
                    mode=mode,
                    description=str(raw_p["description"]),
                    topological=TopologicalAttractors(
                        bilateral_symmetry_weight=require_unit_interval(
                            float(t_raw["bilateral_symmetry_weight"]), "bilateral_symmetry_weight"
                        ),
                        radial_symmetry_allowance=require_unit_interval(
                            float(t_raw["radial_symmetry_allowance"]), "radial_symmetry_allowance"
                        ),
                        asymmetry_allowance=require_unit_interval(
                            float(t_raw["asymmetry_allowance"]), "asymmetry_allowance"
                        ),
                        sensor_above_harvester_weight=require_unit_interval(
                            float(t_raw["sensor_above_harvester_weight"]),
                            "sensor_above_harvester_weight",
                        ),
                        min_limb_pairs=min_lp,
                        max_limb_pairs=max_lp,
                        preferred_limb_pairs=pref_lp,
                        shrinkwrap_hero_pull_weight=require_unit_interval(
                            float(t_raw["shrinkwrap_hero_pull_weight"]),
                            "shrinkwrap_hero_pull_weight",
                        ),
                        center_of_mass_stability_weight=require_unit_interval(
                            float(t_raw["center_of_mass_stability_weight"]),
                            "center_of_mass_stability_weight",
                        ),
                    ),
                    kinematic_grace=KinematicGraceAttractors(
                        gait_phase_offsets=MappingProxyType(gaits),
                        head_eye_stabilization_weight=require_unit_interval(
                            float(k_raw["head_eye_stabilization_weight"]),
                            "head_eye_stabilization_weight",
                        ),
                        spine_s_curve_anticipation_weight=require_unit_interval(
                            float(k_raw["spine_s_curve_anticipation_weight"]),
                            "spine_s_curve_anticipation_weight",
                        ),
                        breathing_motion_weight=require_unit_interval(
                            float(k_raw["breathing_motion_weight"]), "breathing_motion_weight"
                        ),
                        tail_counterbalance_weight=require_unit_interval(
                            float(k_raw["tail_counterbalance_weight"]), "tail_counterbalance_weight"
                        ),
                        purity_posture_weights=MappingProxyType(purity_weights),
                        beauty_critic_grace_floor=require_unit_interval(
                            float(k_raw["beauty_critic_grace_floor"]), "beauty_critic_grace_floor"
                        ),
                    ),
                    flora_defaults=FloraPerformanceDefaults(
                        matte_shading_enforced=bool(f_raw["matte_shading_enforced"]),
                        max_specular_cap=require_unit_interval(
                            float(f_raw["max_specular_cap"]), "max_specular_cap"
                        ),
                        max_fractal_depth=int(f_raw["max_fractal_depth"]),
                        branch_density_target=require_unit_interval(
                            float(f_raw["branch_density_target"]), "branch_density_target"
                        ),
                        lod_billboard_distance_m=require_positive(
                            float(f_raw["lod_billboard_distance_m"]), "lod_billboard_distance_m"
                        ),
                    ),
                    emergent_params=ep,
                )

            if set(profiles.keys()) != VALID_ANATOMY_BIAS_MODES:
                raise ValueError("anatomy_bias_db must define all 3 bias modes")
            if strict and quarantine:
                raise ValueError(f"Strict validation failed: {quarantine}")

            staged = RegistrySnapshot0E(
                schema_version=str(doc.get("schema_version", "0E.1.0")),
                universal_functional_nodes=nodes,
                hero_archetypes=MappingProxyType(heroes),
                human_host_archetype=human_host,
                bias_profiles=MappingProxyType(profiles),
                quarantine_reasons=tuple(quarantine),
                is_fallback=False,
            )
            with self._swap_lock:
                self._snapshot = staged
            return staged

        except Exception as exc:
            if strict:
                raise
            quarantine.append(f"load: {exc}")
            with self._swap_lock:
                if self._snapshot is None:
                    self._snapshot = build_fallback_snapshot_0e(tuple(quarantine))
                return self._snapshot
