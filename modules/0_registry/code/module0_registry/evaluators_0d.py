"""Deterministic DAG cycle breaker, tier-compounding, dot-product ecology, and minigame evaluators."""

from __future__ import annotations

import math
from collections import deque
from types import MappingProxyType
from typing import Mapping, Sequence

from .models_0d import (
    CaptureMinigameTemplate,
    CompoundingEvaluationResult,
    EcologicalInteractionRule,
    EcologicalOutcomeResult,
    CompanionLevel,
    IQEQProfile,
    LayerBudget,
    OrganConsolidation,
    PASSIVE_TRIGGERS,
    PassiveDomainScore,
    RegistrySnapshot0D,
    ScaledMinigameParams,
    StatDefinition,
)
from .validators import require_finite, require_positive, require_unit_interval


class CircularStatDependencyError(ValueError):
    """Raised when stat_taxonomy contains a cyclic parent_stat_id dependency."""


def validate_stat_dag_topological(
    stats: Mapping[str, StatDefinition],
) -> tuple[str, ...]:
    """
    Kahn topological sort across stat_taxonomy parent_stat_ids.
    Raises CircularStatDependencyError if a cycle exists.
    """
    in_degree: dict[str, int] = {sid: 0 for sid in stats}
    children: dict[str, list[str]] = {sid: [] for sid in stats}

    for sid, st in stats.items():
        for pid in st.parent_stat_ids:
            if pid not in stats:
                raise ValueError(f"Stat {sid} references unknown parent_stat_id {pid}")
            children[pid].append(sid)
            in_degree[sid] += 1

    queue = deque(sorted(sid for sid, deg in in_degree.items() if deg == 0))
    order: list[str] = []

    while queue:
        curr = queue.popleft()
        order.append(curr)
        for ch in sorted(children[curr]):
            in_degree[ch] -= 1
            if in_degree[ch] == 0:
                queue.append(ch)

    if len(order) != len(stats):
        cyclic = sorted(sid for sid, deg in in_degree.items() if deg > 0)
        raise CircularStatDependencyError(
            f"Circular stat dependency detected involving: {cyclic}"
        )
    return tuple(order)


def evaluate_tier_compounding(
    snapshot: RegistrySnapshot0D,
    stat_values: Mapping[str, float],
    metabolic_surplus: float,
    organ_cluster_counts: Mapping[str, int] | None = None,
) -> CompoundingEvaluationResult:
    """
    Evaluate Tier-compounding intelligence pressure, high-intelligence extinction risk
    when defense/evasion/deception lag behind, and Macro_Trait_Threshold consolidation.
    """
    surplus = require_finite(metabolic_surplus, "metabolic_surplus")
    cfg = snapshot.tier_compounding

    def norm(stat_id: str) -> float:
        st = snapshot.stats.get(stat_id)
        if st is None:
            return 0.0
        val = max(0.0, float(stat_values.get(stat_id, 0.0)))
        return min(1.0, val / max(1.0, st.max_soft_cap))

    p_norm = norm("perception")
    e_norm = norm("evasion")
    i_norm = norm("intelligence")
    surplus_pos = max(0.0, min(1.0, surplus))

    intelligence_pressure = (
        cfg.perception_weight * p_norm
        + cfg.evasion_weight * e_norm
        + cfg.metabolic_surplus_weight * surplus_pos
    )

    brain_tax = cfg.brain_tax_coefficient * (i_norm ** cfg.brain_tax_exponent)
    defense_cover = max((norm(s) for s in cfg.defense_cover_stats), default=0.0)
    deficit = max(0.0, brain_tax - (defense_cover + cfg.surplus_buffer_weight * surplus_pos))
    extinction_risk = min(1.0, deficit / max(0.1, cfg.brain_tax_coefficient))

    activated_macros: list[str] = []
    clusters = organ_cluster_counts or {}
    for rule in snapshot.macro_traits:
        avg_norm = sum(norm(s) for s in rule.required_stats) / max(
            1, len(rule.required_stats)
        )
        cluster_count = clusters.get(rule.macro_trait_id, len(rule.required_stats))
        if (
            avg_norm >= rule.min_normalized_threshold
            and cluster_count >= rule.min_organ_cluster_count
        ):
            activated_macros.append(rule.macro_trait_id)

    return CompoundingEvaluationResult(
        intelligence_pressure=round(intelligence_pressure, 4),
        brain_metabolic_tax=round(brain_tax, 4),
        defense_cover=round(defense_cover, 4),
        extinction_risk=round(extinction_risk, 4),
        activated_macro_traits=tuple(activated_macros),
    )


