"""Sections 3.0 & 3.1: Sterile Gate, Multi-Backbone Protocells, Flora/Mineral Anchors, Realm & Human Host Seeders."""

from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass
from typing import Any

from module3_evolution_engine.constants import (
    DEFAULT_INITIAL_POP_PER_BACKBONE,
    REALM_LAYERS,
    REALM_MINI_BIOME_ARCHETYPES,
    TROPHIC_ROLES,
    UNIVERSAL_FUNCTIONAL_NODES,
)
from module3_evolution_engine.guards import clamp, ensure_finite, freeze_emergent_params, safe_div
from module3_evolution_engine.m0_adapter import Module0Adapter
from module3_evolution_engine.models import (
    BiomeContext,
    ConsolidatedOrganNode,
    NonUniqueRealmEntity,
    SpeciesGenes,
    UniqueRealmEntity,
    UniqueSolventRow,
    ViableBackbone,
    WorldInputs,
)


def _deterministic_token(seed_text: str, length: int = 8) -> str:
    return hashlib.sha256(seed_text.encode("utf-8")).hexdigest()[:length].upper()


@dataclass
class SeededWorldState:
    """Initial populations emitted by seeder."""

    is_world_sterile: bool
    species: list[SpeciesGenes]
    non_unique_realm_entities: list[NonUniqueRealmEntity]
    unique_realm_entities: list[UniqueRealmEntity]


def _init_purity_dict(axes: tuple[str, ...], base: float = 0.08) -> dict[str, float]:
    return {ax: base for ax in axes}


def _init_vulnerability_vector(
    axes: tuple[str, ...],
    rng: random.Random,
    chem: Any,
    baseline_bias: float = 0.35,
) -> dict[str, float]:
    vec: dict[str, float] = {}
    for ax in axes:
        jitter = rng.uniform(-0.08, 0.12)
        if "thermal" in ax.lower():
            span = max(10.0, chem.thermal_tolerance_max_K - chem.thermal_tolerance_min_K)
            val = clamp(1.0 - span / 250.0 + jitter, 0.1, 0.9)
        else:
            val = clamp(baseline_bias + jitter, 0.1, 0.9)
        vec[ax] = val
    return vec


