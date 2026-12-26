"""Section 3.3: 5-Way Ecological Loop, Hierarchical Organ Consolidation & Realm Stratification/Bleed."""

from __future__ import annotations

import random
from typing import Any

from module3_evolution_engine.constants import (
    HUMAN_TARGET_VULNERABILITIES,
    MAX_ORGAN_NODES,
    MIN_REFUGIA_LINEAGES_PER_BIOME,
    REALM_LAYERS,
    TROPHIC_ROLES,
    UNIVERSAL_FUNCTIONAL_NODES,
)
from module3_evolution_engine.guards import clamp, ensure_finite, safe_div
from module3_evolution_engine.m0_adapter import Module0Adapter
from module3_evolution_engine.models import (
    CompositionalAbilityGraph,
    ConsolidatedOrganNode,
    NonUniqueRealmEntity,
    SpeciesGenes,
    TrophicLineageEdge,
    WorldInputs,
)


def consolidate_organs(species: SpeciesGenes, m0: Module0Adapter) -> None:
    """Enforce hierarchical organ consolidation and strict <= 24 node cap."""
    if not species.organs:
        return

    # 1. Stack identical organs on (source_key, functional_category)
    merged: dict[tuple[str, str], ConsolidatedOrganNode] = {}
    for org in species.organs:
        key = (org.source_key, org.functional_category)
        if key in merged:
            existing = merged[key]
            existing.cluster_count += int(org.cluster_count)
            existing.power_level = clamp(existing.power_level + 0.35 * org.power_level, 0.5, 10.0)
            existing.impact_score = clamp(max(existing.impact_score, org.impact_score) + 0.1, 0.1, 10.0)
            existing.is_macro_consolidated = existing.is_macro_consolidated or org.is_macro_consolidated
        else:
            merged[key] = ConsolidatedOrganNode(
                organ_id=org.organ_id,
                source_key=org.source_key,
                functional_category=org.functional_category,
                power_level=org.power_level,
                cluster_count=org.cluster_count,
                impact_score=org.impact_score,
                is_macro_consolidated=org.is_macro_consolidated,
            )

    nodes = list(merged.values())

    # 2. At higher tiers or when exceeding cap, compress low-impact nodes into universal_functional_nodes
    ufn_list = list(m0.universal_functional_nodes.keys()) or list(UNIVERSAL_FUNCTIONAL_NODES)
    if species.complexity_tier >= 3 or len(nodes) > MAX_ORGAN_NODES:
        by_cat: dict[str, list[ConsolidatedOrganNode]] = {}
        for node in nodes:
            cat = node.functional_category if node.functional_category in ufn_list else ufn_list[0]
            by_cat.setdefault(cat, []).append(node)

        compressed: list[ConsolidatedOrganNode] = []
        for cat, cat_nodes in by_cat.items():
            cat_nodes.sort(key=lambda n: n.impact_score, reverse=True)
            keep_count = 3 if len(nodes) <= MAX_ORGAN_NODES else 2
            compressed.extend(cat_nodes[:keep_count])
            tail = cat_nodes[keep_count:]
            if tail:
                compressed.append(
                    ConsolidatedOrganNode(
                        organ_id=f"ORG_{species.species_id}_MACRO_{cat}",
                        source_key=f"MACRO_{cat}",
                        functional_category=cat,
                        power_level=clamp(sum(n.power_level for n in tail) * 0.75, 1.0, 12.0),
                        cluster_count=sum(n.cluster_count for n in tail),
                        impact_score=clamp(max(n.impact_score for n in tail) + 0.25, 0.5, 10.0),
                        is_macro_consolidated=True,
                    )
                )
        nodes = compressed

    # 3. Hard pruning cap <= 24 active organ nodes
    if len(nodes) > MAX_ORGAN_NODES:
        nodes.sort(key=lambda n: (n.is_macro_consolidated, n.impact_score, n.cluster_count), reverse=True)
        nodes = nodes[:MAX_ORGAN_NODES]

    species.organs = nodes