def evaluate_ecological_interaction(
    snapshot: RegistrySnapshot0D,
    rule: EcologicalInteractionRule,
    initiator_stats: Mapping[str, float],
    target_stats: Mapping[str, float],
    attack_vector: Mapping[str, float],
    target_vulnerability: Mapping[str, float],
    initiator_purity: Mapping[str, float],
) -> EcologicalOutcomeResult:
    """Generalized multi-stat dot-product + vulnerability vector capture/symbiosis math."""
    stat_delta_dot = 0.0
    for stat_id, weight in rule.stat_weights.items():
        st = snapshot.stats.get(stat_id)
        cap = st.max_soft_cap if st else 100.0
        init_n = max(0.0, float(initiator_stats.get(stat_id, 0.0))) / cap
        targ_n = max(0.0, float(target_stats.get(stat_id, 0.0))) / cap
        stat_delta_dot += weight * (init_n - targ_n)

    vuln_dot = sum(
        float(attack_vector.get(ax, 0.0)) * float(target_vulnerability.get(ax, 0.0))
        for ax in snapshot.vulnerability_axes
    )
    purity_val = require_unit_interval(
        float(initiator_purity.get(rule.purity_axis, 0.0)), f"purity[{rule.purity_axis}]"
    )

    logit = (
        rule.base_logit_bias
        + stat_delta_dot
        + rule.vulnerability_dot_weight * vuln_dot
        + rule.purity_bonus_weight * purity_val
    )
    prob = 1.0 / (1.0 + math.exp(-max(-15.0, min(15.0, logit))))
    fatigue_cost = rule.fatigue_backlash_factor * (1.0 - 0.35 * purity_val)

    return EcologicalOutcomeResult(
        interaction_id=rule.id,
        success_probability=round(prob, 4),
        logit_score=round(logit, 4),
        vulnerability_dot_product=round(vuln_dot, 4),
        fatigue_cost=round(fatigue_cost, 4),
    )


