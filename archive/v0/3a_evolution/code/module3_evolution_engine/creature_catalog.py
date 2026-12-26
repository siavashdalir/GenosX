"""Procedural world/realm creature catalogues and player-facing endosymbiosis contracts.

This layer generates biological/gameplay specifications only. It deliberately
avoids creature names, narrative lore, meshes, skeleton assets, or final rig data.
"""

from __future__ import annotations

import hashlib
import random
from typing import Any

from module3_evolution_engine.constants import REALM_LAYERS
from module3_evolution_engine.guards import clamp, safe_div
from module3_evolution_engine.m0_adapter import Module0Adapter
from module3_evolution_engine.models import SpeciesGenes, WorldInputs


BODY_PLANS = (
    "AXIAL_SEGMENTED",
    "RADIAL_MODULAR",
    "BILATERAL_STREAMLINED",
    "LATTICE_SUPPORTED",
    "COLONIAL_POLYUNIT",
    "FLOATING_CHAMBERED",
    "LOW_PROFILE_CRAWLER",
    "MULTI_AXIS_ARTICULATED",
    "FLUID_COHESIVE_MASS",
)

SUPPORT_SYSTEMS = (
    "HYDROSTATIC",
    "EXOSUPPORT",
    "ENDOSUPPORT",
    "CRYSTALLINE_LATTICE",
    "TURGID_MODULAR",
    "PRESSURE_MEMBRANE",
)

SENSORY_SYSTEMS = (
    "CHEMICAL_GRADIENT_ARRAY",
    "VIBRATION_ARRAY",
    "ELECTRORECEPTIVE_ARRAY",
    "THERMAL_FIELD_ARRAY",
    "PHOTONIC_ARRAY",
    "PRESSURE_FIELD_ARRAY",
    "MULTI_MODAL_ARRAY",
)

FUNCTIONAL_SYSTEMS = (
    "SENSORY_ARRAY",
    "PROPULSION_SYSTEM",
    "STRUCTURAL_SUPPORT",
    "RESOURCE_PROCESSOR",
    "DEFENSIVE_SURFACE",
    "SIGNALING_SYSTEM",
    "METABOLIC_CONVERTER",
    "REGENERATIVE_MATRIX",
)

ABILITY_DOMAINS = (
    "MOBILITY",
    "SENSING",
    "STRUCTURAL_SUPPORT",
    "ENERGY_TRANSFER",
    "CHEMICAL_PROCESSING",
    "DEFENSE",
    "SIGNALING",
    "ENVIRONMENTAL_ADAPTATION",
)

AUTONOMOUS_FUNCTIONS = (
    "ECOLOGICAL_SURVEY",
    "RESOURCE_PROSPECTING",
    "HABITAT_MAINTENANCE",
    "CHEMICAL_RECYCLING",
    "TERRITORY_MONITORING",
    "NEST_OR_REFUGE_ENGINEERING",
    "THREAT_DETERRENCE",
    "BIOME_SIGNALING",
)

REALM_FUNCTIONS = (
    "REALM_FIELD_SENSING",
    "BOUNDARY_STABILIZATION",
    "PHASE_RESONANCE",
    "INFORMATION_ECHO",
    "ENERGY_DISSIPATION",
    "POCKET_GUARDING",
    "CROSS_LAYER_ATTUNEMENT",
    "LOCAL_REALM_SHAPING",
)


def _token(value: str, length: int = 12) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:length].upper()


def _bounded_stat(value: float) -> float:
    return round(clamp(float(value), 0.02, 0.98), 6)


def _select_biome(world_inputs: WorldInputs, rng: random.Random) -> Any:
    viable = [b for b in world_inputs.biomes.values() if b.viable_backbones]
    weights = [max(0.05, b.stability_index * max(0.05, b.energy_ceiling)) for b in viable]
    return rng.choices(viable, weights=weights, k=1)[0]