def _build_stats_from_chemistry(
    m0: Module0Adapter,
    backbone: ViableBackbone,
    biome: BiomeContext,
    gravity_g: float,
    trophic_level: int,
    entity_kind: str,
    rng: random.Random,
) -> dict[str, float]:
    chem = backbone.physical_chemistry_vector
    signal_norm = clamp(safe_div(chem.nerve_signal_velocity_m_s, 100.0), 0.05, 1.0)
    gravity_penalty = clamp(1.0 / (0.65 + 0.35 * gravity_g), 0.35, 1.25)

    base: dict[str, float] = {
        "locomotion_speed": 0.0 if entity_kind != "FAUNA" else clamp((0.35 * chem.bond_flexibility + 0.35 * (1.0 - chem.joint_rigidity_index)) * gravity_penalty, 0.08, 0.9),
        "reaction_time": 0.04 if entity_kind != "FAUNA" else clamp(0.25 + 0.45 * signal_norm, 0.1, 0.95),
        "neuromuscular_coordination": 0.05 if entity_kind != "FAUNA" else clamp(0.2 + 0.35 * chem.bond_flexibility + 0.2 * signal_norm, 0.08, 0.9),
        "realm_resonance": clamp(0.15 + 0.4 * chem.em_sensing_index + (0.35 if entity_kind in ("MINERAL_RESONANT", "SOLVENT_ANOMALY") else 0.0), 0.05, 0.95),
        "charisma_social": clamp(0.12 + 0.15 * trophic_level + rng.uniform(0.0, 0.12), 0.05, 0.85),
        "deception": clamp(0.1 + 0.25 * chem.em_shielding_index + rng.uniform(0.0, 0.15), 0.05, 0.85),
        "tech_potential": clamp(0.04 + (0.06 * (trophic_level - 1)) + 0.08 * signal_norm, 0.02, 0.45),
        "strength": clamp((0.25 + 0.4 * chem.structural_tensile) * (0.7 + 0.2 * trophic_level), 0.1, 0.95),
        "evasion": 0.02 if entity_kind != "FAUNA" else clamp(0.22 + 0.35 * chem.bond_flexibility - 0.1 * chem.metabolic_drag_coeff, 0.08, 0.9),
        "stamina": clamp(0.3 + 0.35 * chem.viability_score if hasattr(chem, "viability_score") else 0.35 + 0.25 * (1.0 - chem.metabolic_drag_coeff), 0.15, 0.95),
        "perception": clamp(0.18 + 0.4 * chem.em_sensing_index + 0.15 * signal_norm, 0.08, 0.9),
        "intelligence": clamp(0.06 + 0.08 * (trophic_level - 1) + 0.1 * signal_norm, 0.03, 0.55),
        "membrane_permeability": clamp(0.25 + 0.45 * chem.bond_flexibility, 0.1, 0.95),
        "metabolic_rate": clamp(chem.metabolic_rate, 0.1, 1.0),
        "metabolic_surplus": clamp(0.35 * backbone.cycle_modulated_score * biome.energy_ceiling, 0.08, 0.95),
        "structural_integrity": clamp(0.25 + 0.55 * chem.structural_tensile, 0.12, 0.95),
        "thermal_tolerance": clamp(safe_div(chem.thermal_tolerance_max_K - chem.thermal_tolerance_min_K, 200.0), 0.1, 0.95),
        "pressure_tolerance": clamp(0.25 + 0.45 * chem.structural_tensile, 0.1, 0.95),
        "sensory_acuity": clamp(0.2 + 0.35 * chem.conductivity + 0.25 * chem.em_sensing_index, 0.08, 0.95),
    }

    for stat_id in m0.stats:
        if stat_id not in base:
            base[stat_id] = clamp(0.25 + rng.uniform(-0.08, 0.12), 0.05, 0.85)
    return base


def _seed_initial_organs(
    species_id: str,
    entity_kind: str,
    backbone: ViableBackbone,
    m0: Module0Adapter,
) -> list[ConsolidatedOrganNode]:
    ufn_keys = list(m0.universal_functional_nodes.keys()) or list(UNIVERSAL_FUNCTIONAL_NODES)
    core_cat = ufn_keys[0] if len(ufn_keys) > 0 else "CORE_REACTOR"
    armor_cat = ufn_keys[1] if len(ufn_keys) > 1 else "SCAFFOLD_ARMOR"
    prop_cat = ufn_keys[2] if len(ufn_keys) > 2 else "PROPULSOR"
    harv_cat = ufn_keys[3] if len(ufn_keys) > 3 else "HARVESTER"

    organs = [
        ConsolidatedOrganNode(
            organ_id=f"ORG_{species_id}_CORE",
            source_key=f"METABOLIC_{backbone.polymer_id}",
            functional_category=core_cat,
            power_level=1.0 + 0.25 * backbone.viability_score,
            cluster_count=1,
            impact_score=0.9,
        ),
        ConsolidatedOrganNode(
            organ_id=f"ORG_{species_id}_SCAFFOLD",
            source_key=f"MEMBRANE_{backbone.physical_chemistry_vector.cohesion_mode}",
            functional_category=armor_cat,
            power_level=1.0 + 0.3 * backbone.physical_chemistry_vector.structural_tensile,
            cluster_count=1,
            impact_score=0.75,
        ),
        ConsolidatedOrganNode(
            organ_id=f"ORG_{species_id}_HARVEST",
            source_key=f"SOLVENT_{backbone.solvent_id}",
            functional_category=harv_cat,
            power_level=1.0 + 0.2 * backbone.cycle_modulated_score,
            cluster_count=1,
            impact_score=0.7,
        ),
    ]
    if entity_kind == "FAUNA":
        organs.append(
            ConsolidatedOrganNode(
                organ_id=f"ORG_{species_id}_PROP",
                source_key="MOTILE_APPENDAGE",
                functional_category=prop_cat,
                power_level=1.0 + 0.2 * backbone.physical_chemistry_vector.bond_flexibility,
                cluster_count=1,
                impact_score=0.65,
            )
        )
    return organs


