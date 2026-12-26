"""Deterministic DAG cycle breaker, tier-compounding, dot-product ecology, and minigame evaluators."""

from __future__ import annotations

import math
from collections import deque
from typing import Mapping

from .models_0d import (
    CaptureMinigameTemplate,
    CompoundingEvaluationResult,
    EcologicalInteractionRule,
    EcologicalOutcomeResult,
    RegistrySnapshot0D,
    ScaledMinigameParams,
    StatDefinition,
)
from .validators import require_finite, require_unit_interval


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