def _locomotion_candidates(biome: Any, chem: Any, gravity_g: float) -> tuple[str, ...]:
    candidates = ["TERRESTRIAL_ARTICULATED", "BURROWING", "AQUATIC_SWIMMER", "AMPHIBIOUS"]
    if chem.joint_rigidity_index < 0.32 or chem.cohesion_mode in {"FLUID", "COHESIVE", "GEL"}:
        candidates.extend(["FLUID_COHESIVE", "AQUATIC_SWIMMER"])
    if biome.wind_shear > 0.45 or biome.pressure_atm < 0.5:
        candidates.append("AEROSTATIC_DRIFTER")
    if biome.relief_archetype and any(x in biome.relief_archetype.upper() for x in ("CAVE", "ROCK", "RIDGE", "CRYSTAL")):
        candidates.append("BURROWING")
    if gravity_g < 0.75:
        candidates.extend(["AEROSTATIC_DRIFTER", "FLUID_COHESIVE"])
    return tuple(dict.fromkeys(candidates))


def _derive_functional_systems(stats: dict[str, float], locomotion: str, rng: random.Random) -> list[str]:
    ranked = [
        ("SENSORY_ARRAY", stats.get("perception", 0.3) + stats.get("intelligence", 0.2) * 0.35),
        ("PROPULSION_SYSTEM", stats.get("locomotion_speed", 0.2) + stats.get("neuromuscular_coordination", 0.2) * 0.3),
        ("STRUCTURAL_SUPPORT", stats.get("strength", 0.2) + stats.get("structural_integrity", 0.2) * 0.4),
        ("RESOURCE_PROCESSOR", stats.get("metabolic_surplus", 0.2) + stats.get("metabolic_rate", 0.2) * 0.2),
        ("DEFENSIVE_SURFACE", stats.get("evasion", 0.2) + stats.get("structural_integrity", 0.2) * 0.25),
        ("SIGNALING_SYSTEM", stats.get("charisma_social", 0.2) + stats.get("realm_resonance", 0.2) * 0.15),
        ("METABOLIC_CONVERTER", stats.get("metabolic_rate", 0.2) + stats.get("metabolic_surplus", 0.2) * 0.4),
        ("REGENERATIVE_MATRIX", stats.get("survival_dna_purity", 0.2) if "survival_dna_purity" in stats else stats.get("stamina", 0.2)),
    ]
    ranked.sort(key=lambda item: item[1], reverse=True)
    count = 3 + int(rng.random() < 0.5) + int(rng.random() < 0.25)
    chosen = [name for name, _ in ranked[:count]]
    if locomotion in {"TERRESTRIAL_ARTICULATED", "BURROWING", "AMPHIBIOUS"} and "PROPULSION_SYSTEM" not in chosen:
        chosen[-1] = "PROPULSION_SYSTEM"
    return list(dict.fromkeys(chosen))


def _build_morphology(
    creature_id: str,
    tier: int,
    mass_kg: float,
    locomotion: str,
    stats: dict[str, float],
    rng: random.Random,
) -> dict[str, Any]:
    body_plan = rng.choice(BODY_PLANS)
    support_system = rng.choice(SUPPORT_SYSTEMS)
    appendage_count = rng.choice((0, 2, 4, 6, 8, 10))
    if locomotion == "SESSILE_ANCHOR":
        appendage_count = rng.choice((0, 2, 4))
    joint_count = 0 if appendage_count == 0 else max(2, appendage_count * rng.randint(1, 3))
    dof_estimate = 0 if joint_count == 0 else int(joint_count * rng.choice((1, 2, 3)))
    return {
        "blueprint_id": f"MB_{_token(creature_id + ':morph', 10)}",
        "body_plan_id": body_plan,
        "symmetry_hint": body_plan.split("_")[0],
        "support_system": support_system,
        "locomotion_mode": locomotion,
        "appendage_count": appendage_count,
        "joint_count_estimate": joint_count,
        "degrees_of_freedom_estimate": dof_estimate,
        "sensory_system": rng.choice(SENSORY_SYSTEMS),
        "functional_systems": _derive_functional_systems(stats, locomotion, rng),
        "mass_distribution": {
            "central_mass_fraction": round(clamp(0.38 + 0.25 * rng.random(), 0.25, 0.75), 4),
            "appendage_mass_fraction": round(clamp(0.08 + 0.18 * rng.random(), 0.04, 0.32), 4),
        },
        "kinematic_hints": {
            "gait_frequency_hz_estimate": round(0.15 + stats.get("locomotion_speed", 0.3) * 2.8, 4),
            "joint_flexibility_index": round(clamp(1.0 - stats.get("structural_integrity", 0.5) * 0.45, 0.1, 1.0), 4),
            "coordination_index": round(stats.get("neuromuscular_coordination", 0.3), 4),
            "rigging_readiness": "BIOLOGICAL_BLUEPRINT_ONLY",
        },
        "tier": tier,
        "mass_kg": round(mass_kg, 6),
    }