def _build_attack_vector(
    initiator: SpeciesGenes,
    target: SpeciesGenes,
    m0: Module0Adapter,
    bias_mode: str,
) -> dict[str, float]:
    vec: dict[str, float] = {}
    for axis in m0.vulnerability_axes:
        ax_l = axis.lower()
        if "perception" in ax_l:
            val = 0.6 * initiator.stats.get("deception", 0.2) + 0.4 * initiator.stats.get("evasion", 0.2)
        elif "reaction" in ax_l:
            val = 0.65 * initiator.stats.get("reaction_time", 0.25) + 0.35 * initiator.stats.get("locomotion_speed", 0.25)
        elif "stamina" in ax_l:
            val = 0.6 * initiator.stats.get("stamina", 0.3) + 0.4 * initiator.stats.get("metabolic_rate", 0.3)
        elif "strength" in ax_l:
            val = 0.75 * initiator.stats.get("strength", 0.3) + 0.25 * initiator.stats.get("structural_integrity", 0.3)
        elif "charisma" in ax_l:
            val = 0.6 * initiator.stats.get("charisma_social", 0.2) + 0.4 * initiator.stats.get("deception", 0.2)
        else:
            val = 0.5 * initiator.stats.get("strength", 0.3) + 0.5 * initiator.stats.get("intelligence", 0.2)

        # Co-evolutionary specialization if targeting Human_Host_Archetype under EARTH_STRICT
        if bias_mode == "EARTH_STRICT" and target.entity_kind == "HUMAN_HOST_ARCHETYPE":
            val = clamp(val + 0.12, 0.05, 1.2)
        vec[axis] = clamp(val, 0.05, 1.2)
    return vec


def _attempt_endosymbiosis(
    predator: SpeciesGenes,
    prey: SpeciesGenes,
    m0: Module0Adapter,
    rng: random.Random,
) -> str | None:
    """Evaluate concurrent Endosymbiosis using membrane_permeability, metabolic_surplus, intelligence, prey_resistance."""
    perm = predator.stats.get("membrane_permeability", 0.3)
    surplus = predator.stats.get("metabolic_surplus", 0.3)
    intel = predator.stats.get("intelligence", 0.15)
    resist = max(0.05, prey.prey_resistance_score)

    chemistry_match = 1.0 if predator.solvent_id == prey.solvent_id else 0.78
    polymer_match = 1.0 if predator.polymer_id == prey.polymer_id else 0.88
    compatibility = 0.55 * chemistry_match + 0.45 * polymer_match
    prob = clamp(
        safe_div((0.30 * perm + 0.28 * surplus + 0.27 * intel) * compatibility, 0.72 + resist),
        0.025,
        0.62,
    )
    if rng.random() > prob:
        return None

    # Absorb either 1 structural organ node OR 1 compositional Ability_Graph
    if prey.ability_graphs and len(predator.ability_graphs) < 4 and rng.random() < 0.42:
        donor_ab = rng.choice(prey.ability_graphs)
        if all(ab.primitive_id != donor_ab.primitive_id for ab in predator.ability_graphs):
            predator.ability_graphs.append(
                CompositionalAbilityGraph(
                    ability_id=f"AB_ENDO_{predator.species_id}_{donor_ab.primitive_id}",
                    ability_domain=donor_ab.ability_domain,
                    trigger=donor_ab.trigger,
                    primitive_id=donor_ab.primitive_id,
                    matter_state_target=donor_ab.matter_state_target,
                    magnitude=donor_ab.magnitude * 0.9,
                    energy_cost=donor_ab.energy_cost,
                    cooldown_ticks=donor_ab.cooldown_ticks,
                    range_meters=donor_ab.range_meters,
                    anchor_condition=donor_ab.anchor_condition,
                    information_precondition=donor_ab.information_precondition,
                    biological_backlash=dict(donor_ab.biological_backlash),
                    local_terraforming_flag=donor_ab.local_terraforming_flag,
                )
            )
            return donor_ab.ability_id

    if prey.organs and len(predator.organs) < MAX_ORGAN_NODES:
        donor_org = rng.choice(prey.organs)
        predator.organs.append(
            ConsolidatedOrganNode(
                organ_id=f"ORG_ENDO_{predator.species_id}_{donor_org.source_key}",
                source_key=donor_org.source_key,
                functional_category=donor_org.functional_category,
                power_level=donor_org.power_level * 0.85,
                cluster_count=1,
                impact_score=donor_org.impact_score * 0.9,
            )
        )
        consolidate_organs(predator, m0)
        return donor_org.source_key

    return None


