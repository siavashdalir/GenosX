"""Section 3.4: Compositional Ability Graphs, Thermodynamic/Information Balance & Fight-or-Flight Instincts."""

from __future__ import annotations

import random

from module3_evolution_engine.constants import INFORMATION_PRECONDITIONS
from module3_evolution_engine.guards import clamp, safe_div
from module3_evolution_engine.m0_adapter import Module0Adapter
from module3_evolution_engine.models import (
    CompositionalAbilityGraph,
    NonUniqueRealmEntity,
    SpeciesGenes,
    SurvivalInstinctSpec,
    UniqueRealmEntity,
    WorldInputs,
)


def _select_info_precondition(sp: SpeciesGenes) -> str:
    perc = sp.stats.get("perception", 0.3)
    intel = sp.stats.get("intelligence", 0.15)
    if intel >= 0.48:
        return "MAPPED_MEMORY"
    if perc >= 0.38:
        return "LINE_OF_SIGHT"
    return "CONTACT_SCAN"


def compile_species_abilities_and_instincts(
    species_list: list[SpeciesGenes],
    non_unique_realms: list[NonUniqueRealmEntity],
    unique_realms: list[UniqueRealmEntity],
    world_inputs: WorldInputs,
    m0: Module0Adapter,
    rng: random.Random,
) -> None:
    """Compile compositional physical/exotic abilities with preconditions/backlash + Fight-or-Flight fatigue."""
    phy_keys = list(m0.physical_primitives.keys()) or ["KINETIC_STRIKE"]
    exo_keys = list(m0.exotic_primitives.keys()) or ["COHESION_MEMORY"]

    for sp in species_list:
        if sp.extinct:
            continue

        existing_prims = {ab.primitive_id for ab in sp.ability_graphs}
        mass_range = clamp(safe_div(sp.mass_kg, m0.mass_reference_kg) * 6.0, 1.5, 45.0)
        info_pre = _select_info_precondition(sp)

        # 1. Core Physical Primitive ability (including PHASE_PERTURBATION local terraforming when resonant/high-tier)
        if not sp.ability_graphs:
            if sp.entity_kind in ("MINERAL_RESONANT", "SOLVENT_ANOMALY") and "PHASE_PERTURBATION" in phy_keys:
                prim_id = "PHASE_PERTURBATION"
                trigger = "ON_ENVIRONMENTAL_SHIFT"
            elif sp.trophic_level >= 3:
                prim_id = phy_keys[0]
                trigger = "ON_PREDATION_ENGAGE"
            else:
                prim_id = phy_keys[-1]
                trigger = "ON_EVASION_THREAT"

            stat_val = sp.stats.get("strength", 0.35) if sp.trophic_level >= 3 else sp.stats.get("evasion", 0.35)
            eval_res = m0.evaluate_physical_primitive(
                primitive_id=prim_id,
                mass_kg=sp.mass_kg,
                stat_value=stat_val,
                active_realm_level=sp.solvent_state_primitive_id,
            )
            cd = max(1.0, eval_res["cooldown_ticks"] * (1.0 - 0.35 * sp.composite_purity))
            sp.ability_graphs.append(
                CompositionalAbilityGraph(
                    ability_id=f"AB_PHY_{sp.species_id}_{prim_id}",
                    ability_domain="PHYSICAL",
                    trigger=trigger,
                    primitive_id=prim_id,
                    matter_state_target=sp.solvent_state_primitive_id,
                    magnitude=eval_res["magnitude"],
                    energy_cost=eval_res["energy_cost"],
                    cooldown_ticks=cd,
                    range_meters=mass_range,
                    anchor_condition="SURFACE_CONTACT" if sp.locomotion_mode == "SESSILE_ANCHOR" else "BIOME_BOUNDED",
                    information_precondition=info_pre,
                    biological_backlash={
                        "backlash_type": "THERMAL_LOAD",
                        "severity": round(max(0.05, eval_res["backlash"]), 6),
                    },
                    local_terraforming_flag=(prim_id == "PHASE_PERTURBATION"),
                )
            )
            existing_prims.add(prim_id)

        # 2. Unlock PHASE_PERTURBATION local terraforming for high environmental purity / tier
        if (
            "PHASE_PERTURBATION" in phy_keys
            and "PHASE_PERTURBATION" not in existing_prims
            and (sp.complexity_tier >= 3 or sp.survival_dna_purity.get("Environmental", 0.0) >= 0.35)
        ):
            eval_tp = m0.evaluate_physical_primitive(
                primitive_id="PHASE_PERTURBATION",
                mass_kg=sp.mass_kg,
                stat_value=sp.stats.get("thermal_tolerance", 0.4),
                active_realm_level="COMPOUND",
            )
            sp.ability_graphs.append(
                CompositionalAbilityGraph(
                    ability_id=f"AB_TERRA_{sp.species_id}_PHASE_PERTURBATION",
                    ability_domain="PHYSICAL",
                    trigger="ON_TERRAIN_TRAVERSAL",
                    primitive_id="PHASE_PERTURBATION",
                    matter_state_target=sp.solvent_state_primitive_id,
                    magnitude=eval_tp["magnitude"],
                    energy_cost=eval_tp["energy_cost"],
                    cooldown_ticks=max(1.5, eval_tp["cooldown_ticks"] * (1.0 - 0.3 * sp.composite_purity)),
                    range_meters=mass_range * 0.8,
                    anchor_condition="SOLVENT_IMMERSION",
                    information_precondition=info_pre,
                    biological_backlash={
                        "backlash_type": "ARRIVAL_SHOCKWAVE",
                        "severity": round(max(0.08, eval_tp["backlash"]), 6),
                    },
                    local_terraforming_flag=True,
                )
            )
            existing_prims.add("PHASE_PERTURBATION")

        # 3. Rare Realm-bleed exotic ability (REALM_NON_UNIQUE)
        if (sp.realm_bleed_traits or sp.stats.get("realm_resonance", 0.1) >= 0.65) and len(sp.ability_graphs) < 4:
            exo_id = exo_keys[hash(sp.species_id) % len(exo_keys)] if False else exo_keys[sum(ord(c) for c in sp.species_id) % len(exo_keys)]
            if exo_id not in existing_prims:
                realm_lvl = "COMPOUND"
                if sp.realm_bleed_traits:
                    parts = sp.realm_bleed_traits[0].split("_")
                    if len(parts) >= 2 and parts[1] in world_inputs.realm_layers:
                        realm_lvl = parts[1]
                ex_res = m0.evaluate_exotic_activation(
                    exotic_id=exo_id,
                    mass_kg=sp.mass_kg,
                    tier=sp.complexity_tier,
                    purity=sp.survival_dna_purity.get("Realm", 0.15),
                    realm=realm_lvl,
                    energy=sp.energy_budget,
                    preconditions=(info_pre,),
                )
                sp.ability_graphs.append(
                    CompositionalAbilityGraph(
                        ability_id=f"AB_EXO_{sp.species_id}_{exo_id}",
                        ability_domain="REALM_NON_UNIQUE",
                        trigger="ON_REALM_RESONANCE",
                        primitive_id=exo_id,
                        matter_state_target=realm_lvl,
                        magnitude=ex_res["magnitude"],
                        energy_cost=ex_res["energy_cost"],
                        cooldown_ticks=ex_res["cooldown_ticks"],
                        range_meters=mass_range * 1.15,
                        anchor_condition="REALM_HARMONIC_LOCK",
                        information_precondition=info_pre if info_pre in INFORMATION_PRECONDITIONS else "CONTACT_SCAN",
                        biological_backlash={
                            "backlash_type": "METABOLIC_DEBT",
                            "severity": round(max(0.08, ex_res["backlash"]), 6),
                        },
                        local_terraforming_flag=False,
                    )
                )

        # 4. Survival_Instinct_Trigger for top-tier lineages, strictly coupled with Post_Surge_Fatigue
        if sp.entity_kind == "FAUNA" and (sp.complexity_tier >= 3 or sp.trophic_level >= 3) and sp.survival_instinct is None:
            is_fighter = sp.trophic_level >= 3 and (
                sp.stats.get("strength", 0.3) >= sp.stats.get("evasion", 0.3) or rng.random() < 0.55
            )
            if is_fighter:
                sp.survival_instinct = SurvivalInstinctSpec(
                    trigger="ON_CRITICAL_DANGER",
                    mode="FIGHT_SURGE",
                    stat_deltas={"strength": 0.25, "reaction_time": 0.18},
                    post_surge_fatigue={
                        "energy_drain_ratio": 0.32,
                        "locomotion_speed_penalty": -0.22,
                        "reaction_time_penalty": -0.20,
                        "prey_resistance_penalty": -0.18,
                        "fatigue_duration_ticks": 3.0,
                    },
                )
            else:
                sp.survival_instinct = SurvivalInstinctSpec(
                    trigger="ON_CRITICAL_DANGER",
                    mode="FLIGHT_SURGE",
                    stat_deltas={"locomotion_speed": 0.28, "evasion": 0.24, "reaction_time": 0.15},
                    post_surge_fatigue={
                        "energy_drain_ratio": 0.30,
                        "locomotion_speed_penalty": -0.26,
                        "reaction_time_penalty": -0.18,
                        "prey_resistance_penalty": -0.20,
                        "fatigue_duration_ticks": 3.0,
                    },
                )

    # Compile Realm Non-Unique abilities
    for ent in non_unique_realms:
        if ent.ability_graphs:
            continue
        ex_res = m0.evaluate_exotic_activation(
            exotic_id=ent.primary_primitive_id,
            mass_kg=m0.mass_reference_kg,
            tier=ent.complexity_tier,
            purity=ent.purity_score,
            realm=ent.realm_level,
            energy=ent.energy,
            preconditions=("LINE_OF_SIGHT",),
        )
        ent.ability_graphs.append(
            CompositionalAbilityGraph(
                ability_id=f"AB_RNU_{ent.entity_id}",
                ability_domain="REALM_NON_UNIQUE",
                trigger="ON_REALM_RESONANCE",
                primitive_id=ent.primary_primitive_id,
                matter_state_target=ent.realm_level,
                magnitude=ex_res["magnitude"],
                energy_cost=ex_res["energy_cost"],
                cooldown_ticks=ex_res["cooldown_ticks"],
                range_meters=12.0,
                anchor_condition="REALM_LAYER_BOUND",
                information_precondition="LINE_OF_SIGHT",
                biological_backlash={
                    "backlash_type": "ARRIVAL_SHOCKWAVE",
                    "severity": round(max(0.05, ex_res["backlash"]), 6),
                },
            )
        )

    # Compile Unique Realm abilities (REALM_UNIQUE)
    for uq in unique_realms:
        if uq.ability_graphs:
            continue
        ex_res = m0.evaluate_exotic_activation(
            exotic_id=uq.primary_exotic_primitive_id,
            mass_kg=m0.mass_reference_kg * (0.9 + 0.9 * uq.power_score),
            tier=4,
            purity=uq.power_score,
            realm=uq.realm_level,
            energy=1.2 + 1.3 * uq.power_score,
            preconditions=("MAPPED_MEMORY", "CONTACT_SCAN"),
        )
        uq.ability_graphs.append(
            CompositionalAbilityGraph(
                ability_id=f"AB_UNQ_{uq.unique_id}",
                ability_domain="REALM_UNIQUE",
                trigger="ON_POCKET_INTRUSION",
                primitive_id=uq.primary_exotic_primitive_id,
                matter_state_target=uq.realm_level,
                magnitude=ex_res["magnitude"],
                energy_cost=ex_res["energy_cost"],
                cooldown_ticks=ex_res["cooldown_ticks"],
                range_meters=12.0 + 14.0 * uq.power_score,
                anchor_condition="UNIQUE_SOLVENT_POCKET_LOCK",
                information_precondition="MAPPED_MEMORY",
                biological_backlash={
                    "backlash_type": "THERMAL_LOAD",
                    "severity": round(max(0.1, ex_res["backlash"]), 6),
                },
            )
        )
