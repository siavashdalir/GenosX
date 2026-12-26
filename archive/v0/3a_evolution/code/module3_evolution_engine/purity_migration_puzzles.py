"""Sections 3.5 & 3.6: Multi-Axis Purity, Biome Migration, Capture Puzzles, Locomotion & Dynamic Stop Condition."""

from __future__ import annotations

from typing import Any

from module3_evolution_engine.constants import MaturityThresholds
from module3_evolution_engine.guards import clamp, ensure_finite, safe_div
from module3_evolution_engine.m0_adapter import Module0Adapter
from module3_evolution_engine.models import (
    BiomeContext,
    CapturePuzzleStep,
    SpeciesGenes,
    UniqueRealmEntity,
    WorldInputs,
)


def classify_locomotion_mode(sp: SpeciesGenes, biome: BiomeContext | None) -> str:
    """Classify species into emergent locomotion_mode (Section 3.6)."""
    if sp.entity_kind in ("FLORA_AUTOTROPH", "MINERAL_RESONANT", "SOLVENT_ANOMALY"):
        return "SESSILE_ANCHOR"

    fluid_density = biome.dominant_surface_fluid_density if biome else 1.2
    relief = (biome.relief_archetype if biome else "PLAINS").upper()
    speed = sp.stats.get("locomotion_speed", 0.3)
    integrity = sp.stats.get("structural_integrity", 0.3)
    coord = sp.stats.get("neuromuscular_coordination", 0.3)

    if "FLUID" in sp.solvent_state_primitive_id.upper() and integrity < 0.28:
        return "FLUID_COHESIVE"
    if fluid_density >= 500.0 or "OCEAN" in relief or "HYDRO" in relief or "AQUATIC" in relief:
        if len(sp.adapted_biome_ids) > 1 and coord >= 0.42:
            return "AMPHIBIOUS"
        return "AQUATIC_SWIMMER"
    if "GAS" in relief or "AERO" in relief or (sp.mass_kg < 8.0 and speed >= 0.55 and integrity < 0.45):
        return "AEROSTATIC_DRIFTER"
    if "CAVERN" in relief or "SUBTERRANEAN" in relief or (integrity >= 0.72 and sp.stats.get("strength", 0.3) >= 0.65 and speed < 0.45):
        return "BURROWING"
    if len(sp.adapted_biome_ids) > 1 and sp.stats.get("thermal_tolerance", 0.3) >= 0.55 and sp.stats.get("pressure_tolerance", 0.3) >= 0.55:
        return "AMPHIBIOUS"
    return "TERRESTRIAL_ARTICULATED"


def assign_passive_utility_domains(sp: SpeciesGenes) -> list[str]:
    """Emit passive_utility_domain[] bounded to species adapted_biome_ids."""
    domains: list[str] = []
    if sp.entity_kind in ("MINERAL_RESONANT", "FLORA_AUTOTROPH"):
        domains.append("MINERAL_FORAGER" if sp.entity_kind == "MINERAL_RESONANT" else "FIBER_HARVESTER")
    if sp.stats.get("realm_resonance", 0.0) >= 0.45 or sp.realm_bleed_traits:
        domains.append("REALM_SEEKER")
    if sp.stats.get("structural_integrity", 0.0) >= 0.55:
        domains.append("MINERAL_FORAGER")
    if sp.stats.get("thermal_tolerance", 0.0) >= 0.55:
        domains.append("THERMAL_STABILIZER")
    if sp.locomotion_mode in ("AQUATIC_SWIMMER", "FLUID_COHESIVE", "AMPHIBIOUS"):
        domains.append("FLUID_FILTERER")
    if not domains:
        domains.append("FIBER_HARVESTER")
    # Deduplicate preserving order
    return list(dict.fromkeys(domains))


