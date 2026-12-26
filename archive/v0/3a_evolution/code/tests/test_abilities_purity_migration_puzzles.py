"""Tests for Sections 3.4, 3.5 & 3.6: Ability Balance, Fight-or-Flight Fatigue, Migration, Purity & Puzzles."""

from __future__ import annotations

from pathlib import Path

from module3_evolution_engine.constants import INFORMATION_PRECONDITIONS, MaturityThresholds
from module3_evolution_engine.engine import EvolutionConfig, run_world_evolution


def test_abilities_enforce_preconditions_backlash_and_post_surge_fatigue(six_world_suite: Path) -> None:
    cfg = EvolutionConfig(
        module1_root=six_world_suite / "outputs" / "module1",
        module2_root=six_world_suite / "outputs" / "module2",
        output_root=six_world_suite / "outputs" / "module3",
        max_generations=20,
    )
    res = run_world_evolution("earth_prime", bias_mode="EARTH_STRICT", config=cfg)

    active = [s for s in res.species_genes if not s.extinct]
    assert any(s.ability_graphs for s in active)
    for sp in active:
        for ab in sp.ability_graphs:
            assert ab.information_precondition in INFORMATION_PRECONDITIONS
            assert ab.energy_cost > 0.0
            assert ab.cooldown_ticks >= 1.0
            assert ab.range_meters > 0.0
            assert ab.biological_backlash and ab.biological_backlash["severity"] > 0.0

        if sp.survival_instinct is not None:
            assert sp.survival_instinct.trigger == "ON_CRITICAL_DANGER"
            fatigue = sp.survival_instinct.post_surge_fatigue
            assert fatigue["energy_drain_ratio"] > 0.0
            assert fatigue["locomotion_speed_penalty"] < 0.0
            assert fatigue["reaction_time_penalty"] < 0.0
            assert fatigue["prey_resistance_penalty"] < 0.0


def test_biome_migration_and_capture_puzzle_chains(six_world_suite: Path) -> None:
    cfg = EvolutionConfig(
        module1_root=six_world_suite / "outputs" / "module1",
        module2_root=six_world_suite / "outputs" / "module2",
        output_root=six_world_suite / "outputs" / "module3",
        max_generations=24,
    )
    res = run_world_evolution("earth_prime", bias_mode="EARTH_STRICT", config=cfg)

    migrated = [
        s for s in res.species_genes
        if s.entity_kind == "FAUNA" and len(s.adapted_biome_ids) > 1
    ]
    assert len(migrated) >= 1
    for sp in migrated:
        assert len(sp.passive_utility_domain) >= 1
        assert len(sp.capture_puzzle_chain) in (2, 3)
        template_ids = [step.minigame_template_id for step in sp.capture_puzzle_chain]
        assert len(set(template_ids)) == len(template_ids)

    # Unique entity mini_biome_spec & 2-3 step capture chain
    uq = res.unique_realm_entities[0]
    assert uq.recipe_hash == "hash_ep_001"
    assert uq.mini_biome_spec["pocket_id"] == "PKT_EP_CAVERN"
    assert len(uq.capture_puzzle_chain) in (2, 3)


def test_max_generations_safety_cap_prevents_infinite_loop(six_world_suite: Path) -> None:
    unreachable = MaturityThresholds(
        min_trophic_depth=99,
        min_locomotion_diversity=99,
        min_generations_before_stop=99,
    )
    cfg = EvolutionConfig(
        module1_root=six_world_suite / "outputs" / "module1",
        module2_root=six_world_suite / "outputs" / "module2",
        output_root=six_world_suite / "outputs" / "module3",
        max_generations=6,
        maturity_thresholds=unreachable,
    )
    res = run_world_evolution("kalypso_ammonia", bias_mode="RELATABLE_ALIEN", config=cfg)
    assert res.generations_run == 6
    assert res.maturity_status["capped_by_max_generations"] is True
    assert res.maturity_status["reason"] == "MAX_GENERATIONS_CAP_REACHED"
