"""Immutable frozen dataclasses for Module 0C (physical_primitives & exotic_primitives_matrix)."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping

VALID_INFO_PRECONDITIONS: frozenset[str] = frozenset(
    {"NONE", "LINE_OF_SIGHT", "MAPPED_MEMORY", "CONTACT_SCAN"}
)
VALID_BACKLASH_TYPES: frozenset[str] = frozenset(
    {"THERMAL_SPIKE", "STAMINA_DRAIN", "SENSORY_SCRAMBLE", "ARRIVAL_SHOCKWAVE"}
)


@dataclass(frozen=True, slots=True)
class PhysicalPrimitive:
    id: str
    name: str
    mechanism_category: str
    valid_realm_levels: frozenset[str]
    target_state_ids: tuple[str, ...]
    scaling_stat_id: str
    base_energy_cost: float
    base_cooldown_s: float
    mass_scaling_exponent: float
    emergent_params: Mapping[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )


@dataclass(frozen=True, slots=True)
class RealmMutationRule:
    realm_level: str
    mutation_mode: str
    range_multiplier: float
    energy_multiplier: float
    mechanical_effect: str


@dataclass(frozen=True, slots=True)
class PurityCooldownCurve:
    base_cooldown_s: float
    min_cooldown_s: float
    purity_decay_rate: float


@dataclass(frozen=True, slots=True)
class BiologicalBacklash:
    backlash_type: str
    severity_base: float
    overload_penalty_slope: float


@dataclass(frozen=True, slots=True)
class ExoticPrimitive:
    id: str
    name: str
    valid_realm_levels: tuple[str, ...]
    realm_state_mutations: Mapping[str, RealmMutationRule]
    energy_floor: float
    entropy_tax: float
    mass_to_range_exponent: float
    base_range_m: float
    purity_cooldown_curve: PurityCooldownCurve
    information_precondition: str
    biological_backlash: BiologicalBacklash
    emergent_params: Mapping[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )


@dataclass(frozen=True, slots=True)
class PhysicalActivationResult:
    primitive_id: str
    allowed: bool
    reason: str
    effective_energy_cost: float
    effective_cooldown_s: float
    potency_multiplier: float


@dataclass(frozen=True, slots=True)
class ExoticActivationResult:
    exotic_id: str
    allowed: bool
    denial_reason: str
    mutation_mode: str
    mechanical_effect: str
    total_energy_cost: float
    effective_range_m: float
    effective_cooldown_s: float
    backlash_type: str
    backlash_severity: float


@dataclass(frozen=True, slots=True)
class RegistrySnapshot0C:
    schema_version: str
    mass_reference_kg: float
    physical_primitives: Mapping[str, PhysicalPrimitive]
    exotic_primitives: Mapping[str, ExoticPrimitive]
    quarantine_reasons: tuple[str, ...] = ()
    is_fallback: bool = False