def evaluate_biome_migration(
    species_list: list[SpeciesGenes],
    world_inputs: WorldInputs,
) -> None:
    """Evaluate migration_chemistry_deltas[] edges and colonize compatible adjacent biomes."""
    for sp in species_list:
        if sp.extinct or sp.entity_kind in ("FLORA_AUTOTROPH", "MINERAL_RESONANT", "SOLVENT_ANOMALY", "HUMAN_HOST_ARCHETYPE"):
            continue
        env_purity = sp.survival_dna_purity.get("Environmental", 0.1)
        thermal_span = max(0.0, sp.thermal_tolerance_max_K - sp.thermal_tolerance_min_K)

        for delta in world_inputs.migration_deltas:
            if delta.from_biome_id not in sp.adapted_biome_ids:
                continue
            if delta.to_biome_id in sp.adapted_biome_ids:
                continue
            target_biome = world_inputs.biomes.get(delta.to_biome_id)
            if target_biome is None or not target_biome.viable_backbones:
                continue

            # Thermal & pressure readiness
            thermal_capacity = thermal_span * 0.5 + env_purity * 65.0 + sp.stats.get("thermal_tolerance", 0.3) * 45.0
            pressure_capacity = sp.pressure_tolerance_atm + sp.stats.get("pressure_tolerance", 0.3) * 3.0
            barrier_reduction = (0.2 if delta.shared_solvent else 0.0) + (0.15 if delta.shared_polymer else 0.0)
            effective_barrier = max(0.05, delta.chemical_barrier_difficulty - barrier_reduction)
            adaptation_score = (
                0.4 * sp.stats.get("thermal_tolerance", 0.3)
                + 0.35 * sp.stats.get("pressure_tolerance", 0.3)
                + 0.25 * env_purity
                + 0.15 * sp.stats.get("locomotion_speed", 0.3)
            )

            if (
                thermal_capacity >= delta.thermal_adaptation_gap_K
                and pressure_capacity >= delta.pressure_adaptation_ratio
                and adaptation_score >= effective_barrier * 0.75
            ):
                sp.adapted_biome_ids.append(delta.to_biome_id)
                sp.survival_dna_purity["Environmental"] = clamp(env_purity + 0.06, 0.0, 1.0)

        home_biome = world_inputs.biomes.get(sp.home_biome_id)
        sp.locomotion_mode = classify_locomotion_mode(sp, home_biome)
        sp.passive_utility_domain = assign_passive_utility_domains(sp)


