"""Immutable frozen dataclasses for Module 0A (elements_db & polymer_chains)."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping

VALID_ROLE_FLAGS: frozenset[str] = frozenset(
    {
        "CHAIN_CANDIDATE",
        "SOLVENT_CANDIDATE",
        "CATALYST",
        "STRUCTURAL_MINERAL",
        "EXOTIC_CARRIER",
    }
)


@dataclass(frozen=True, slots=True)
class ElementPrimitive:
    id: str
    symbol_or_formula: str
    name: str
    chemical_class: str
    role_flags: frozenset[str]
    atomic_mass_u: float
    valence_capacity: int
    self_bond_energy: float
    bond_flexibility: float
    melt_temp_K: float
    boil_temp_K: float
    pressure_boil_slope: float
    dielectric_constant: float
    viscosity_base: float
    density_g_cm3: float
    conductivity: float
    magnetic_susceptibility: float
    cosmic_abundance: float
    electronegativity: float
    emergent_params: Mapping[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )


@dataclass(frozen=True, slots=True)
class PolymerChain:
    id: str
    name: str
    family_id: str
    functional_class: str
    backbone_element_ids: tuple[str, ...]
    compatible_solvent_ids: tuple[str, ...]
    catalyst_element_ids: tuple[str, ...]
    thermal_stability_min_K: float
    thermal_stability_max_K: float
    chain_bond_energy: float
    chain_flexibility: float
    polymer_conductivity: float
    polymer_magnetic_susceptibility: float
    polymer_density_g_cm3: float
    signal_coupling_factor: float
    crosslink_affinity: float
    emergent_params: Mapping[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )
    affinity_vector: tuple[float, ...] = ()
    stat_scaling_weights: Mapping[str, float] = field(
        default_factory=lambda: MappingProxyType({})
    )
    survival_domain_role: str = ""

    @property
    def environmental_affinity(self) -> tuple[float, ...]:
        """Alias used by the parallel v3.0 candidate implementation."""
        return self.affinity_vector


@dataclass(frozen=True, slots=True)
class BiomechanicalFormulaConstants:
    nerve_velocity_base_m_s: float = 140.0
    density_shield_scale_g_cm3: float = 4.0
    reference_temp_K: float = 293.15
    drag_viscosity_floor_density: float = 0.25
    rigidity_valence_norm: float = 4.0


@dataclass(frozen=True, slots=True)
class BiomechanicsMetrics:
    polymer_id: str
    solvent_id: str
    temperature_K: float
    nerve_signal_velocity_m_s: float
    em_shielding_index: float
    em_sensing_index: float
    metabolic_drag_coefficient: float
    joint_rigidity_index: float


@dataclass(frozen=True, slots=True)
class ChemicalViabilityResult:
    polymer_id: str
    solvent_id: str
    backbone_element_ids: tuple[str, ...]
    solvent_phase: str
    effective_melt_K: float
    effective_boil_K: float
    viability_score: float
    biomechanics: BiomechanicsMetrics


@dataclass(frozen=True, slots=True)
class QuarantineEntry:
    source: str
    record_id: str
    reason: str


@dataclass(frozen=True, slots=True)
class RegistrySnapshot0A:
    schema_version: str
    elements: Mapping[str, ElementPrimitive]
    polymers: Mapping[str, PolymerChain]
    formula_constants: BiomechanicalFormulaConstants
    quarantine_log: tuple[QuarantineEntry, ...] = ()
    is_fallback: bool = False