def generate_capture_minigame_params(
    template: CaptureMinigameTemplate,
    player_stat_value: float,
    target_difficulty: float = 0.5,
) -> ScaledMinigameParams:
    """Zero-AI deterministic minigame scaling from player stat and target difficulty [0, 1]."""
    stat_val = max(0.0, require_finite(player_stat_value, "player_stat_value"))
    diff = require_unit_interval(target_difficulty, "target_difficulty")

    diff_factor = max(0.35, 1.0 - template.difficulty_penalty_slope * diff)
    eff_window = max(
        80.0,
        (template.base_window_ms + template.stat_window_gain_ms_per_point * stat_val)
        * diff_factor,
    )
    clue_bonus = int(stat_val // max(1.0, template.stat_clue_threshold))
    clues = template.base_clue_count + clue_bonus
    decoys = max(0, template.base_decoy_count + round(2.0 * diff) - (clue_bonus // 2))
    margin_mult = round(eff_window / template.base_window_ms, 4)

    return ScaledMinigameParams(
        template_id=template.id,
        governing_stat_id=template.governing_stat_id,
        mechanic_type=template.mechanic_type,
        effective_window_ms=round(eff_window, 2),
        clue_count=clues,
        decoy_count=decoys,
        margin_multiplier=margin_mult,
    )


def _non_negative(value: float, label: str) -> float:
    number = require_finite(value, label)
    if number < 0.0:
        raise ValueError(f"{label} must be >= 0")
    return number


def _normalised_stats(snapshot, stat_vector: Mapping[str, float], needed) -> dict[str, float]:
    """Validate and normalize every stat required by the selected evaluator.

    Missing required stats are rejected rather than silently interpreted as zero.
    This catches incomplete Module 3A contracts early while still allowing callers
    to pass a focused vector containing exactly the stats an evaluator consumes.
    """
    if not isinstance(stat_vector, Mapping):
        raise ValueError("stat_vector must be a mapping")
    unknown = set(stat_vector) - set(snapshot.stats)
    if unknown:
        raise ValueError(f"Unknown stats: {sorted(unknown)}")
    required = set(needed)
    missing = required - set(stat_vector)
    if missing:
        raise ValueError(f"stat_vector is missing required stats: {sorted(missing)}")
    return {
        s: min(1.0, _non_negative(stat_vector[s], s) / snapshot.stats[s].max_soft_cap)
        for s in required
    }


def score_passive_survival_domains(
    snapshot,
    env_profile: Mapping[str, object],
    stat_vector: Mapping[str, float],
    polymer_id: str,
    top_k: int | None = None,
) -> list[PassiveDomainScore]:
    """
    env_profile needs every PASSIVE_TRIGGERS key plus 'medium_state'. radiation_flux,
    hazard_index, solvent_volatility and realm_bleed are in [0, 1].

    Returns all 16 domains, best first; unsupported media score 0 with supported=False.
    With top_k set, only supported domains are returned.
    """
    s0d = getattr(snapshot, "s0d", snapshot)
    missing = [key for key in (*PASSIVE_TRIGGERS, "medium_state") if key not in env_profile]
    if missing:
        raise ValueError(f"env_profile is missing: {missing}")
    medium = env_profile["medium_state"]
    if medium not in {m for d in s0d.passive_domains.values() for m in d.supported_mediums}:
        raise ValueError(f"Unknown medium_state: {medium!r}")
    if top_k is not None and top_k < 1:
        raise ValueError("top_k must be >= 1")

    swing = _non_negative(env_profile["temp_swing_K"], "temp_swing_K")
    pressure = require_positive(env_profile["pressure_atm"], "pressure_atm")
    drive = {
        "temp_swing_K": min(1.0, swing / s0d.trigger_full_scale["temp_swing_K"]),
        "pressure_atm": min(
            1.0, abs(math.log10(pressure)) / s0d.trigger_full_scale["pressure_log10_atm"]
        ),
    }
    for key in PASSIVE_TRIGGERS[2:]:
        drive[key] = require_unit_interval(env_profile[key], key)

    needed = {s for d in s0d.passive_domains.values() for s in d.stat_weights}
    norms = _normalised_stats(s0d, stat_vector, needed)

    results = []
    for did, domain in s0d.passive_domains.items():
        if polymer_id not in domain.polymer_modifiers:
            raise ValueError(f"Unknown polymer_id: {polymer_id}")
        weights = domain.physical_trigger_weights
        trigger = sum(w * drive[t] for t, w in weights.items()) / sum(weights.values())
        fit = sum(w * norms[s] for s, w in domain.stat_weights.items())
        modifier = domain.polymer_modifiers[polymer_id]
        supported = medium in domain.supported_mediums
        score = trigger * (0.5 + 0.5 * fit) * modifier if supported else 0.0
        results.append(
            PassiveDomainScore(
                domain_id=did,
                score=round(score, 6),
                trigger_drive=round(trigger, 6),
                stat_fit=round(fit, 6),
                polymer_modifier=modifier,
                supported=supported,
            )
        )
    results.sort(key=lambda r: (not r.supported, -r.score, r.domain_id))
    if top_k is None:
        return results
    return [r for r in results if r.supported][:top_k]


def compute_iq_and_eq_profile(
    snapshot,
    stat_vector: Mapping[str, float],
    polymer_id: str | float,
    neural_compensation_factors: Mapping[str, float] | float | None = None,
    solvent_id: str | float | None = None,
    *legacy_compensation_factors: float,
    temp_K: float = 293.15,
    ganglia_clustering: float | None = None,
    em_ionic_relay: float | None = None,
    endosymbiotic_neural_hub: float | None = None,
) -> IQEQProfile:
    """Compute a normalized IQ/EQ profile using real polymer/solvent biomechanics.

    Preferred form::

        compute_iq_and_eq_profile(snapshot, stats, "POLYPEPTIDE",
            {"ganglia_clustering": 0.2}, solvent_id="H2O")

    For compatibility with the parallel v3.0 evaluator draft, the function also
    accepts explicit ``(nerve_velocity, metabolic_drag, ganglia, relay, hub)``
    numeric arguments. The preferred string form derives nerve velocity and drag
    from 0A rather than asking downstream callers to duplicate those calculations.
    """
    from .evaluators_0a import evaluate_polymer_biomechanics

    s0d = getattr(snapshot, "s0d", snapshot)
    rules = s0d.progression.neural_profile

    if isinstance(polymer_id, str):
        if not isinstance(solvent_id, str) or not solvent_id:
            raise ValueError("solvent_id is required when polymer_id is supplied")
        s0a = getattr(snapshot, "s0a", None)
        if s0a is None:
            raise ValueError("A full Module0Snapshot with s0a is required for polymer-based IQ/EQ")
        if polymer_id not in s0a.polymers:
            raise ValueError(f"Unknown polymer_id: {polymer_id}")
        polymer = s0a.polymers[polymer_id]
        if solvent_id not in s0a.elements:
            raise ValueError(f"Unknown solvent_id: {solvent_id}")
        if solvent_id not in polymer.compatible_solvent_ids:
            raise ValueError(f"Solvent {solvent_id} is not compatible with polymer {polymer_id}")
        solvent = s0a.elements[solvent_id]
        backbone = tuple(s0a.elements[element_id] for element_id in polymer.backbone_element_ids)
        biomechanics = evaluate_polymer_biomechanics(
            polymer, solvent, backbone, require_positive(temp_K, "temp_K"), s0a.formula_constants
        )
        nerve_velocity = biomechanics.nerve_signal_velocity_m_s
        metabolic_drag = biomechanics.metabolic_drag_coefficient
        if neural_compensation_factors is None:
            compensation = {}
        elif isinstance(neural_compensation_factors, Mapping):
            compensation = dict(neural_compensation_factors)
        else:
            raise ValueError("neural_compensation_factors must be a mapping for polymer-based evaluation")
        resolved_polymer_id = polymer_id
    else:
        # Compatibility path for the earlier explicit-metrics signature.
        nerve_velocity = require_positive(float(polymer_id), "nerve_signal_velocity_m_s")
        if not isinstance(neural_compensation_factors, (int, float)):
            raise ValueError("metabolic_drag_coefficient is required for explicit-metrics evaluation")
        metabolic_drag = _non_negative(float(neural_compensation_factors), "metabolic_drag_coefficient")
        numeric_factors = []
        if solvent_id is not None:
            numeric_factors.append(float(solvent_id))
        numeric_factors.extend(float(value) for value in legacy_compensation_factors)
        names = ("ganglia_clustering", "em_ionic_relay", "endosymbiotic_neural_hub")
        compensation = dict(zip(names, numeric_factors))
        resolved_polymer_id = "EXPLICIT_METRICS"

    if not isinstance(stat_vector, Mapping):
        raise ValueError("stat_vector must be a mapping")
    factors = {
        "ganglia_clustering": 0.0,
        "em_ionic_relay": 0.0,
        "endosymbiotic_neural_hub": 0.0,
    }
    unknown_factors = set(compensation) - set(factors)
    if unknown_factors:
        raise ValueError(f"Unknown neural compensation factors: {sorted(unknown_factors)}")
    factors.update(compensation)
    explicit = {
        "ganglia_clustering": ganglia_clustering,
        "em_ionic_relay": em_ionic_relay,
        "endosymbiotic_neural_hub": endosymbiotic_neural_hub,
    }
    for name, value in explicit.items():
        if value is not None:
            factors[name] = value
    factors = {name: require_unit_interval(value, name) for name, value in factors.items()}

    velocity = require_positive(nerve_velocity, "nerve_signal_velocity_m_s")
    drag = _non_negative(metabolic_drag, "metabolic_drag_coefficient")
    needed = set(rules.iq_stat_weights) | set(rules.eq_stat_weights)
    norms = _normalised_stats(s0d, stat_vector, needed)
    reference = _normalised_stats(s0d, dict(rules.reference_stats), needed)

    def weighted_index(weights: Mapping[str, float], values: Mapping[str, float]) -> float:
        return sum(weight * values[stat_id] for stat_id, weight in weights.items())

    cognitive_index = weighted_index(rules.iq_stat_weights, norms)
    reference_cognitive = weighted_index(rules.iq_stat_weights, reference)
    reference_social = weighted_index(rules.eq_stat_weights, reference)
    if reference_cognitive <= 0.0 or reference_social <= 0.0:
        raise ValueError("Neural reference profile must have positive cognitive and social indices")

    raw_efficiency = (velocity / rules.reference_nerve_velocity_m_s) ** rules.velocity_exponent * (
        (1.0 + rules.drag_sensitivity * rules.reference_metabolic_drag)
        / (1.0 + rules.drag_sensitivity * drag)
    )
    remaining_efficiency_deficit = 1.0
    for name in ("ganglia_clustering", "em_ionic_relay", "endosymbiotic_neural_hub"):
        remaining_efficiency_deficit *= 1.0 - rules.compensation_strengths[name] * factors[name]
    compensation_recovery = 1.0 - remaining_efficiency_deficit
    effective_efficiency = raw_efficiency + max(0.0, 1.0 - raw_efficiency) * compensation_recovery

    iq_equivalent = (
        100.0 * math.sqrt(max(0.0, cognitive_index / reference_cognitive)) * effective_efficiency
    )
    social_index = weighted_index(rules.eq_stat_weights, norms)
    eq_score = 100.0 * math.sqrt(max(0.0, social_index / reference_social)) * (
        0.5 + 0.5 * effective_efficiency
    )
    coordination_norm = norms.get("neuromuscular_coordination", 0.0)
    tech_norm = norms.get("tech_potential", 0.0)
    tech_capable = (
        iq_equivalent >= rules.min_iq_equivalent
        and coordination_norm >= rules.min_coordination_norm
        and tech_norm >= rules.min_tech_potential_norm
    )
    return IQEQProfile(
        iq_equivalent=round(iq_equivalent, 2),
        eq_score=round(eq_score, 2),
        tech_capable_flag=bool(tech_capable),
        cognitive_index=round(cognitive_index, 6),
        raw_neural_efficiency=round(raw_efficiency, 6),
        compensation_recovery=round(compensation_recovery, 6),
        effective_neural_efficiency=round(effective_efficiency, 6),
        polymer_id=resolved_polymer_id,
        nerve_signal_velocity_m_s=round(velocity, 6),
        metabolic_drag_coefficient=round(drag, 6),
    )


def compute_ability_layer_budgets(
    snapshot, biome_stress: float, habitat_complexity: float
) -> tuple[LayerBudget, ...]:
    """Ability count per layer. Layer 1 may exceed 12 when stress or complexity exceed 1."""
    s0d = getattr(snapshot, "s0d", snapshot)
    rules = s0d.progression
    load = (
        rules.scaling_weights["biome_stress"] * _non_negative(biome_stress, "biome_stress")
        + rules.scaling_weights["habitat_complexity"]
        * _non_negative(habitat_complexity, "habitat_complexity")
    )
    budgets = []
    for spec in rules.ability_layers:
        effective = load if spec.open_ended else min(1.0, load)
        span = spec.max_abilities - spec.min_abilities
        count = spec.min_abilities + math.floor(span * effective + 1e-9)
        budgets.append(LayerBudget(layer=spec.layer, layer_id=spec.id, ability_count=count))
    return tuple(budgets)


def compute_ability_layer_quotas(snapshot, biome_stress: float, habitat_complexity: float):
    """Compatibility API returning an immutable {layer_number: ability_count} map."""
    from types import MappingProxyType

    return MappingProxyType(
        {budget.layer: budget.ability_count
         for budget in compute_ability_layer_budgets(snapshot, biome_stress, habitat_complexity)}
    )


def consolidate_organ_slots(
    snapshot, primitive_ids: Sequence[str], snapshot_0c=None
) -> OrganConsolidation:
    """
    Many-to-one multiplexing of primitives onto organ slots, never exceeding 24 organs.
    Pass the Module0Snapshot, or the 0D snapshot plus snapshot_0c.
    """
    s0d = getattr(snapshot, "s0d", snapshot)
    s0c = snapshot_0c or snapshot.s0c
    rule = s0d.progression.organ_multiplexing
    by_slot: dict[str, list[str]] = {}
    for pid in sorted(set(primitive_ids)):
        if pid in s0c.physical_primitives:
            primitive = s0c.physical_primitives[pid]
            role_hint = primitive.emergent_params.get("gemini_role_hint")
            if role_hint and role_hint in rule.role_to_organ_slot:
                slot = rule.role_to_organ_slot[role_hint]
            else:
                slot = rule.mechanism_category_slots[primitive.mechanism_category]
        elif pid in s0c.exotic_primitives:
            primitive = s0c.exotic_primitives[pid]
            role_hint = primitive.emergent_params.get("gemini_role_hint")
            slot = rule.role_to_organ_slot.get(role_hint, rule.exotic_slot) if role_hint else rule.exotic_slot
        else:
            raise ValueError(f"Unknown primitive_id: {pid}")
        by_slot.setdefault(slot, []).append(pid)
    organs = {
        slot: min(rule.slot_capacity[slot], math.ceil(len(ids) / rule.primitives_per_organ))
        for slot, ids in by_slot.items()
    }
    return OrganConsolidation(
        organs_by_slot=MappingProxyType(organs),
        primitives_by_slot=MappingProxyType({s: tuple(v) for s, v in by_slot.items()}),
        total_organs=sum(organs.values()),
    )


def resolve_companion_level(snapshot, bond_fraction: float) -> CompanionLevel:
    """Highest companion_progression_tree level unlocked at this bond fraction."""
    s0d = getattr(snapshot, "s0d", snapshot)
    bond = require_unit_interval(bond_fraction, "bond_fraction")
    unlocked = [
        lv for lv in s0d.progression.companion_levels.values() if bond >= lv.required_bond_fraction
    ]
    return max(unlocked, key=lambda lv: lv.level)


def resolve_companion_level_by_xp(snapshot, experience_points: float) -> CompanionLevel:
    """Return the highest XP-unlocked companion level from the 6-level progression curve."""
    s0d = getattr(snapshot, "s0d", snapshot)
    xp = require_finite(experience_points, "experience_points")
    if xp < 0.0:
        raise ValueError("experience_points must be >= 0")
    eligible = [
        level for level in s0d.progression.companion_levels.values()
        if xp >= level.xp_threshold
    ]
    if not eligible:
        raise ValueError("No companion progression level is unlocked")
    return max(eligible, key=lambda level: level.level)
