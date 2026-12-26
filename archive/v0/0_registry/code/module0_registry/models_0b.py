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


@dataclass(frozen=True, slots=True)
class RegistrySnapshot0B:
    states: Mapping[str, StateOfMatterPrimitive]
    quarantine_reasons: tuple[str, ...] = ()
    is_fallback: bool = False
