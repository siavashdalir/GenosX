"""Immutable frozen dataclasses for Module 0B (state_of_matter_primitives)."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping

VALID_STATE_CATEGORIES: frozenset[str] = frozenset({"BASE", "COMPOUND"})
VALID_REALM_LEVELS: frozenset[str] = frozenset(
    {"SOLID", "LIQUID", "AIR", "PLASMA", "SUPERCRITICAL", "COMPOUND"}
)
VALID_POOL_ARCHETYPES: frozenset[str] = frozenset(
    {"OCEAN_BASIN", "VISCOUS_POOL", "CLOUD_VAPOR", "VORTEX_PLASMA", "CRYSTAL_BED"}
)


@dataclass(frozen=True, slots=True)
class StateOfMatterPrimitive:
    id: str
    name: str
    state_category: str
    realm_level: str
    constituent_base_states: tuple[str, ...]
    mobility_drag_coeff: float
    buoyancy_support_factor: float
    pressure_sensitivity: float
    thermal_sensitivity: float
    em_field_coupling: float
    pool_archetype: str
    shader_refraction_index: float
    shader_specular_base: float
    shader_turbulence_rate: float
    emergent_params: Mapping[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )


@dataclass(frozen=True, slots=True)
class PoolVisualBaseline:
    state_id: str
    pool_archetype: str
    refraction_index: float
    specular_base: float
    turbulence_rate: float
    em_field_coupling: float


@dataclass(frozen=True, slots=True)
class MobilityBuoyancyResult:
    state_id: str
    effective_drag: float
    effective_buoyancy: float
    net_locomotion_efficiency: float


PERTURBATION_IDS: frozenset[str] = frozenset(
    {
        "THERMAL_SHIFT", "PRESSURE_PULSE", "TIDAL_DISRUPTION", "SOLVENT_VOLATILITY",
        "RADIATION_SPIKE", "REALM_FLUX_SURGE", "TECTONIC_UPLIFT_OR_RIFT", "IMPACT_BOTTLENECK",
    }
)


@dataclass(frozen=True, slots=True)
class EonSlot:
    id: str
    required: bool
    era_bearing: bool
    biotic_allowed: bool
    duration_myr_range: tuple[float, float]
    redox_marker: str
    catalytic_marker: str
    biotic_gate_requirements: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CanonicalEonArchetype:
    id: str
    name: str
    order_index: int
    duration_myr_range: tuple[float, float]
    eras_per_eon: tuple[int, int]
    periods_per_era: tuple[int, int]
    abiotic_to_biotic_gate: bool
    redox_transition_marker: str
    catalytic_transition_marker: str
    bottleneck_severity_threshold: float
    emergent_params: Mapping[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )


@dataclass(frozen=True, slots=True)
class GeologicTimescale:
    eon_count_range: tuple[int, int]
    eras_per_era_bearing_eon_range: tuple[int, int]
    periods_per_era_range: tuple[int, int]
    era_duration_myr_range: tuple[float, float]
    period_duration_myr_range: tuple[float, float]
    boundary_severity_thresholds: Mapping[str, float]
    eon_slots: tuple[EonSlot, ...]
    abiotic_to_biotic_gate: Mapping[str, Any]
    transition_markers: Mapping[str, Any]
    bottleneck_severity_thresholds: Mapping[str, float]
    canonical_eon_archetypes: tuple[CanonicalEonArchetype, ...] = ()


@dataclass(frozen=True, slots=True)
class PerturbationDescriptor:
    id: str
    severity_range: tuple[float, float]
    duration_myr_range: tuple[float, float]
    affected_biome_strata: tuple[str, ...]
    refugia_survival_bias: Mapping[str, float]
    depth_attenuation: float
    biome_connectivity_mode: str
    biome_connectivity_magnitude: float
    realm_bleed_multiplier: float
    name: str = ""
    source_affected_biome_strata: tuple[str, ...] = ()
    source_severity_range: tuple[float, float] | None = None
    source_duration_myr_range: tuple[float, float] | None = None
    source_refugia_survival_bias: float | None = None
    source_biome_connectivity_modifier: float | None = None
    emergent_params: Mapping[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )

    @property
    def biome_connectivity_modifier(self) -> float:
        """Signed corridor effect: positive opens, negative closes."""
        if self.biome_connectivity_mode == "OPEN":
            return self.biome_connectivity_magnitude
        if self.biome_connectivity_mode == "CLOSE":
            return -self.biome_connectivity_magnitude
        return 0.0


@dataclass(frozen=True, slots=True)
class PerturbationStressResult:
    perturbation_id: str
    severity: float
    biome_depth_or_exposure: float
    has_refugia: bool
    effective_stress: float
    survival_fraction: float
    connectivity_delta: float
    connectivity_effect: str
    realm_bleed_multiplier: float
    boundary_class: str
    duration_myr_range: tuple[float, float]
    affected_biome_strata: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RegistrySnapshot0B:
    states: Mapping[str, StateOfMatterPrimitive]
    quarantine_reasons: tuple[str, ...] = ()
    is_fallback: bool = False
    timescale: GeologicTimescale | None = None
    perturbations: Mapping[str, PerturbationDescriptor] = field(
        default_factory=lambda: MappingProxyType({})
    )
    planetary_priors: Mapping[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )
    schema_version: str = "0B.3.0"

    @property
    def geologic_timescale(self) -> GeologicTimescale | None:
        """Compatibility alias used by the alternative v3.0 output contract."""
        return self.timescale


# Compatibility alias retained for consumers that used the earlier type spelling.
GeologicTimeScale = GeologicTimescale