def generate_world_creatures(
    world_inputs: WorldInputs,
    evolved_species: list[SpeciesGenes],
    m0: Module0Adapter,
    rng: random.Random,
    lower_min: int = 350,
    lower_max: int = 500,
    apex_min: int = 15,
    apex_max: int = 20,
) -> list[dict[str, Any]]:
    """Generate distinct physical-world creature designs rooted in evolved lineages."""
    viable_biomes = [b for b in world_inputs.biomes.values() if b.viable_backbones]
    if world_inputs.world_viability == "STERILE_WORLD" or not viable_biomes:
        return []

    lower_count = rng.randint(lower_min, lower_max)
    apex_count = rng.randint(apex_min, apex_max)
    active_fauna = [
        sp for sp in evolved_species
        if not sp.extinct and sp.entity_kind == "FAUNA"
    ]
    primitive_ids = list(m0.physical_primitives) or ["KINETIC_STRIKE"]
    creatures: list[dict[str, Any]] = []

    def generate_one(index: int, tier: int, is_apex: bool) -> dict[str, Any]:
        biome = _select_biome(world_inputs, rng)
        backbone = rng.choice(list(biome.viable_backbones))
        ancestors = [sp for sp in active_fauna if sp.home_biome_id == biome.biome_id]
        if not ancestors:
            ancestors = active_fauna
        ancestor = rng.choice(ancestors) if ancestors else None
        chem = backbone.physical_chemistry_vector
        noise = lambda: rng.uniform(-0.12, 0.12)
        if ancestor:
            stats = {k: _bounded_stat(v + noise()) for k, v in ancestor.stats.items()}
            source_lineage = ancestor.species_id
        else:
            stats = {
                "strength": _bounded_stat(0.32 + chem.structural_tensile * 0.4 + noise()),
                "evasion": _bounded_stat(0.30 + chem.bond_flexibility * 0.3 + noise()),
                "stamina": _bounded_stat(0.30 + chem.metabolic_rate * 0.3 + noise()),
                "perception": _bounded_stat(0.28 + chem.em_sensing_index * 0.45 + noise()),
                "intelligence": _bounded_stat(0.12 + chem.nerve_signal_velocity_m_s / 240.0 + noise()),
                "charisma_social": _bounded_stat(0.18 + noise()),
                "locomotion_speed": _bounded_stat(0.24 + chem.bond_flexibility * 0.45 + noise()),
                "neuromuscular_coordination": _bounded_stat(0.2 + chem.nerve_signal_velocity_m_s / 260.0 + noise()),
                "metabolic_surplus": _bounded_stat(0.25 + chem.metabolic_rate * 0.25 + noise()),
                "structural_integrity": _bounded_stat(0.3 + chem.structural_tensile * 0.5 + noise()),
                "realm_resonance": _bounded_stat(0.1 + chem.em_sensing_index * 0.3 + noise()),
            }
            source_lineage = f"MODULE2_BACKBONE_R{backbone.rank}_{backbone.polymer_id}"

        if is_apex:
            for k, boost in (("strength", 0.18), ("stamina", 0.10), ("perception", 0.08), ("reaction_time", 0.08)):
                stats[k] = _bounded_stat(stats.get(k, 0.35) + boost + rng.uniform(0.0, 0.05))
            tier = 4
        locomotion = rng.choice(_locomotion_candidates(biome, chem, world_inputs.gravity_g))
        density = max(0.05, chem.mass_density_g_cm3)
        mass_scale = {1: 0.15, 2: 0.55, 3: 1.5, 4: 5.0}[tier]
        mass_kg = clamp(density * mass_scale * rng.uniform(0.8, 24.0 if is_apex else 8.0), 0.08, 12000.0)
        creature_id = f"WC_{world_inputs.world_id}_{index + 1:04d}_{_token(world_inputs.world_id + ':' + str(index) + ':' + backbone.polymer_id, 8)}"
        morphology = _build_morphology(creature_id, tier, mass_kg, locomotion, stats, rng)
        ability_count = 1 + int(tier >= 2 and rng.random() < 0.55) + int(tier >= 3 and rng.random() < 0.35)
        chosen_primitives = rng.sample(primitive_ids, k=min(ability_count, len(primitive_ids)))
        abilities: list[dict[str, Any]] = []
        for ab_idx, primitive_id in enumerate(chosen_primitives):
            focus_stat = "strength" if tier >= 3 else "evasion"
            if ab_idx == 1:
                focus_stat = "perception"
            activation = m0.evaluate_physical_primitive(
                primitive_id=primitive_id,
                mass_kg=mass_kg,
                stat_value=stats.get(focus_stat, 0.35),
                active_realm_level=backbone.solvent_state_primitive_id,
            )
            abilities.append(
                {
                    "ability_id": f"WAB_{_token(creature_id + ':' + primitive_id, 12)}",
                    "ability_domain": rng.choice(ABILITY_DOMAINS),
                    "primitive_id": primitive_id,
                    "activation_stat": focus_stat,
                    "magnitude": round(activation["magnitude"], 6),
                    "energy_cost": round(activation["energy_cost"], 6),
                    "cooldown_ticks": round(activation["cooldown_ticks"], 6),
                    "backlash": round(activation["backlash"], 6),
                    "trigger_class": rng.choice(("CONTEXTUAL", "DEFENSIVE", "LOCOMOTOR", "METABOLIC", "SENSORY")),
                }
            )

        social_score = clamp(
            0.45 * stats.get("charisma_social", 0.2)
            + 0.25 * stats.get("intelligence", 0.2)
            + 0.30 * stats.get("neuromuscular_coordination", 0.2),
            0.0,
            1.0,
        )
        tier_adoption_chance = {1: 0.62, 2: 0.50, 3: 0.32, 4: 0.0}[tier]
        adoptable = (not is_apex) and (rng.random() < tier_adoption_chance * (0.65 + 0.7 * social_score))
        encounter_rate = {1: 0.48, 2: 0.21, 3: 0.065, 4: 0.006}[tier]
        encounter_rate *= clamp(0.7 + biome.stability_index * 0.5, 0.35, 1.15)
        if tier == 1:
            rarity = "COMMON"
        elif tier == 2:
            rarity = "UNCOMMON"
        elif tier == 3:
            rarity = "RARE"
        else:
            rarity = "APEX_MYTHIC"
        function_domains = morphology["functional_systems"]
        autonomous_functions = [
            fn for fn, required in zip(
                AUTONOMOUS_FUNCTIONS,
                ("SENSORY_ARRAY", "RESOURCE_PROCESSOR", "REGENERATIVE_MATRIX", "METABOLIC_CONVERTER", "SENSORY_ARRAY", "STRUCTURAL_SUPPORT", "DEFENSIVE_SURFACE", "SIGNALING_SYSTEM"),
            ) if required in function_domains
        ]
        if not autonomous_functions:
            autonomous_functions = ["ECOLOGICAL_SURVEY"]
        pop_est = int(max(1, (10000 / (tier ** 2.1)) * biome.stability_index * rng.uniform(0.55, 1.45)))
        return {
            "world_id": world_inputs.world_id,
            "creature_id": creature_id,
            "source_lineage_id": source_lineage,
            "home_biome_id": biome.biome_id,
            "polymer_id": backbone.polymer_id,
            "solvent_id": backbone.solvent_id,
            "backbone_rank": backbone.rank,
            "creature_category": "WORLD_APEX" if is_apex else "WORLD_LOWER_LEVEL",
            "creature_tier": tier,
            "trophic_role": "APEX_PREDATOR" if is_apex else ("PRIMARY_CONSUMER" if tier == 1 else "SECONDARY_CONSUMER" if tier == 2 else "TERTIARY_CONSUMER"),
            "rarity": rarity,
            "encounter_probability_per_1000": round(encounter_rate * 1000.0, 4),
            "population_estimate": pop_est,
            "mass_kg": round(mass_kg, 6),
            "locomotion_mode": locomotion,
            "stats": stats,
            "morphology_blueprint": morphology,
            "functional_systems": function_domains,
            "ability_blueprints": abilities,
            "adoptable": bool(adoptable),
            "adoption_policy": "PLAYER_BOND_PER_INSTANCE" if adoptable else "NOT_ADOPTABLE_BY_DEFAULT",
            "endosymbiosis_affinity": round(social_score, 6),
            "autonomous_function_domains": autonomous_functions,
            "physical_constraints": {
                "gravity_g": round(world_inputs.gravity_g, 6),
                "temperature_window_K": [round(chem.thermal_tolerance_min_K, 4), round(chem.thermal_tolerance_max_K, 4)],
                "pressure_tolerance_atm": round(max(0.05, biome.pressure_atm * (1.0 + chem.structural_tensile)), 6),
                "solvent_state_primitive_id": backbone.solvent_state_primitive_id,
            },
            "generated_from_seed": world_inputs.seed,
        }

    for idx in range(lower_count):
        tier_roll = rng.random()
        tier = 1 if tier_roll < 0.46 else 2 if tier_roll < 0.82 else 3
        creatures.append(generate_one(idx, tier, False))
    for apex_idx in range(apex_count):
        creatures.append(generate_one(lower_count + apex_idx, 4, True))
    return creatures


