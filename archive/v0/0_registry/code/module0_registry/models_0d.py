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
