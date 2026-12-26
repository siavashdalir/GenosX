"""Tests for Section 3.3: 5-Way Ecological Loop, <=24 Organ Consolidation Cap & Realm Isolation."""

from __future__ import annotations

import random

from module3_evolution_engine.constants import MAX_ORGAN_NODES
from module3_evolution_engine.ecology import consolidate_organs, run_five_way_ecology_tick
from module3_evolution_engine.io_loader import load_world_inputs
from module3_evolution_engine.m0_adapter import Module0Adapter
from module3_evolution_engine.models import ConsolidatedOrganNode, SpeciesGenes
from module3_evolution_engine.seeder import seed_world


def test_organ_consolidation_stacks_duplicates_and_enforces_24_node_cap() -> None:
    m0 = Module0Adapter()
    sp = SpeciesGenes(
        species_id="SP_TEST_BLOAT",
        world_id="earth_prime",
        home_biome_id="temperate_plains",
        backbone_rank=1,
        polymer_id="POLYPEPTIDE",
        solvent_id="H2O_LIQUID",
        solvent_state_primitive_id="STATE_LIQUID",
        entity_kind="FAUNA",
        complexity_tier=4,
        trophic_level=4,
        trophic_role="APEX_PREDATOR",
        locomotion_mode="TERRESTRIAL_ARTICULATED",
        symmetry_hint="BILATERAL",
        mass_kg=80.0,
        population=30,
        energy_budget=1.2,
        fitness_score=0.9,
        thermal_tolerance_min_K=250.0,
        thermal_tolerance_max_K=330.0,
        pressure_tolerance_atm=2.0,
        stats={"strength": 0.7},
        vulnerability_vector={"Strength": 0.4},
        survival_dna_purity={"Predation": 0.4},
        composite_purity=0.4,
        prey_resistance_score=0.5,
    )

    # Inject 60 organs including duplicates across functional categories
    for i in range(60):
        cat = ("CORE_REACTOR", "SCAFFOLD_ARMOR", "PROPULSOR", "HARVESTER", "SENSOR_ARRAY", "EMITTER_GLAND")[i % 6]
        source = f"SRC_{i % 30}"
        sp.organs.append(
            ConsolidatedOrganNode(
                organ_id=f"ORG_{i}",
                source_key=source,
                functional_category=cat,
                power_level=1.0,
                cluster_count=1,
                impact_score=0.2 + (i % 10) * 0.08,
            )
        )

    consolidate_organs(sp, m0)
    assert len(sp.organs) <= MAX_ORGAN_NODES
    assert any(org.is_macro_consolidated for org in sp.organs)
    assert sum(org.cluster_count for org in sp.organs) == 60


def test_five_way_ecology_emits_diverse_modes_and_never_touches_uniques(six_world_suite) -> None:
    m0 = Module0Adapter()
    world_inputs = load_world_inputs(
        "earth_prime",
        module1_root=six_world_suite / "outputs" / "module1",
        module2_root=six_world_suite / "outputs" / "module2",
    )
    rng = random.Random(12345)
    seeded = seed_world(world_inputs, "EARTH_STRICT", m0, rng)

    all_edges = []
    for gen in range(1, 15):
        edges = run_five_way_ecology_tick(
            species_list=seeded.species,
            non_unique_realms=seeded.non_unique_realm_entities,
            world_inputs=world_inputs,
            bias_mode="EARTH_STRICT",
            generation=gen,
            m0=m0,
            rng=rng,
        )
        all_edges.extend(edges)

    modes_seen = {e.interaction_mode for e in all_edges}
    assert {"PREDATION", "MUTUALISM_COEXISTENCE", "PARASITISM_LEECHING", "TAMING_SOCIAL"}.issubset(modes_seen)

    unique_ids = {u.unique_id for u in seeded.unique_realm_entities}
    for e in all_edges:
        assert e.initiator_id not in unique_ids
        assert e.target_id not in unique_ids
    for u in seeded.unique_realm_entities:
        assert u.physical_coupling == 0.0