def _update_composite_purity(sp: SpeciesGenes) -> None:
    vals = list(sp.survival_dna_purity.values())
    sp.composite_purity = clamp(sum(vals) / max(1, len(vals)), 0.0, 1.0)
    sp.prey_resistance_score = clamp(
        0.15 + 0.55 * sp.composite_purity + 0.12 * (sp.complexity_tier - 1),
        0.08,
        0.98,
    )


def _enforce_refugia_floor(
    species_list: list[SpeciesGenes],
    world_inputs: WorldInputs,
) -> None:
    """Prevent premature biome-wide collapse before maturity."""
    for biome_id, biome in world_inputs.biomes.items():
        if not biome.viable_backbones:
            continue
        biome_all = [
            sp for sp in species_list
            if sp.home_biome_id == biome_id and sp.entity_kind != "HUMAN_HOST_ARCHETYPE"
        ]
        active = [sp for sp in biome_all if not sp.extinct]
        if len(active) < MIN_REFUGIA_LINEAGES_PER_BIOME and biome_all:
            candidates = sorted(biome_all, key=lambda s: (s.trophic_level, s.backbone_rank))
            for cand in candidates:
                if len(active) >= MIN_REFUGIA_LINEAGES_PER_BIOME:
                    break
                if cand.extinct:
                    cand.extinct = False
                    cand.population = 18
                    cand.energy_budget = max(0.55, cand.energy_budget)
                    cand.fitness_score = max(0.42, cand.fitness_score)
                    active.append(cand)