def seed_realm_layers(world_inputs: WorldInputs, m0: Module0Adapter, rng: random.Random) -> list[NonUniqueRealmEntity]:
    """Seed NonUnique_Realm_Entities across all 6 realm_layers (even on sterile worlds)."""
    entities: list[NonUniqueRealmEntity] = []
    exotic_keys = list(m0.exotic_primitives.keys()) or ["COHESION_MEMORY"]

    for layer_name in REALM_LAYERS:
        spec = world_inputs.realm_layers.get(layer_name)
        allowed_exotics = (
            spec.allowed_exotic_primitive_ids
            if spec and spec.allowed_exotic_primitive_ids
            else tuple(exotic_keys)
        )
        pools = spec.common_pools if spec and spec.common_pools else (f"POOL_{layer_name}_A", f"POOL_{layer_name}_B")
        for idx, pool_id in enumerate(pools[:3]):
            prim_id = allowed_exotics[idx % len(allowed_exotics)]
            tok = _deterministic_token(f"{world_inputs.world_id}:{layer_name}:{pool_id}:{idx}", 6)
            entities.append(
                NonUniqueRealmEntity(
                    entity_id=f"RE_{layer_name}_{tok}",
                    world_id=world_inputs.world_id,
                    family_id=f"FAM_{layer_name}_{pool_id}",
                    realm_level=layer_name,
                    purity_score=clamp(0.18 + rng.uniform(0.0, 0.14), 0.05, 0.95),
                    bleed_affinity=clamp(
                        (spec.coupling_to_physical if spec else 0.02) + rng.uniform(0.02, 0.15),
                        0.01,
                        1.0,
                    ),
                    primary_primitive_id=prim_id,
                    energy=1.0 + rng.uniform(0.0, 0.4),
                    complexity_tier=1,
                    emergent_params=freeze_emergent_params(
                        {
                            "cohesion_mode": spec.cohesion_mode if spec else f"{layer_name}_COHESION",
                            "pool_id": pool_id,
                        }
                    ),
                )
            )
    return entities


def _build_mini_biome_spec(row: UniqueSolventRow) -> dict[str, Any]:
    archetype = REALM_MINI_BIOME_ARCHETYPES.get(row.realm_level, "PHASE_LOCKED_RELIC_CHAMBER")
    return {
        "mini_biome_archetype": archetype,
        "habitat_geometry_hint": row.habitat_geometry_hint,
        "pocket_id": row.pocket_id,
        "biome_id": row.biome_id,
        "realm_level": row.realm_level,
        "base_carrier_element": row.base_carrier_element,
        "trace_catalysts": list(row.trace_catalysts),
        "harmonic_freq_hz": row.harmonic_freq_hz,
        "pressure_window_atm": [row.p_min_atm, row.p_max_atm],
        "thermal_window_K": [row.t_min_K, row.t_max_K],
        "isolation_shield_score": row.isolation_shield_score,
        "physical_coupling": 0.0,
    }