def compile_capture_puzzle_chains(
    species_list: list[SpeciesGenes],
    unique_realms: list[UniqueRealmEntity],
    world_inputs: WorldInputs,
    m0: Module0Adapter,
) -> None:
    """Map top 2-3 Vulnerability_Vector axes to distinct s0d.minigame_templates."""
    templates = list(m0.minigame_templates.keys()) or ["MG_PERCEPTION", "MG_REACTION_TIME", "MG_STAMINA"]

    for sp in species_list:
        if sp.extinct:
            continue
        biome = world_inputs.biomes.get(sp.home_biome_id)
        ambient_hazard = f"{biome.relief_archetype}_EROSION" if biome else "AMBIENT_NONE"
        signal_medium = sp.solvent_state_primitive_id

        ranked_axes = sorted(
            sp.vulnerability_vector.items(),
            key=lambda kv: kv[1],
            reverse=True,
        )
        step_count = 3 if (sp.complexity_tier >= 3 or sp.composite_purity >= 0.45) else 2
        top_axes = ranked_axes[:step_count]

        used_templates: set[str] = set()
        chain: list[CapturePuzzleStep] = []
        for idx, (axis, vuln_score) in enumerate(top_axes, start=1):
            chosen_tmpl = None
            for t_id in templates:
                if t_id not in used_templates and axis.lower().split("_")[0] in t_id.lower():
                    chosen_tmpl = t_id
                    break
            if chosen_tmpl is None:
                for t_id in templates:
                    if t_id not in used_templates:
                        chosen_tmpl = t_id
                        break
            if chosen_tmpl is None:
                chosen_tmpl = templates[(idx - 1) % len(templates)]
            used_templates.add(chosen_tmpl)

            difficulty = clamp(0.25 + 0.55 * sp.prey_resistance_score + 0.1 * (1.0 - vuln_score), 0.1, 0.95)
            scaled = m0.generate_capture_minigame_params(
                template_id=chosen_tmpl,
                player_stat_value=0.55,
                target_difficulty=difficulty,
            )
            chain.append(
                CapturePuzzleStep(
                    step_index=idx,
                    vulnerability_axis=axis,
                    minigame_template_id=chosen_tmpl,
                    scaled_params=scaled,
                    ambient_hazard=ambient_hazard,
                    signal_medium=signal_medium,
                )
            )
        sp.capture_puzzle_chain = chain

    # Compile 2-3 step capture puzzle chains for 1-of-1 Unique_Realm_Entities
    for uq in unique_realms:
        axes = list(m0.vulnerability_axes[:3]) or ["Perception", "Reaction_Time", "Stamina"]
        chain_uq: list[CapturePuzzleStep] = []
        shield = ensure_finite(uq.mini_biome_spec.get("isolation_shield_score", 0.85), "shield", 0.85)
        for idx in range(min(3, len(templates))):
            ax = axes[idx % len(axes)]
            tmpl_id = templates[(idx + len(uq.realm_level)) % len(templates)]
            scaled = m0.generate_capture_minigame_params(
                template_id=tmpl_id,
                player_stat_value=0.60,
                target_difficulty=clamp(0.45 + 0.45 * shield, 0.3, 0.98),
            )
            chain_uq.append(
                CapturePuzzleStep(
                    step_index=idx + 1,
                    vulnerability_axis=ax,
                    minigame_template_id=tmpl_id,
                    scaled_params=scaled,
                    ambient_hazard=f"{uq.mini_biome_spec['mini_biome_archetype']}_RESONANCE",
                    signal_medium=uq.realm_level,
                )
            )
        uq.capture_puzzle_chain = chain_uq


def finalize_endgame_hooks_and_attractors(
    species_list: list[SpeciesGenes],
    bias_mode: str,
    m0: Module0Adapter,
    thresholds: MaturityThresholds,
) -> float:
    """Assign tech_capable_flag, adaptive_tech_counter_hook, reserved hooks, and return attractor convergence."""
    attractor_scores: list[float] = []

    for sp in species_list:
        if sp.extinct:
            continue

        # Update morphology attractor alignment & symmetry hint
        coord_norm = (
            clamp(sp.stats.get("locomotion_speed", 0.3), 0.0, 1.0),
            clamp(sp.stats.get("structural_integrity", 0.4), 0.0, 1.0),
            clamp(sp.composite_purity, 0.0, 1.0),
        )
        attr = m0.evaluate_morphology_attractors(
            bias_mode=bias_mode,
            purity_scores=sp.survival_dna_purity,
            coord_norm=coord_norm,
            hero_id="HUMAN_HOST_DEFAULT" if bias_mode == "EARTH_STRICT" else None,
        )
        attractor_scores.append(attr["convergence_score"])
        if sp.entity_kind == "FAUNA":
            sp.symmetry_hint = attr["symmetry_hint"]

        tech_val = sp.stats.get("tech_potential", 0.0)
        sp.tech_capable_flag = (
            sp.entity_kind == "FAUNA"
            and tech_val >= thresholds.tech_potential_threshold
            and sp.complexity_tier >= 3
        )
        if sp.tech_capable_flag or (sp.trophic_level >= 4 and sp.stats.get("intelligence", 0.0) >= 0.48):
            sp.adaptive_tech_counter_hook = {
                "enabled": True,
                "counter_strategy": "ADAPTIVE_TOOL_EVASION" if sp.stats.get("deception", 0.0) >= 0.45 else "COUNTER_CARAPACE",
                "trigger_tech_level": round(tech_val, 4),
            }
        else:
            sp.adaptive_tech_counter_hook = {"enabled": False}

        sp.reserved_behavior_hooks.setdefault("tameable", sp.tameable_flag)
        sp.reserved_behavior_hooks.setdefault("colonial_swarm", sp.colonial_swarm_flag)
        sp.reserved_behavior_hooks.setdefault("human_targeted_mechanisms", list(sp.human_targeted_mechanisms))
        sp.reserved_relation_hooks.setdefault("adapted_biome_count", len(sp.adapted_biome_ids))
        sp.reserved_relation_hooks.setdefault("realm_bleed_count", len(sp.realm_bleed_traits))

    return safe_div(sum(attractor_scores), max(1, len(attractor_scores))) if attractor_scores else 1.0


