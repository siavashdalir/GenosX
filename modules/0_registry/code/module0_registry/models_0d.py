"""Immutable frozen dataclasses for Module 0D (stat_taxonomy, ecology, capture minigames)."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping


@dataclass(frozen=True, slots=True)
class StatDefinition:
    id: str
    name: str
    min_tier: int
    parent_stat_ids: tuple[str, ...]
    base_scale: float
    max_soft_cap: float
    metabolic_cost_weight: float
    emergent_params: Mapping[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )


@dataclass(frozen=True, slots=True)
class MacroTraitRule:
    macro_trait_id: str
    required_stats: tuple[str, ...]
    min_organ_cluster_count: int
    min_normalized_threshold: float
    granted_bonus_tag: str
    emergent_params: Mapping[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )


@dataclass(frozen=True, slots=True)
class TierCompoundingConfig:
    perception_weight: float
    evasion_weight: float
    metabolic_surplus_weight: float
    brain_tax_coefficient: float
    brain_tax_exponent: float
    defense_cover_stats: tuple[str, ...]
    surplus_buffer_weight: float


@dataclass(frozen=True, slots=True)
class EcologicalInteractionRule:
    id: str
    description: str
    purity_axis: str
    base_logit_bias: float
    vulnerability_dot_weight: float
    purity_bonus_weight: float
    stat_weights: Mapping[str, float]
    fatigue_backlash_factor: float
    emergent_params: Mapping[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )


@dataclass(frozen=True, slots=True)
class CaptureMinigameTemplate:
    id: str
    governing_stat_id: str
    name: str
    mechanic_type: str
    base_window_ms: float
    stat_window_gain_ms_per_point: float
    base_clue_count: int
    stat_clue_threshold: float
    base_decoy_count: int
    difficulty_penalty_slope: float
    emergent_params: Mapping[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )


@dataclass(frozen=True, slots=True)
class CompoundingEvaluationResult:
    intelligence_pressure: float
    brain_metabolic_tax: float
    defense_cover: float
    extinction_risk: float
    activated_macro_traits: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class EcologicalOutcomeResult:
    interaction_id: str
    success_probability: float
    logit_score: float
    vulnerability_dot_product: float
    fatigue_cost: float


@dataclass(frozen=True, slots=True)
class ScaledMinigameParams:
    template_id: str
    governing_stat_id: str
    mechanic_type: str
    effective_window_ms: float
    clue_count: int
    decoy_count: int
    margin_multiplier: float


PASSIVE_TRIGGERS: tuple[str, ...] = (
    "temp_swing_K", "pressure_atm", "radiation_flux",
    "hazard_index", "solvent_volatility", "realm_bleed",
)
PASSIVE_DOMAIN_IDS: frozenset[str] = frozenset(
    {
        "THERMOREGULATION", "OSMOREGULATION_FILTRATION", "BAROMETRIC_BUFFERING",
        "RADIATION_UV_ATTENUATION", "CHEMICAL_SENSORY_TRACKING", "KINETIC_SHOCK_ABSORPTION",
        "COLONIAL_SYNCHRONIZATION", "REALM_RESONANCE_DAMPENING", "METABOLIC_ENERGY_EFFICIENCY",
        "TISSUE_MATRIX_REGENERATION", "BUOYANCY_TRIM_CONTROL", "EM_MAGNETIC_ORIENTATION",
        "TOXIN_DETOXIFICATION", "HYPOXIC_ANAEROBIC_RESERVE", "ACOUSTIC_ECHOLOCATION_PASSIVE",
        "THERMAL_REFUGIA_DORMANCY",
    }
)
FLORA_STRATA_IDS: frozenset[str] = frozenset(
    {
        "MICROBIAL_MAT_BIOFILM", "SAPROTROPHIC_MYCELIAL_LITHIC", "STRUCTURAL_CANOPY_THALLUS",
        "ACTIVE_DEFENSE_CARNIVOROUS", "SYMBIOTIC_NURSE_FLORA", "REALM_REACTIVE_FLORA",
    }
)


@dataclass(frozen=True, slots=True)
class PassiveSurvivalDomain:
    id: str
    physical_trigger_weights: Mapping[str, float]
    stat_weights: Mapping[str, float]
    supported_mediums: frozenset[str]
    polymer_modifiers: Mapping[str, float]
    name: str = ""
    description: str = ""
    emergent_params: Mapping[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )


@dataclass(frozen=True, slots=True)
class PassiveDomainScore:
    domain_id: str
    score: float
    trigger_drive: float
    stat_fit: float
    polymer_modifier: float
    supported: bool


@dataclass(frozen=True, slots=True)
class AbilityLayerSpec:
    layer: int
    id: str
    min_abilities: int
    max_abilities: int
    open_ended: bool
    scales_with_biome_stress: bool = False
    description: str = ""


@dataclass(frozen=True, slots=True)
class OrganMultiplexingRule:
    max_consolidated_organs: int
    slot_capacity: Mapping[str, int]
    primitives_per_organ: int
    mechanism_category_slots: Mapping[str, str]
    exotic_slot: str
    role_to_organ_slot: Mapping[str, str] = field(
        default_factory=lambda: MappingProxyType({})
    )

    @property
    def primitive_role_mapping(self) -> Mapping[str, str]:
        return self.role_to_organ_slot or self.mechanism_category_slots


@dataclass(frozen=True, slots=True)
class CompanionLevel:
    level: int
    unlocked_layers: tuple[int, ...]
    required_bond_fraction: float
    stat_expression_scale: float
    xp_threshold: int = 0
    unlocked_ability_layer: int = 1
    stat_multiplier: float = 1.0
    organ_slot_bonus: int = 0
    unlock_descriptor: str = ""


@dataclass(frozen=True, slots=True)
class NeuralProfileRules:
    reference_stats: Mapping[str, float]
    iq_stat_weights: Mapping[str, float]
    eq_stat_weights: Mapping[str, float]
    reference_nerve_velocity_m_s: float
    velocity_exponent: float
    reference_metabolic_drag: float
    drag_sensitivity: float
    compensation_strengths: Mapping[str, float]
    min_iq_equivalent: float
    min_coordination_norm: float
    min_tech_potential_norm: float


@dataclass(frozen=True, slots=True)
class FloraStratumSpec:
    id: str
    max_organs: int
    min_layer1_abilities: int
    min_layer1_defense_abilities: int
    max_fractal_depth: int
    max_specular_cap: float
    max_triangles_lod0: int
    lod_billboard_distance_m: float
    name: str = ""
    primary_functional_nodes: tuple[str, ...] = ()
    emergent_params: Mapping[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )


@dataclass(frozen=True, slots=True)
class EvolutionaryProgressionRules:
    ability_layers: tuple[AbilityLayerSpec, ...]
    scaling_weights: Mapping[str, float]
    organ_multiplexing: OrganMultiplexingRule
    companion_levels: Mapping[str, CompanionLevel]
    neural_profile: NeuralProfileRules
    flora_strata: Mapping[str, FloraStratumSpec]
    iq_eq_calibration: Mapping[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )

    @property
    def max_consolidated_organs(self) -> int:
        return self.organ_multiplexing.max_consolidated_organs

    @property
    def consolidated_organ_slots(self) -> tuple[str, ...]:
        return tuple(self.organ_multiplexing.slot_capacity)

    @property
    def companion_progression_tree(self) -> Mapping[str, CompanionLevel]:
        return self.companion_levels

    @property
    def primitive_role_mapping(self) -> Mapping[str, str]:
        return self.organ_multiplexing.primitive_role_mapping


@dataclass(frozen=True, slots=True)
class LayerBudget:
    layer: int
    layer_id: str
    ability_count: int


@dataclass(frozen=True, slots=True)
class OrganConsolidation:
    organs_by_slot: Mapping[str, int]
    primitives_by_slot: Mapping[str, tuple[str, ...]]
    total_organs: int


@dataclass(frozen=True, slots=True)
class IQEQProfile:
    iq_equivalent: float
    eq_score: float
    tech_capable_flag: bool
    cognitive_index: float
    raw_neural_efficiency: float
    compensation_recovery: float
    effective_neural_efficiency: float
    polymer_id: str = "EXPLICIT_METRICS"
    nerve_signal_velocity_m_s: float = 0.0
    metabolic_drag_coefficient: float = 0.0

    @property
    def metabolic_drag_penalty(self) -> float:
        return max(0.0, 1.0 - self.raw_neural_efficiency)

    @property
    def compensation_bonus(self) -> float:
        return self.compensation_recovery

    @property
    def neural_capacity_factor(self) -> float:
        return self.effective_neural_efficiency


@dataclass(frozen=True, slots=True)
class RegistrySnapshot0D:
    schema_version: str
    stats: Mapping[str, StatDefinition]
    topological_order: tuple[str, ...]
    tier_compounding: TierCompoundingConfig
    macro_traits: tuple[MacroTraitRule, ...]
    vulnerability_axes: tuple[str, ...]
    purity_axes: tuple[str, ...]
    ecological_rules: Mapping[str, EcologicalInteractionRule]
    minigame_templates: Mapping[str, CaptureMinigameTemplate]
    quarantine_reasons: tuple[str, ...] = ()
    is_fallback: bool = False
    passive_domains: Mapping[str, PassiveSurvivalDomain] = field(
        default_factory=lambda: MappingProxyType({})
    )
    trigger_full_scale: Mapping[str, float] = field(
        default_factory=lambda: MappingProxyType({})
    )
    progression: EvolutionaryProgressionRules | None = None

    @property
    def evolutionary_rules(self) -> EvolutionaryProgressionRules | None:
        """Compatibility alias used by the other v3.0 output."""
        return self.progression


# Compatibility aliases for early v3.0 callers.
AbilityLayerRule = AbilityLayerSpec
FloraStratum = FloraStratumSpec
PassiveSurvivalScore = PassiveDomainScore