def seed_unique_realm_entities(
    world_inputs: WorldInputs,
    m0: Module0Adapter,
    unique_count: int | None = None,
) -> list[UniqueRealmEntity]:
    """Generate one-off realm identities from Module 2 pocket templates.

    ``unique_count=None`` preserves the upstream one-per-template behavior for
    unit tests and single-world exploratory runs. Server batches pass an
    explicit allocation so the global 1,500/2,000 identity target is met.
    """
    rows = list(world_inputs.unique_solvents)
    if not rows:
        return []
    target = len(rows) if unique_count is None else max(0, int(unique_count))
    exotic_keys = list(m0.exotic_primitives.keys()) or ["PHASE_SHIFT_PULSE"]
    uniques: list[UniqueRealmEntity] = []

    for idx in range(target):
        row_index = idx % len(rows)
        row = rows[row_index]
        variant_index = idx // len(rows)
        prim_candidates = list(row.unlocked_exotic_primitives) or exotic_keys
        prim = prim_candidates[(variant_index + idx) % len(prim_candidates)]
        tok = _deterministic_token(
            f"{row.world_id}:{row.solvent_id}:{row.pocket_id}:{row.recipe_hash}:unique:{idx}",
            12,
        )
        power_fraction = int(tok[:4], 16) / 65535.0
        power_score = round(0.72 + 0.28 * power_fraction, 6)
        ability_signature = _deterministic_token(
            f"{tok}:{prim}:{power_score}:{row.realm_level}", 16
        )
        instance_niche_id = f"{row.pocket_id}::CELL_{idx + 1:05d}"
        mini_biome = _build_mini_biome_spec(row)
        mini_biome.update(
            {
                "instance_niche_id": instance_niche_id,
                "unique_variant_index": idx,
                "unique_variant_hash": tok,
                "microhabitat_partition": variant_index,
            }
        )
        uniques.append(
            UniqueRealmEntity(
                unique_id=f"UQ_{world_inputs.world_id}_{tok}",
                world_id=row.world_id,
                solvent_id=row.solvent_id,
                pocket_id=row.pocket_id,
                biome_id=row.biome_id,
                realm_level=row.realm_level,
                recipe_hash=row.recipe_hash,
                primary_exotic_primitive_id=prim,
                physical_coupling=0.0,
                mini_biome_spec=mini_biome,
                instance_niche_id=instance_niche_id,
                power_score=power_score,
                rarity_tier="MYTHIC",
                ability_signature=ability_signature,
                adoption_policy="SINGLE_OWNER_GLOBAL_LOCK",
                single_owner_lock=True,
                emergent_params=freeze_emergent_params(
                    {
                        "state_primitive_id": row.state_primitive_id,
                        "isolation_shield_score": row.isolation_shield_score,
                        "unique_variant_hash": tok,
                        "template_row_index": row_index,
                        "unique_index_within_pair": idx,
                    }
                ),
            )
        )
    return uniques


