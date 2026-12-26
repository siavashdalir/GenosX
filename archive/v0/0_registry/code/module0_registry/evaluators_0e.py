"""Deterministic morphological, kinematic grace, and flora budget evaluators for 0E."""

from __future__ import annotations

from typing import Mapping

from .models_0e import (
    AnatomyBiasProfile,
    MorphologyAttractionResult,
    RegistrySnapshot0E,
)
from .validators import require_unit_interval


def evaluate_morphology_attractors(
    snapshot: RegistrySnapshot0E,
    bias_mode: str,
    purity_scores: Mapping[str, float],
    neuromuscular_coordination_norm: float,
    hero_archetype_id: str | None = None,
) -> MorphologyAttractionResult:
    """
    Compute purity-scaled posture/grace score, Module 5/5.5 beauty critic threshold check,
    gait phase offsets, and shrinkwrap hero pull for Module 4 & 5.
    """
    if bias_mode not in snapshot.bias_profiles:
        raise ValueError(f"Unknown anatomy bias_mode: {bias_mode}")
    profile: AnatomyBiasProfile = snapshot.bias_profiles[bias_mode]
    coord = require_unit_interval(neuromuscular_coordination_norm, "neuromuscular_coordination_norm")

    purity_contrib = sum(
        weight * require_unit_interval(float(purity_scores.get(axis, 0.0)), f"purity[{axis}]")
        for axis, weight in profile.kinematic_grace.purity_posture_weights.items()
    )

    kin = profile.kinematic_grace
    kinematic_polish = 0.25 * (
        kin.head_eye_stabilization_weight
        + kin.spine_s_curve_anticipation_weight
        + kin.breathing_motion_weight
        + kin.tail_counterbalance_weight
    )
    grace_score = min(1.0, 0.45 * purity_contrib + 0.30 * coord + 0.25 * kinematic_polish)

    chosen_hero = hero_archetype_id or "Quadruped_Mammal"
    if chosen_hero not in snapshot.hero_archetypes:
        raise ValueError(f"Unknown hero_archetype_id: {chosen_hero}")
    hero = snapshot.hero_archetypes[chosen_hero]

    gait_phases = kin.gait_phase_offsets.get(
        hero.default_gait_key,
        kin.gait_phase_offsets.get("QUADRUPED_TROT", (0.0, 0.5)),
    )
    eff_pull = profile.topological.shrinkwrap_hero_pull_weight * (0.75 + 0.25 * grace_score)

    return MorphologyAttractionResult(
        bias_mode=bias_mode,
        hero_archetype_id=chosen_hero,
        grace_posture_score=round(grace_score, 4),
        meets_beauty_floor=grace_score >= kin.beauty_critic_grace_floor,
        recommended_gait_phases=gait_phases,
        effective_shrinkwrap_pull=round(min(1.0, eff_pull), 4),
    )
