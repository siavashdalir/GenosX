"""Immutable frozen dataclasses for Module 0F (tailoring_material_catalog)."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping

VALID_FUR_GROOMING_STATES: frozenset[str] = frozenset({"PUFFED", "OILED_SLICK"})


@dataclass(frozen=True, slots=True)
class TailoringMaterial:
    id: str
    name: str
    material_class: str
    source_polymer_id: str
    armor_rating: float
    flexibility_retention: float
    thermal_insulation: float
    mass_density_kg_m2: float
    shader_roughness: float
    shader_metallic: float
    emergent_params: Mapping[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )


@dataclass(frozen=True, slots=True)
class TailoringComponent:
    id: str
    component_category: str
    name: str
    compatible_hero_archetypes: tuple[str, ...]
    cutout_priority: int
    coverage_fraction: float
    emergent_params: Mapping[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )


@dataclass(frozen=True, slots=True)
class FurGroomingProfile:
    state: str
    description: str
    fur_volume_scale: float
    armor_compression_factor: float
    specular_multiplier: float
    insulation_multiplier: float
    hydrodynamic_drag_multiplier: float
    emergent_params: Mapping[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )


@dataclass(frozen=True, slots=True)
class GarmentLoadoutMetrics:
    material_id: str
    grooming_state: str
    total_coverage: float
    effective_armor: float
    effective_flexibility: float
    effective_fur_volume_scale: float
    effective_insulation: float


@dataclass(frozen=True, slots=True)
class RegistrySnapshot0F:
    schema_version: str
    materials: Mapping[str, TailoringMaterial]
    components: Mapping[str, TailoringComponent]
    fur_grooming_profiles: Mapping[str, FurGroomingProfile]
    quarantine_reasons: tuple[str, ...] = ()
    is_fallback: bool = False