def seed_world(
    world_inputs: WorldInputs,
    bias_mode: str,
    m0: Module0Adapter,
    rng: random.Random,
    initial_pop_per_backbone: int = DEFAULT_INITIAL_POP_PER_BACKBONE,
    unique_count: int | None = None,
) -> SeededWorldState:
    """Seed physical backbones, non-animal anchors, realms, uniques, and optional Human_Host_Archetype."""
    non_unique_realms = seed_realm_layers(world_inputs, m0, rng)
    unique_realms = seed_unique_realm_entities(world_inputs, m0, unique_count=unique_count)

    # 3.0 Sterile World Gate
    if world_inputs.world_viability == "STERILE_WORLD":
        return SeededWorldState(
            is_world_sterile=True,
            species=[],
            non_unique_realm_entities=non_unique_realms,
            unique_realm_entities=unique_realms,
        )

    species_list: list[SpeciesGenes] = []
    any_viable_biome = False

    for biome_id in sorted(world_inputs.biomes.keys()):
        biome = world_inputs.biomes[biome_id]
        # Zero-Pair Biome Gate: emit empty physical species for biomes lacking viable_backbones
        if not biome.viable_backbones:
            continue
        any_viable_biome = True

        # Preserve ALL ranked viable_backbones per biome (never collapse to rank 1)
        for backbone in biome.viable_backbones:
            chem = backbone.physical_chemistry_vector
            # 1. Sessile autotroph flora (Trophic Level 1)
            flora_id = f"SP_{biome_id}_R{backbone.rank}_FLORA_{_deterministic_token(f'{world_inputs.world_id}:{biome_id}:{backbone.rank}:FLORA', 4)}"
            flora_stats = _build_stats_from_chemistry(
                m0, backbone, biome, world_inputs.gravity_g, 1, "FLORA_AUTOTROPH", rng
            )
            species_list.append(
                SpeciesGenes(
                    species_id=flora_id,
                    world_id=world_inputs.world_id,
                    home_biome_id=biome_id,
                    backbone_rank=backbone.rank,
                    polymer_id=backbone.polymer_id,
                    solvent_id=backbone.solvent_id,
                    solvent_state_primitive_id=backbone.solvent_state_primitive_id,
                    entity_kind="FLORA_AUTOTROPH",
                    complexity_tier=1,
                    trophic_level=1,
                    trophic_role=TROPHIC_ROLES[1],
                    locomotion_mode="SESSILE_ANCHOR",
                    symmetry_hint="RADIAL",
                    mass_kg=clamp(12.0 * chem.mass_density_g_cm3, 1.0, 200.0),
                    population=80,
                    energy_budget=1.2 * biome.energy_ceiling,
                    fitness_score=0.75 * backbone.viability_score,
                    thermal_tolerance_min_K=chem.thermal_tolerance_min_K,
                    thermal_tolerance_max_K=chem.thermal_tolerance_max_K,
                    pressure_tolerance_atm=max(0.5, biome.pressure_atm * (1.0 + chem.structural_tensile)),
                    stats=flora_stats,
                    vulnerability_vector=_init_vulnerability_vector(m0.vulnerability_axes, rng, chem, 0.45),
                    survival_dna_purity=_init_purity_dict(m0.purity_axes, 0.10),
                    composite_purity=0.10,
                    prey_resistance_score=0.18,
                    organs=_seed_initial_organs(flora_id, "FLORA_AUTOTROPH", backbone, m0),
                    adapted_biome_ids=[biome_id],
                    emergent_params=freeze_emergent_params({"backbone_rank": backbone.rank, "cohesion_mode": chem.cohesion_mode}),
                )
            )

            # 2. Tier 1 fauna protocells across initial trophic niches (herbivores, mesopredators, apex candidates)
            count = max(3, int(initial_pop_per_backbone))
            for idx in range(count):
                # Majority neutral/herbivorous/skittish; minority mesopredator/apex candidates
                if idx == count - 1:
                    trophic_lvl = 3
                    mass_kg = clamp(rng.uniform(22.0, 90.0) * chem.mass_density_g_cm3, 8.0, 250.0)
                elif idx == count - 2:
                    trophic_lvl = 2
                    mass_kg = clamp(rng.uniform(8.0, 35.0) * chem.mass_density_g_cm3, 2.0, 120.0)
                else:
                    trophic_lvl = 2
                    mass_kg = clamp(rng.uniform(1.5, 18.0) * chem.mass_density_g_cm3, 0.5, 60.0)

                sp_tok = _deterministic_token(
                    f"{world_inputs.world_id}:{biome_id}:{backbone.rank}:{backbone.polymer_id}:{backbone.solvent_id}:{idx}",
                    5,
                )
                sp_id = f"SP_{biome_id}_R{backbone.rank}_{sp_tok}"
                sp_stats = _build_stats_from_chemistry(
                    m0, backbone, biome, world_inputs.gravity_g, trophic_lvl, "FAUNA", rng
                )
                species_list.append(
                    SpeciesGenes(
                        species_id=sp_id,
                        world_id=world_inputs.world_id,
                        home_biome_id=biome_id,
                        backbone_rank=backbone.rank,
                        polymer_id=backbone.polymer_id,
                        solvent_id=backbone.solvent_id,
                        solvent_state_primitive_id=backbone.solvent_state_primitive_id,
                        entity_kind="FAUNA",
                        complexity_tier=1,
                        trophic_level=trophic_lvl,
                        trophic_role=TROPHIC_ROLES[trophic_lvl],
                        locomotion_mode=(
                        "AQUATIC_SWIMMER" if biome.dominant_surface_fluid_density > 0.75 and idx % 3 == 0
                        else "BURROWING" if biome.relief_archetype and any(k in biome.relief_archetype.upper() for k in ("CAVE", "ROCK", "RIDGE")) and idx % 4 == 0
                        else "FLUID_COHESIVE" if chem.joint_rigidity_index < 0.25
                        else "TERRESTRIAL_ARTICULATED"
                    ),
                        symmetry_hint="BILATERAL" if bias_mode == "EARTH_STRICT" else "ASYMMETRIC",
                        mass_kg=mass_kg,
                        population=max(20, 65 - trophic_lvl * 12),
                        energy_budget=1.0 + 0.15 * backbone.cycle_modulated_score,
                        fitness_score=0.65 * backbone.viability_score,
                        thermal_tolerance_min_K=chem.thermal_tolerance_min_K,
                        thermal_tolerance_max_K=chem.thermal_tolerance_max_K,
                        pressure_tolerance_atm=max(0.5, biome.pressure_atm * (1.0 + chem.structural_tensile)),
                        stats=sp_stats,
                        vulnerability_vector=_init_vulnerability_vector(m0.vulnerability_axes, rng, chem, 0.35),
                        survival_dna_purity=_init_purity_dict(m0.purity_axes, 0.12),
                        composite_purity=0.12,
                        prey_resistance_score=0.22 + 0.05 * trophic_lvl,
                        organs=_seed_initial_organs(sp_id, "FAUNA", backbone, m0),
                        adapted_biome_ids=[biome_id],
                        emergent_params=freeze_emergent_params({"backbone_rank": backbone.rank, "cohesion_mode": chem.cohesion_mode}),
                    )
                )

        # 3. Rare Non-Animal Realm-Bleed Anchors per viable biome (MINERAL_RESONANT / SOLVENT_ANOMALY)
        primary_bb = biome.viable_backbones[0]
        for anchor_idx, anchor_kind in enumerate(("MINERAL_RESONANT", "SOLVENT_ANOMALY")):
            anc_tok = _deterministic_token(f"{world_inputs.world_id}:{biome_id}:{anchor_kind}:{anchor_idx}", 5)
            anc_id = f"SP_{biome_id}_{anchor_kind[:3]}_{anc_tok}"
            anc_stats = _build_stats_from_chemistry(
                m0, primary_bb, biome, world_inputs.gravity_g, 1, anchor_kind, rng
            )
            anc_stats["realm_resonance"] = clamp(anc_stats.get("realm_resonance", 0.5) + 0.3, 0.45, 0.98)
            species_list.append(
                SpeciesGenes(
                    species_id=anc_id,
                    world_id=world_inputs.world_id,
                    home_biome_id=biome_id,
                    backbone_rank=primary_bb.rank,
                    polymer_id=primary_bb.polymer_id,
                    solvent_id=primary_bb.solvent_id,
                    solvent_state_primitive_id=primary_bb.solvent_state_primitive_id,
                    entity_kind=anchor_kind,
                    complexity_tier=1,
                    trophic_level=1,
                    trophic_role=TROPHIC_ROLES[1],
                    locomotion_mode="SESSILE_ANCHOR",
                    symmetry_hint="CRYSTALLINE_RADIAL",
                    mass_kg=120.0 if anchor_kind == "MINERAL_RESONANT" else 35.0,
                    population=12,
                    energy_budget=1.1,
                    fitness_score=0.70,
                    thermal_tolerance_min_K=primary_bb.physical_chemistry_vector.thermal_tolerance_min_K - 25.0,
                    thermal_tolerance_max_K=primary_bb.physical_chemistry_vector.thermal_tolerance_max_K + 25.0,
                    pressure_tolerance_atm=max(1.0, biome.pressure_atm * 2.0),
                    stats=anc_stats,
                    vulnerability_vector=_init_vulnerability_vector(m0.vulnerability_axes, rng, primary_bb.physical_chemistry_vector, 0.30),
                    survival_dna_purity=_init_purity_dict(m0.purity_axes, 0.14),
                    composite_purity=0.14,
                    prey_resistance_score=0.42,
                    organs=_seed_initial_organs(anc_id, anchor_kind, primary_bb, m0),
                    adapted_biome_ids=[biome_id],
                    emergent_params=freeze_emergent_params({"anchor_kind": anchor_kind}),
                )
            )

    # 4. Human_Host_Archetype Co-Evolution Seed (EARTH_STRICT only)
    human_cfg = m0.human_host_archetype
    pred_seed_enabled = bool(human_cfg.get("predator_seed_enabled", False))
    if bias_mode == "EARTH_STRICT" and pred_seed_enabled and any_viable_biome:
        viable_biomes = [b for b in world_inputs.biomes.values() if b.viable_backbones]
        if viable_biomes:
            anchor_biome = viable_biomes[0]
            anchor_bb = anchor_biome.viable_backbones[0]
            base_human = dict(human_cfg.get("baseline_stats") or {})
            human_stats: dict[str, float] = {
                s: clamp(ensure_finite(base_human.get(s, 0.52), s, 0.52), 0.1, 1.0)
                for s in m0.stats
            }
            for hv in ("Perception", "Reaction_Time", "Stamina", "Strength", "Charisma"):
                if hv in base_human:
                    human_stats[hv.lower()] = clamp(ensure_finite(base_human[hv], hv, 0.52), 0.1, 1.0)
            human_vuln = {
                ax: clamp(
                    1.0 - ensure_finite(base_human.get(ax, base_human.get(ax.lower(), 0.5)), ax, 0.5),
                    0.15,
                    0.85,
                )
                for ax in m0.vulnerability_axes
            }
            hero_id = str(human_cfg.get("hero_archetype_id", "HUMAN_HOST_ARCHETYPE"))
            species_list.append(
                SpeciesGenes(
                    species_id=f"SP_{world_inputs.world_id}_{hero_id}",
                    world_id=world_inputs.world_id,
                    home_biome_id=anchor_biome.biome_id,
                    backbone_rank=anchor_bb.rank,
                    polymer_id=anchor_bb.polymer_id,
                    solvent_id=anchor_bb.solvent_id,
                    solvent_state_primitive_id=anchor_bb.solvent_state_primitive_id,
                    entity_kind="HUMAN_HOST_ARCHETYPE",
                    complexity_tier=4,
                    trophic_level=3,
                    trophic_role="HOST_BENCHMARK",
                    locomotion_mode="TERRESTRIAL_ARTICULATED",
                    symmetry_hint="BILATERAL",
                    mass_kg=70.0,
                    population=25,
                    energy_budget=1.4,
                    fitness_score=0.85,
                    thermal_tolerance_min_K=265.0,
                    thermal_tolerance_max_K=315.0,
                    pressure_tolerance_atm=1.5,
                    stats=human_stats,
                    vulnerability_vector=human_vuln,
                    survival_dna_purity=_init_purity_dict(m0.purity_axes, 0.25),
                    composite_purity=0.25,
                    prey_resistance_score=0.55,
                    organs=_seed_initial_organs(hero_id, "FAUNA", anchor_bb, m0),
                    adapted_biome_ids=[b.biome_id for b in viable_biomes],
                    emergent_params=freeze_emergent_params({"hero_archetype_id": hero_id, "benchmark_only": True}),
                )
            )

    return SeededWorldState(
        is_world_sterile=not any_viable_biome,
        species=species_list,
        non_unique_realm_entities=non_unique_realms,
        unique_realm_entities=unique_realms,
    )
