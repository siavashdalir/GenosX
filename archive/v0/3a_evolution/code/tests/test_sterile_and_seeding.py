"""Tests for Section 3.0 (Sterile/Zero-Pair Gate) and Section 3.1 (Multi-Backbone, Realm & Human Seeding)."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from module3_evolution_engine.constants import REALM_LAYERS
from module3_evolution_engine.engine import EvolutionConfig, run_world_evolution


def test_sterile_world_emits_empty_physical_species_and_resolves_realms_and_uniques(six_world_suite: Path) -> None:
    cfg = EvolutionConfig(
        module1_root=six_world_suite / "outputs" / "module1",
        module2_root=six_world_suite / "outputs" / "module2",
        output_root=six_world_suite / "outputs" / "module3",
    )
    res = run_world_evolution("nyx_sterile", bias_mode="UNBIASED_ALIEN", config=cfg)

    assert res.species_genes == []
    assert res.generations_run == 0
    assert res.maturity_status["reason"] == "STERILE_PASSTHROUGH_GATE"

    # Abiotic 6 realm_layers + unique_solvent_registry still resolved cleanly
    assert {e.realm_level for e in res.non_unique_realm_entities} == set(REALM_LAYERS)
    assert len(res.unique_realm_entities) == 1
    assert res.unique_realm_entities[0].solvent_id == "SOL_NYX_01"
    assert res.unique_realm_entities[0].physical_coupling == 0.0

    # Verify serialized CSVs exist with valid headers
    sp_csv = six_world_suite / "outputs" / "module3" / "nyx_sterile" / "species_registry.csv"
    with sp_csv.open("r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert rows == []


def test_zero_pair_biome_produces_no_physical_species_while_viable_biome_evolves(six_world_suite: Path) -> None:
    cfg = EvolutionConfig(
        module1_root=six_world_suite / "outputs" / "module1",
        module2_root=six_world_suite / "outputs" / "module2",
        output_root=six_world_suite / "outputs" / "module3",
        max_generations=12,
    )
    res = run_world_evolution("cryogenic_silane", bias_mode="UNBIASED_ALIEN", config=cfg)

    cold_species = [s for s in res.species_genes if s.home_biome_id == "frozen_nitrogen_cap"]
    warm_species = [s for s in res.species_genes if s.home_biome_id == "silane_vent_basin"]
    assert cold_species == []
    assert len(warm_species) > 0
    assert len(res.unique_realm_entities) == 1
    assert res.unique_realm_entities[0].biome_id == "frozen_nitrogen_cap"


def test_earth_prime_preserves_all_ranked_backbones_and_human_coevolution(six_world_suite: Path) -> None:
    cfg = EvolutionConfig(
        module1_root=six_world_suite / "outputs" / "module1",
        module2_root=six_world_suite / "outputs" / "module2",
        output_root=six_world_suite / "outputs" / "module3",
        max_generations=18,
    )
    res = run_world_evolution("earth_prime", bias_mode="EARTH_STRICT", config=cfg)

    polymers = {s.polymer_id for s in res.species_genes}
    assert "POLYPEPTIDE" in polymers
    assert "POLYSACCHARIDE" in polymers

    ranks = {s.backbone_rank for s in res.species_genes}
    assert {1, 2}.issubset(ranks)

    kinds = {s.entity_kind for s in res.species_genes}
    assert {"FLORA_AUTOTROPH", "MINERAL_RESONANT", "SOLVENT_ANOMALY", "HUMAN_HOST_ARCHETYPE", "FAUNA"}.issubset(kinds)

    # Majority of wildlife remains non-apex/herbivorous/neutral
    fauna = [s for s in res.species_genes if s.entity_kind == "FAUNA" and not s.extinct]
    non_predators = [s for s in fauna if s.trophic_level <= 2]
    assert len(non_predators) >= len(fauna) // 2

    # Serialized JSON schema sanity
    snap_path = six_world_suite / "outputs" / "module3" / "earth_prime" / "ecosystem_snapshot.json"
    snap = json.loads(snap_path.read_text(encoding="utf-8"))
    assert snap["world_id"] == "earth_prime"
    assert snap["bias_mode"] == "EARTH_STRICT"
