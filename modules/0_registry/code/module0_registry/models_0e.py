"""Immutable frozen dataclasses for Module 0E (anatomy_bias_db)."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping

VALID_ANATOMY_BIAS_MODES: frozenset[str] = frozenset(
    {"EARTH_STRICT", "RELATABLE_ALIEN", "UNBIASED_ALIEN"}
)
AUTHORITATIVE_GRACE_FLOORS: Mapping[str, float] = MappingProxyType(
    {"EARTH_STRICT": 0.72, "RELATABLE_ALIEN": 0.60, "UNBIASED_ALIEN": 0.48}
)


@dataclass(frozen=True, slots=True)
class HeroArchetypeSpec:
    id: str
    symmetry_mode: str
    preferred_limb_pairs: int
    upright_spine_bias: float
    cranial_elevation_ratio: float
    default_gait_key: str
    emergent_params: Mapping[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )


@dataclass(frozen=True, slots=True)
class HumanHostArchetype:
    hero_archetype_id: str
    predator_seed_enabled: bool
    co_evolution_seed_role: str
    baseline_stats: Mapping[str, float]
    emergent_params: Mapping[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )


@dataclass(frozen=True, slots=True)
class TopologicalAttractors:
    bilateral_symmetry_weight: float
    radial_symmetry_allowance: float
    asymmetry_allowance: float
    sensor_above_harvester_weight: float
    min_limb_pairs: int
    max_limb_pairs: int
    preferred_limb_pairs: int
    shrinkwrap_hero_pull_weight: float
    center_of_mass_stability_weight: float


@dataclass(frozen=True, slots=True)
class KinematicGraceAttractors:
    gait_phase_offsets: Mapping[str, tuple[float, ...]]
    head_eye_stabilization_weight: float
    spine_s_curve_anticipation_weight: float
    breathing_motion_weight: float
    tail_counterbalance_weight: float
    purity_posture_weights: Mapping[str, float]
    beauty_critic_grace_floor: float


@dataclass(frozen=True, slots=True)
class FloraPerformanceDefaults:
    matte_shading_enforced: bool
    max_specular_cap: float
    max_fractal_depth: int
    branch_density_target: float
    lod_billboard_distance_m: float


@dataclass(frozen=True, slots=True)
class AnatomyBiasProfile:
    mode: str
    description: str
    topological: TopologicalAttractors
    kinematic_grace: KinematicGraceAttractors
    flora_defaults: FloraPerformanceDefaults
    emergent_params: Mapping[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )


@dataclass(frozen=True, slots=True)
class MorphologyAttractionResult:
    bias_mode: str
    hero_archetype_id: str
    grace_posture_score: float
    meets_beauty_floor: bool
    recommended_gait_phases: tuple[float, ...]
    effective_shrinkwrap_pull: float
    beauty_critic_grace_floor: float


@dataclass(frozen=True, slots=True)
class RegistrySnapshot0E:
    schema_version: str
    universal_functional_nodes: tuple[str, ...]
    hero_archetypes: Mapping[str, HeroArchetypeSpec]
    human_host_archetype: HumanHostArchetype
    bias_profiles: Mapping[str, AnatomyBiasProfile]
    quarantine_reasons: tuple[str, ...] = ()
    is_fallback: bool = False
    default_hero_archetype_id: str = ""
