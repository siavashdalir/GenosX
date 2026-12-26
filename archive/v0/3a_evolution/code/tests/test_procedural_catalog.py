from __future__ import annotations

import csv
import json
from pathlib import Path

from module3_evolution_engine.engine import EvolutionConfig, allocate_unique_targets, run_world_evolution


def test_server_unique_target_allocation_is_exact_and_balanced() -> None:
    ids = ["world_a", "world_b", "world_c", "world_d", "world_e", "world_f"]
    allocation = allocate_unique_targets(ids, 2000)
    assert sum(allocation.values()) == 2000
    assert sorted(allocation.values()) == [333, 333, 333, 333, 334, 334]


def test_procedural_world_and_realm_catalogues_and_endosymbiosis(six_world_suite: Path) -> None:
    cfg = EvolutionConfig(
        module1_root=six_world_suite / "outputs" / "module1",
        module2_root=six_world_suite / "outputs" / "module2",
        output_root=six_world_suite / "outputs" / "module3",
        max_generations=4,
        world_creature_min=350,
        world_creature_max=350,
        apex_creature_min=15,
        apex_creature_max=15,
        realm_non_unique_per_pair=50,
    )
    res = run_world_evolution("earth_prime", bias_mode="EARTH_STRICT", config=cfg, unique_count=10)
    lower = [c for c in res.world_creatures if c["creature_category"] == "WORLD_LOWER_LEVEL"]
    apex = [c for c in res.world_creatures if c["creature_category"] == "WORLD_APEX"]
    assert len(lower) == 350
    assert len(apex) == 15
    assert len({c["creature_id"] for c in res.world_creatures}) == 365
    assert all(c["morphology_blueprint"]["joint_count_estimate"] >= 0 for c in res.world_creatures)
    assert len(res.realm_non_unique_creatures) == 50
    assert all(c["repeatable"] and not c["one_of_one"] for c in res.realm_non_unique_creatures)
    assert len(res.unique_realm_entities) == 10
    assert len({u.unique_id for u in res.unique_realm_entities}) == 10
    assert all(u.single_owner_lock and u.physical_coupling == 0.0 for u in res.unique_realm_entities)
    assert any(p["creature_category"] == "WORLD_COMPANION" for p in res.endosymbiosis_profiles)
    assert any(p["creature_category"] == "REALM_UNIQUE_COMPANION" for p in res.endosymbiosis_profiles)

    out = six_world_suite / "outputs" / "module3" / "earth_prime"
    snapshot = json.loads((out / "ecosystem_snapshot.json").read_text(encoding="utf-8"))
    assert len(snapshot["world_creatures"]) == 365
    assert len(snapshot["realm_non_unique_creatures"]) == 50
    with (out / "world_creatures_registry.csv").open(encoding="utf-8", newline="") as fh:
        assert len(list(csv.DictReader(fh))) == 365
    with (out / "realm_non_unique_creatures_registry.csv").open(encoding="utf-8", newline="") as fh:
        assert len(list(csv.DictReader(fh))) == 50


def test_sterile_world_does_not_fabricate_physical_creatures(six_world_suite: Path) -> None:
    cfg = EvolutionConfig(
        module1_root=six_world_suite / "outputs" / "module1",
        module2_root=six_world_suite / "outputs" / "module2",
        output_root=six_world_suite / "outputs" / "module3",
        max_generations=4,
    )
    res = run_world_evolution("nyx_sterile", bias_mode="UNBIASED_ALIEN", config=cfg, unique_count=10)
    assert res.world_creatures == []
    assert len(res.realm_non_unique_creatures) == 50
    assert len(res.unique_realm_entities) == 10
    assert all(p["creature_category"] != "WORLD_COMPANION" for p in res.endosymbiosis_profiles)