def evaluate_maturity_stop_condition(
    species_list: list[SpeciesGenes],
    world_inputs: WorldInputs,
    bias_mode: str,
    generation: int,
    max_generations: int,
    extinction_window_history: list[int],
    m0: Module0Adapter,
    thresholds: MaturityThresholds,
) -> tuple[bool, dict[str, Any]]:
    """Evaluate dynamic Maturity_Thresholds stop condition (Section 3.6)."""
    active = [sp for sp in species_list if not sp.extinct and sp.entity_kind != "HUMAN_HOST_ARCHETYPE"]
    trophic_depth = max((sp.trophic_level for sp in active), default=0)
    locomotion_diversity = len({sp.locomotion_mode for sp in active})

    # Normalized biome-relative stat ceilings met
    viable_biomes = [b for b in world_inputs.biomes.values() if b.viable_backbones]
    biomes_meeting_ceiling = 0
    for biome in viable_biomes:
        b_sp = [sp for sp in active if sp.home_biome_id == biome.biome_id]
        if not b_sp:
            continue
        max_stat_avg = max(
            safe_div(
                sp.stats.get("strength", 0.0)
                + sp.stats.get("evasion", 0.0)
                + sp.stats.get("stamina", 0.0)
                + sp.stats.get("perception", 0.0),
                4.0,
            )
            for sp in b_sp
        )
        normalized_ceiling = safe_div(max_stat_avg, max(0.35, biome.energy_ceiling))
        if normalized_ceiling >= thresholds.stat_ceiling_ratio:
            biomes_meeting_ceiling += 1

    ceiling_coverage = safe_div(float(biomes_meeting_ceiling), max(1.0, float(len(viable_biomes))))
    stat_ceilings_met = ceiling_coverage >= thresholds.biome_ceiling_coverage

    win = thresholds.extinction_equilibrium_window
    equilibrium_met = (
        len(extinction_window_history) >= win
        and sum(extinction_window_history[-win:]) == 0
    )

    attractor_score = finalize_endgame_hooks_and_attractors(species_list, bias_mode, m0, thresholds)
    if bias_mode in ("EARTH_STRICT", "RELATABLE_ALIEN"):
        attractor_converged = attractor_score >= thresholds.attractor_convergence_min
    else:
        attractor_converged = True

    all_criteria_met = (
        generation >= thresholds.min_generations_before_stop
        and trophic_depth >= thresholds.min_trophic_depth
        and locomotion_diversity >= thresholds.min_locomotion_diversity
        and stat_ceilings_met
        and equilibrium_met
        and attractor_converged
    )
    capped = generation >= max_generations
    should_stop = all_criteria_met or capped

    reason = (
        "MATURITY_THRESHOLDS_MET"
        if all_criteria_met
        else ("MAX_GENERATIONS_CAP_REACHED" if capped else "EVOLVING")
    )
    status = {
        "converged": bool(all_criteria_met),
        "reason": reason,
        "trophic_depth": int(trophic_depth),
        "locomotion_diversity": int(locomotion_diversity),
        "biome_ceiling_coverage": round(ceiling_coverage, 4),
        "stat_ceilings_met": bool(stat_ceilings_met),
        "extinction_equilibrium_met": bool(equilibrium_met),
        "attractor_score": round(attractor_score, 4),
        "attractor_converged": bool(attractor_converged),
        "capped_by_max_generations": bool(capped and not all_criteria_met),
    }
    return should_stop, status