def run_five_way_ecology_tick(
    species_list: list[SpeciesGenes],
    non_unique_realms: list[NonUniqueRealmEntity],
    world_inputs: WorldInputs,
    bias_mode: str,
    generation: int,
    m0: Module0Adapter,
    rng: random.Random,
) -> list[TrophicLineageEdge]:
    """Execute 5-way physical ecology, organ consolidation, and realm stratification/bleed."""
    edges: list[TrophicLineageEdge] = []

    by_biome: dict[str, list[SpeciesGenes]] = {}
    for sp in species_list:
        if not sp.extinct:
            by_biome.setdefault(sp.home_biome_id, []).append(sp)

    human_host = next(
        (sp for sp in species_list if not sp.extinct and sp.entity_kind == "HUMAN_HOST_ARCHETYPE"),
        None,
    )

    for biome_id, active in by_biome.items():
        fauna = [sp for sp in active if sp.entity_kind == "FAUNA"]
        if not fauna:
            continue

        # Count current predators to maintain realistic ecological ratios (majority neutral/herbivorous)
        predators = [sp for sp in fauna if sp.trophic_level >= 3]
        apex_predators = [sp for sp in fauna if sp.trophic_level >= 4]
        max_predator_share = max(1, int(len(fauna) * 0.35))
        max_apex_share = max(1, int(len(fauna) * 0.12))

        for initiator in fauna:
            if initiator.extinct:
                continue
            pool = [t for t in active if not t.extinct and t.species_id != initiator.species_id]
            if not pool:
                continue

            # Include Human_Host_Archetype only for realistic-mass predator candidates under EARTH_STRICT
            eligible_pool = list(pool)
            if (
                human_host is not None
                and bias_mode == "EARTH_STRICT"
                and (initiator.mass_kg >= 18.0 or initiator.colonial_swarm_flag)
                and initiator.trophic_level >= 3
            ):
                if human_host not in eligible_pool:
                    eligible_pool.append(human_host)

            target = rng.choice(eligible_pool)

            # Choose ecological interaction mode weighted by stats & trophic niche
            if target.entity_kind == "HUMAN_HOST_ARCHETYPE":
                mode = "PREDATION" if initiator.trophic_level >= 3 and rng.random() < 0.65 else "TAMING_SOCIAL"
            elif target.trophic_level < initiator.trophic_level or (
                initiator.trophic_level >= 3 and len(predators) <= max_predator_share
            ):
                roll = rng.random()
                if roll < 0.48:
                    mode = "PREDATION"
                elif roll < 0.68:
                    mode = "MUTUALISM_COEXISTENCE"
                elif roll < 0.84:
                    mode = "PARASITISM_LEECHING"
                else:
                    mode = "TAMING_SOCIAL"
            else:
                roll = rng.random()
                if roll < 0.45:
                    mode = "MUTUALISM_COEXISTENCE"
                elif roll < 0.72:
                    mode = "PARASITISM_LEECHING"
                elif roll < 0.88:
                    mode = "TAMING_SOCIAL"
                else:
                    mode = "PREDATION"

            rule_id = mode if mode in m0.ecological_rules else next(iter(m0.ecological_rules.keys()), mode)
            atk_vec = _build_attack_vector(initiator, target, m0, bias_mode)
            res = m0.evaluate_ecological_interaction(
                rule_id=rule_id,
                init_stats=initiator.stats,
                targ_stats=target.stats,
                atk_vec=atk_vec,
                targ_vuln=target.vulnerability_vector,
                init_purity=initiator.composite_purity,
            )
            success = bool(res["success"])
            purity_delta = ensure_finite(res["purity_delta"], "purity_delta", 0.02)

            if mode == "PREDATION":
                if success:
                    # Mass & energy transfer; promote trophic depth up to Level 4 Apex Predator
                    yield_mult = 1.0 + 0.4 * target.composite_purity
                    gain = clamp(res["energy_delta"] * yield_mult, 0.05, 0.6)
                    initiator.energy_budget = clamp(initiator.energy_budget + gain, 0.1, 3.0)
                    initiator.survival_dna_purity["Predation"] = clamp(
                        initiator.survival_dna_purity.get("Predation", 0.1) + purity_delta,
                        0.0,
                        1.0,
                    )
                    if (
                        initiator.mass_kg >= 18.0
                        and initiator.trophic_level < 3
                        and len(predators) < max_predator_share
                    ):
                        initiator.trophic_level = 3
                        initiator.trophic_role = TROPHIC_ROLES[initiator.trophic_level]
                        predators.append(initiator)

                    # Tier-4 emergence requires sustained predation, body scale,
                    # structural capacity, and a bounded apex share.
                    apex_readiness = (
                        initiator.mass_kg >= 35.0
                        and initiator.stats.get("strength", 0.0) >= 0.38
                        and initiator.survival_dna_purity.get("Predation", 0.0) >= 0.20
                        and initiator.energy_budget >= 0.55
                    )
                    if (
                        initiator.trophic_level == 3
                        and apex_readiness
                        and len(apex_predators) < max_apex_share
                        and rng.random() < 0.24
                    ):
                        initiator.trophic_level = 4
                        initiator.trophic_role = TROPHIC_ROLES[4]
                        apex_predators.append(initiator)

                    if target.entity_kind == "HUMAN_HOST_ARCHETYPE":
                        top_vuln = max(
                            HUMAN_TARGET_VULNERABILITIES,
                            key=lambda ax: target.vulnerability_vector.get(ax, 0.3),
                        )
                        mech = f"ANTI_HUMAN_{top_vuln.upper()}"
                        if mech not in initiator.human_targeted_mechanisms:
                            initiator.human_targeted_mechanisms.append(mech)
                    elif target.population > 12:
                        target.population -= 4

                    # Concurrent Endosymbiosis!
                    absorbed = _attempt_endosymbiosis(initiator, target, m0, rng)
                    if absorbed:
                        edges.append(
                            TrophicLineageEdge(
                                world_id=world_inputs.world_id,
                                generation=generation,
                                interaction_mode="ENDOSYMBIOSIS",
                                initiator_id=initiator.species_id,
                                target_id=target.species_id,
                                outcome="CONCURRENT_ABSORPTION",
                                inherited_node_or_ability=absorbed,
                                purity_delta=round(purity_delta * 0.8, 6),
                            )
                        )
                    edges.append(
                        TrophicLineageEdge(
                            world_id=world_inputs.world_id,
                            generation=generation,
                            interaction_mode="PREDATION",
                            initiator_id=initiator.species_id,
                            target_id=target.species_id,
                            outcome="SUCCESS",
                            inherited_node_or_ability="BIOMASS_TRANSFER",
                            purity_delta=round(purity_delta, 6),
                        )
                    )
                else:
                    target.survival_dna_purity["Evasion"] = clamp(
                        target.survival_dna_purity.get("Evasion", 0.1) + purity_delta,
                        0.0,
                        1.0,
                    )
                    edges.append(
                        TrophicLineageEdge(
                            world_id=world_inputs.world_id,
                            generation=generation,
                            interaction_mode="PREDATION",
                            initiator_id=initiator.species_id,
                            target_id=target.species_id,
                            outcome="EVADED",
                            inherited_node_or_ability="NONE",
                            purity_delta=round(purity_delta, 6),
                        )
                    )

            elif mode == "MUTUALISM_COEXISTENCE":
                boost = 0.08 if success else 0.03
                initiator.energy_budget = clamp(initiator.energy_budget + boost, 0.1, 3.0)
                target.energy_budget = clamp(target.energy_budget + boost, 0.1, 3.0)
                initiator.survival_dna_purity["Social_Mutual"] = clamp(
                    initiator.survival_dna_purity.get("Social_Mutual", 0.1) + purity_delta,
                    0.0,
                    1.0,
                )
                target.survival_dna_purity["Social_Mutual"] = clamp(
                    target.survival_dna_purity.get("Social_Mutual", 0.1) + purity_delta * 0.75,
                    0.0,
                    1.0,
                )
                if success:
                    absorbed = _attempt_endosymbiosis(initiator, target, m0, rng)
                    if absorbed:
                        edges.append(
                            TrophicLineageEdge(
                                world_id=world_inputs.world_id,
                                generation=generation,
                                interaction_mode="ENDOSYMBIOSIS",
                                initiator_id=initiator.species_id,
                                target_id=target.species_id,
                                outcome="MUTUALISTIC_INTEGRATION",
                                inherited_node_or_ability=absorbed,
                                purity_delta=round(purity_delta * 0.65, 6),
                            )
                        )
                edges.append(
                    TrophicLineageEdge(
                        world_id=world_inputs.world_id,
                        generation=generation,
                        interaction_mode="MUTUALISM_COEXISTENCE",
                        initiator_id=initiator.species_id,
                        target_id=target.species_id,
                        outcome="SYMBIOTIC_PAIR" if success else "TOLERANT",
                        inherited_node_or_ability="COHESION_BOND",
                        purity_delta=round(purity_delta, 6),
                    )
                )

            elif mode == "PARASITISM_LEECHING":
                if success:
                    siphon = 0.09
                    initiator.energy_budget = clamp(initiator.energy_budget + siphon, 0.1, 3.0)
                    target.energy_budget = clamp(target.energy_budget - siphon * 0.5, 0.08, 3.0)
                    if initiator.mass_kg < 12.0:
                        initiator.colonial_swarm_flag = True
                        initiator.reserved_behavior_hooks["swarm_protocol"] = "COLONIAL_SWARM"
                    if initiator.trophic_level < 3 and len(predators) < max_predator_share:
                        initiator.trophic_level = 3
                        initiator.trophic_role = TROPHIC_ROLES[3]
                        predators.append(initiator)
                edges.append(
                    TrophicLineageEdge(
                        world_id=world_inputs.world_id,
                        generation=generation,
                        interaction_mode="PARASITISM_LEECHING",
                        initiator_id=initiator.species_id,
                        target_id=target.species_id,
                        outcome="SIPHONED" if success else "RESISTED",
                        inherited_node_or_ability="COLONIAL_SWARM" if initiator.colonial_swarm_flag else "ENERGY_LEECH",
                        purity_delta=round(purity_delta * 0.5, 6),
                    )
                )

            elif mode == "TAMING_SOCIAL":
                social_score = 0.55 * initiator.stats.get("charisma_social", 0.2) + 0.45 * initiator.stats.get("intelligence", 0.2)
                tamed = success and social_score >= 0.28
                if tamed:
                    initiator.tameable_flag = True
                    target.tameable_flag = True
                    initiator.survival_dna_purity["Social_Mutual"] = clamp(
                        initiator.survival_dna_purity.get("Social_Mutual", 0.1) + purity_delta * 1.1,
                        0.0,
                        1.0,
                    )
                    initiator.reserved_relation_hooks["pack_hierarchy"] = "COOPERATIVE_PACK"
                    absorbed = _attempt_endosymbiosis(initiator, target, m0, rng)
                    if absorbed:
                        edges.append(
                            TrophicLineageEdge(
                                world_id=world_inputs.world_id,
                                generation=generation,
                                interaction_mode="ENDOSYMBIOSIS",
                                initiator_id=initiator.species_id,
                                target_id=target.species_id,
                                outcome="SOCIAL_INTEGRATION",
                                inherited_node_or_ability=absorbed,
                                purity_delta=round(purity_delta * 0.6, 6),
                            )
                        )
                edges.append(
                    TrophicLineageEdge(
                        world_id=world_inputs.world_id,
                        generation=generation,
                        interaction_mode="TAMING_SOCIAL",
                        initiator_id=initiator.species_id,
                        target_id=target.species_id,
                        outcome="PACK_BONDED" if tamed else "UNBONDED",
                        inherited_node_or_ability="COOPERATIVE_PACK" if tamed else "NONE",
                        purity_delta=round(purity_delta, 6),
                    )
                )

        # Ensure organ consolidation holds across all biome fauna
        for sp in fauna:
            consolidate_organs(sp, m0)
            _update_composite_purity(sp)

    # Enforce refugia floor if viable biomes thinned out
    _enforce_refugia_floor(species_list, world_inputs)

    # Realm Stratification: Intra-level feeding/endosymbiosis + Cross-level whispers + Realm->Physical bleed
    realms_by_layer: dict[str, list[NonUniqueRealmEntity]] = {layer: [] for layer in REALM_LAYERS}
    for ent in non_unique_realms:
        realms_by_layer.setdefault(ent.realm_level, []).append(ent)

    for layer_name, ents in realms_by_layer.items():
        if len(ents) >= 2:
            a, b = rng.sample(ents, 2)
            a.purity_score = clamp(a.purity_score + 0.04, 0.0, 1.0)
            a.energy = clamp(a.energy + 0.06, 0.1, 4.0)
            if a.purity_score >= 0.45:
                a.complexity_tier = max(a.complexity_tier, 2)
            if a.purity_score >= 0.72:
                a.complexity_tier = max(a.complexity_tier, 3)

        spec = world_inputs.realm_layers.get(layer_name)
        cross_bleed = spec.cross_level_bleed if spec else 0.05
        if ents and rng.random() < cross_bleed:
            other_layers = [l for l in REALM_LAYERS if l != layer_name and realms_by_layer.get(l)]
            if other_layers:
                donor_layer = rng.choice(other_layers)
                donor = rng.choice(realms_by_layer[donor_layer])
                recipient = rng.choice(ents)
                tag = f"WHISPER_{donor_layer}_{donor.primary_primitive_id}"
                if tag not in recipient.whisper_memory_tags:
                    recipient.whisper_memory_tags.append(tag)

        # Very rare Realm -> Physical Bleed (never touching Unique_Realm_Entities with physical_coupling=0.0)
        coupling = spec.coupling_to_physical if spec else 0.02
        if ents:
            realm_donor = rng.choice(ents)
            for sp in species_list:
                if sp.extinct or sp.entity_kind == "HUMAN_HOST_ARCHETYPE":
                    continue
                bleed_prob = clamp(coupling * sp.stats.get("realm_resonance", 0.15) * realm_donor.bleed_affinity, 0.0, 0.18)
                if rng.random() < bleed_prob:
                    sp.survival_dna_purity["Realm"] = clamp(
                        sp.survival_dna_purity.get("Realm", 0.08) + 0.05,
                        0.0,
                        1.0,
                    )
                    trait_tag = f"BLEED_{layer_name}_{realm_donor.primary_primitive_id}"
                    if trait_tag not in sp.realm_bleed_traits:
                        sp.realm_bleed_traits.append(trait_tag)
                    _update_composite_purity(sp)
                    edges.append(
                        TrophicLineageEdge(
                            world_id=world_inputs.world_id,
                            generation=generation,
                            interaction_mode="REALM_BLEED",
                            initiator_id=realm_donor.entity_id,
                            target_id=sp.species_id,
                            outcome="MUTATED_TRAIT",
                            inherited_node_or_ability=trait_tag,
                            purity_delta=0.05,
                        )
                    )
                    break

    return edges
