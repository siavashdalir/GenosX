"""Section 3.2: Complexity-Scaled Stat Web, Metabolic Selective Pressures & Macro-Trait Consolidation."""

from __future__ import annotations

import random
from typing import Any

from module3_evolution_engine.guards import clamp, ensure_finite, safe_div
from module3_evolution_engine.m0_adapter import Module0Adapter, _extract_attr
from module3_evolution_engine.models import BiomeContext, SpeciesGenes


def apply_stat_compounding_and_selection(
    species_list: list[SpeciesGenes],
    biomes: dict[str, BiomeContext],
    m0: Module0Adapter,
    topo_order: tuple[str, ...],
    rng: random.Random,
) -> int:
    """Advance stat DAG compounding, apply metabolic_cost_weight taxes, and crystallize macro-traits."""
    extinction_events = 0

    for sp in species_list:
        if sp.extinct:
            continue
        if sp.entity_kind == "HUMAN_HOST_ARCHETYPE":
            continue

        biome = biomes.get(sp.home_biome_id)
        energy_ceiling = biome.energy_ceiling if biome else 1.0

        # Gather organ cluster counts for tier compounding
        cluster_counts: dict[str, int] = {}
        for org in sp.organs:
            cluster_counts[org.functional_category] = (
                cluster_counts.get(org.functional_category, 0) + int(org.cluster_count)
            )

        surplus = clamp(
            sp.stats.get("metabolic_surplus", 0.35) * energy_ceiling,
            0.0,
            1.5,
        )
        comp_res = m0.evaluate_tier_compounding(
            stat_values=sp.stats,
            metabolic_surplus=surplus,
            cluster_counts=cluster_counts,
        )
        compounded = comp_res["compounded_stats"]

        # Topological DAG update ensuring locomotion_speed and reaction_time evolve separately
        for stat_name in topo_order:
            cur = ensure_finite(sp.stats.get(stat_name, 0.2), stat_name, 0.2)
            target_val = ensure_finite(compounded.get(stat_name, cur), stat_name, cur)
            drift = rng.uniform(-0.015, 0.03)
            # Small differentiation between locomotion_speed and reaction_time
            if stat_name == "locomotion_speed":
                coord = sp.stats.get("neuromuscular_coordination", 0.3)
                drift += 0.02 * coord
            elif stat_name == "reaction_time":
                perc = sp.stats.get("perception", 0.3)
                drift += 0.02 * perc
            blended = 0.72 * cur + 0.28 * target_val + drift
            if sp.entity_kind != "FAUNA" and stat_name == "locomotion_speed":
                blended = 0.0
            sp.stats[stat_name] = clamp(blended, 0.0 if stat_name == "locomotion_speed" else 0.02, 1.35)

        # Metabolic selective pressure: high intelligence, tech_potential, metabolic_rate tax energy
        total_tax = ensure_finite(comp_res.get("metabolic_tax", 0.0), "metabolic_tax", 0.0)
        for stat_name, stat_def in m0.stats.items():
            cost_w = ensure_finite(
                _extract_attr(stat_def, ("metabolic_cost_weight", "cost_weight"), 0.03),
                f"{stat_name}_cost",
                0.03,
            )
            val = sp.stats.get(stat_name, 0.1)
            if stat_name in ("intelligence", "tech_potential", "metabolic_rate"):
                total_tax += cost_w * val * 1.4
            else:
                total_tax += cost_w * val * 0.25

        mitigation = (
            0.35 * sp.stats.get("strength", 0.2)
            + 0.30 * sp.stats.get("evasion", 0.2)
            + 0.20 * sp.stats.get("deception", 0.15)
            + 0.25 * sp.survival_dna_purity.get("Social_Mutual", 0.1)
        )
        net_pressure = max(0.0, total_tax - mitigation * 0.22)
        sp.energy_budget = clamp(sp.energy_budget + 0.08 * energy_ceiling - net_pressure * 0.15, 0.05, 3.0)
        sp.fitness_score = clamp(
            sp.fitness_score + 0.06 * sp.energy_budget - net_pressure * 0.18,
            0.0,
            2.0,
        )

        # Natural extinction when uncompensated metabolic debt collapses fitness & population
        if sp.fitness_score < 0.08 or sp.energy_budget < 0.08 or sp.population <= 0:
            sp.population = max(0, sp.population - 5)
            if sp.population == 0 or sp.fitness_score < 0.04:
                sp.extinct = True
                extinction_events += 1
                continue

        # Complexity tier progression driven by organ consolidation + compounded stats
        tier_score = (
            0.30 * sp.stats.get("intelligence", 0.1)
            + 0.25 * sp.stats.get("neuromuscular_coordination", 0.2)
            + 0.25 * sp.composite_purity
            + 0.20 * min(1.0, safe_div(float(sum(o.cluster_count for o in sp.organs)), 10.0))
        )
        suggested_tier = comp_res.get("complexity_tier")
        if suggested_tier is not None:
            sp.complexity_tier = max(sp.complexity_tier, min(5, int(suggested_tier)))
        elif sp.entity_kind == "FAUNA":
            if tier_score >= 0.72:
                sp.complexity_tier = max(sp.complexity_tier, 4)
            elif tier_score >= 0.52:
                sp.complexity_tier = max(sp.complexity_tier, 3)
            elif tier_score >= 0.34:
                sp.complexity_tier = max(sp.complexity_tier, 2)

        # Crystallize stable stat clusters into macro_traits via s0d.macro_traits
        for mt_id, mt_def in m0.macro_traits.items():
            if mt_id in sp.macro_traits:
                continue
            thresholds = _extract_attr(mt_def, ("macro_trait_thresholds", "thresholds", "stat_thresholds"), {})
            if isinstance(thresholds, dict) and thresholds:
                met = all(
                    sp.stats.get(str(k), 0.0) >= ensure_finite(v, str(k), 0.99)
                    for k, v in thresholds.items()
                )
                if met:
                    sp.macro_traits.append(mt_id)

    return extinction_events