def generate_realm_non_unique_creatures(
    world_inputs: WorldInputs,
    m0: Module0Adapter,
    rng: random.Random,
    count_per_pair: int = 50,
) -> list[dict[str, Any]]:
    """Generate repeatable realm-creature types across six realm layers."""
    exotic_ids = list(m0.exotic_primitives) or ["COHESION_MEMORY"]
    result: list[dict[str, Any]] = []
    for idx in range(max(0, int(count_per_pair))):
        layer = REALM_LAYERS[idx % len(REALM_LAYERS)]
        layer_spec = world_inputs.realm_layers.get(layer)
        allowed = list(layer_spec.allowed_exotic_primitive_ids) if layer_spec and layer_spec.allowed_exotic_primitive_ids else exotic_ids
        primitive = allowed[(idx // len(REALM_LAYERS)) % len(allowed)]
        power_tier = 1 if idx < int(count_per_pair * 0.60) else 2 if idx < int(count_per_pair * 0.88) else 3
        variant = _token(f"{world_inputs.world_id}:realm-nonunique:{idx}:{layer}:{primitive}", 12)
        purity = round(clamp(0.24 + power_tier * 0.14 + rng.uniform(0.0, 0.12), 0.0, 0.92), 6)
        energy = round(0.75 + power_tier * 0.35 + rng.uniform(0.0, 0.3), 6)
        activation = m0.evaluate_exotic_activation(
            exotic_id=primitive,
            mass_kg=m0.mass_reference_kg * (0.5 + power_tier * 0.3),
            tier=power_tier,
            purity=purity,
            realm=layer,
            energy=energy,
            preconditions=("LINE_OF_SIGHT",),
        )
        rarity = "COMMON" if power_tier == 1 else "UNCOMMON" if power_tier == 2 else "RARE"
        encounter_weight = round(1.0 / (1.0 + (power_tier ** 2) * 0.8), 6)
        result.append(
            {
                "world_id": world_inputs.world_id,
                "realm_creature_id": f"RNC_{world_inputs.world_id}_{variant}",
                "family_id": f"RNC_FAMILY_{layer}_{primitive}",
                "realm_layer": layer,
                "power_tier": power_tier,
                "power_score": round(clamp(0.18 + power_tier * 0.2 + rng.uniform(0.0, 0.12), 0.0, 0.92), 6),
                "rarity": rarity,
                "encounter_weight": encounter_weight,
                "repeatable": True,
                "one_of_one": False,
                "ability_acquisition_policy": "REPEATABLE_PER_PLAYER_UNLOCK",
                "adoption_eligible": True,
                "ownership_limit_per_type": "UNLIMITED",
                "primary_exotic_primitive_id": primitive,
                "ability_blueprint": {
                    "ability_id": f"RAB_{variant}",
                    "ability_domain": "REALM_NON_UNIQUE",
                    "primitive_id": primitive,
                    "magnitude": round(activation["magnitude"], 6),
                    "energy_cost": round(activation["energy_cost"], 6),
                    "cooldown_ticks": round(activation["cooldown_ticks"], 6),
                    "backlash": round(activation["backlash"], 6),
                    "preconditions": ["LINE_OF_SIGHT"],
                },
                "realm_constraints": {
                    "coupling_to_physical": round(layer_spec.coupling_to_physical if layer_spec else 0.0, 6),
                    "cross_level_bleed": round(layer_spec.cross_level_bleed if layer_spec else 0.0, 6),
                    "energy_leak_budget": round(layer_spec.energy_leak_budget if layer_spec else 0.0, 6),
                },
            }
        )
    return result


def build_endosymbiosis_profiles(
    world_id: str,
    world_creatures: list[dict[str, Any]],
    realm_non_unique_creatures: list[dict[str, Any]],
    unique_realm_entities: list[Any],
) -> list[dict[str, Any]]:
    """Derive active, passive, and autonomous expression from generated creatures."""
    profiles: list[dict[str, Any]] = []
    for creature in world_creatures:
        if not creature.get("adoptable"):
            continue
        abilities = creature.get("ability_blueprints", [])
        functions = creature.get("functional_systems", [])
        stat = creature.get("stats", {})
        active_count = max(1, min(2, len(abilities)))
        active = [
            {
                "source_ability_id": ab["ability_id"],
                "primitive_id": ab["primitive_id"],
                "expression": "PLAYER_TRIGGERED_ACTIVE",
                "energy_cost_multiplier": round(1.0 + max(0.0, ab["backlash"]), 4),
                "cooldown_source": "CREATURE_ABILITY_BLUEPRINT",
            }
            for ab in abilities[:active_count]
        ]
        passive = []
        if "SENSORY_ARRAY" in functions:
            passive.append({"domain": "PERCEPTION_SUPPORT", "expression": "CONTINUOUS_PASSIVE", "magnitude_source": "SENSORY_ARRAY"})
        if "STRUCTURAL_SUPPORT" in functions:
            passive.append({"domain": "STRUCTURAL_RESILIENCE", "expression": "CONDITIONAL_PASSIVE", "magnitude_source": "SUPPORT_SYSTEM"})
        if "METABOLIC_CONVERTER" in functions:
            passive.append({"domain": "METABOLIC_EFFICIENCY", "expression": "CONDITIONAL_PASSIVE", "magnitude_source": "METABOLIC_CONVERTER"})
        if "SIGNALING_SYSTEM" in functions:
            passive.append({"domain": "SIGNAL_LINK", "expression": "CONTEXTUAL_PASSIVE", "magnitude_source": "SIGNALING_SYSTEM"})
        autonomous = creature.get("autonomous_function_domains", [])[:3]
        profiles.append(
            {
                "world_id": world_id,
                "creature_id": creature["creature_id"],
                "creature_category": "WORLD_COMPANION",
                "bond_type": "PHYSICAL_ENDOSYMBIOSIS",
                "player_species_category": "PHYSICAL_WORLD_SPECIES",
                "realm_player_species": False,
                "compatibility": {
                    "polymer_id": creature["polymer_id"],
                    "solvent_id": creature["solvent_id"],
                    "temperature_window_K": creature["physical_constraints"]["temperature_window_K"],
                    "pressure_tolerance_atm": creature["physical_constraints"]["pressure_tolerance_atm"],
                    "symbiosis_affinity": creature["endosymbiosis_affinity"],
                    "host_species_validation_required": True,
                },
                "active_player_expression": active,
                "passive_player_expression": passive,
                "autonomous_companion_expression": {
                    "enabled": True,
                    "function_domains": autonomous,
                    "offline_simulation": "BOUNDED_TICK_SIMULATION",
                    "max_offline_ticks_per_cycle": 24,
                    "resource_cost_per_tick": round(0.02 + 0.06 * (1.0 - stat.get("stamina", 0.4)), 6),
                    "risk_model": "HABITAT_AND_TIER_DEPENDENT",
                },
                "integration_constraints": {
                    "requires_bond_establishment": True,
                    "requires_host_compatibility_check": True,
                    "ability_transfer_is_not_unconditional": True,
                    "cooldown_and_backlash_preserved": True,
                },
            }
        )

    for creature in realm_non_unique_creatures:
        profiles.append(
            {
                "world_id": world_id,
                "creature_id": creature["realm_creature_id"],
                "creature_category": "REALM_NON_UNIQUE_COMPANION",
                "bond_type": "REALM_RESONANT_ENDOSYMBIOSIS",
                "player_species_category": "PHYSICAL_WORLD_SPECIES",
                "realm_player_species": False,
                "compatibility": {"realm_layer": creature["realm_layer"], "host_species_validation_required": True},
                "active_player_expression": [
                    {"source_ability_id": creature["ability_blueprint"]["ability_id"], "expression": "PLAYER_TRIGGERED_ACTIVE", "magnitude_source": "REALM_ABILITY"}
                ],
                "passive_player_expression": [
                    {"domain": "REALM_ATTUNEMENT", "expression": "CONDITIONAL_PASSIVE", "magnitude_source": "REALM_RESONANCE"}
                ],
                "autonomous_companion_expression": {
                    "enabled": True,
                    "function_domains": ["REALM_FIELD_SENSING", "POCKET_GUARDING"],
                    "offline_simulation": "BOUNDED_REALM_TICK_SIMULATION",
                    "max_offline_ticks_per_cycle": 12,
                },
                "acquisition_policy": creature["ability_acquisition_policy"],
            }
        )

    for unique in unique_realm_entities:
        ability_id = f"AB_UNQ_{unique.unique_id}"
        profiles.append(
            {
                "world_id": world_id,
                "creature_id": unique.unique_id,
                "creature_category": "REALM_UNIQUE_COMPANION",
                "bond_type": "SINGLETON_REALM_SYMBIOSIS",
                "player_species_category": "PHYSICAL_WORLD_SPECIES",
                "realm_player_species": False,
                "compatibility": {"realm_layer": unique.realm_level, "host_species_validation_required": True},
                "active_player_expression": [
                    {"source_ability_id": ability_id, "expression": "PLAYER_TRIGGERED_ACTIVE", "magnitude_source": "UNIQUE_REALM_ABILITY"}
                ],
                "passive_player_expression": [
                    {"domain": "UNIQUE_REALM_RESONANCE", "expression": "CONDITIONAL_PASSIVE", "magnitude_source": "UNIQUE_CREATURE_POWER"}
                ],
                "autonomous_companion_expression": {
                    "enabled": True,
                    "function_domains": ["POCKET_GUARDING", "CROSS_LAYER_ATTUNEMENT"],
                    "offline_simulation": "BOUNDED_REALM_TICK_SIMULATION",
                    "max_offline_ticks_per_cycle": 12,
                },
                "ownership_policy": unique.adoption_policy,
                "single_owner_lock": True,
                "ability_signature": unique.ability_signature,
            }
        )
    return profiles
