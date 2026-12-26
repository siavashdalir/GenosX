"""End-to-end determinism, 6-world batch execution, and Section C CSV/JSON schema tests."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from module3_evolution_engine.engine import EvolutionConfig, run_all_worlds, run_world_evolution
from module3_evolution_engine.exporter import (
    REALM_CSV_COLUMNS,
    SPECIES_CSV_COLUMNS,
    TROPHIC_CSV_COLUMNS,
    UNIQUE_CSV_COLUMNS,
)


def test_all_six_worlds_run_and_emit_all_five_artifacts(six_world_suite: Path) -> None:
    cfg = EvolutionConfig(
        module1_root=six_world_suite / "outputs" / "module1",
        module2_root=six_world_suite / "outputs" / "module2",
        output_root=six_world_suite / "outputs" / "module3",
        max_generations=16,
    )
    results = run_all_worlds(
        world_bias_map={
            "earth_prime": "EARTH_STRICT",
            "cryogenic_silane": "UNBIASED_ALIEN",
            "nyx_sterile": "UNBIASED_ALIEN",
            "thalassa_supercritical": "RELATABLE_ALIEN",
            "aether_high_g": "RELATABLE_ALIEN",
            "kalypso_ammonia": "UNBIASED_ALIEN",
        },
        config=cfg,
    )

    assert len(results) == 6

    for wid in results:
        out_dir = six_world_suite / "outputs" / "module3" / wid
        snap_file = out_dir / "ecosystem_snapshot.json"
        sp_file = out_dir / "species_registry.csv"
        re_file = out_dir / "realm_entities_registry.csv"
        uq_file = out_dir / "unique_entities_registry.csv"
        ed_file = out_dir / "trophic_lineage_edges.csv"

        assert snap_file.exists()
        snap = json.loads(snap_file.read_text(encoding="utf-8"))
        assert snap["world_id"] == wid

        for csv_path, expected_cols in (
            (sp_file, SPECIES_CSV_COLUMNS),
            (re_file, REALM_CSV_COLUMNS),
            (uq_file, UNIQUE_CSV_COLUMNS),
            (ed_file, TROPHIC_CSV_COLUMNS),
        ):
            assert csv_path.exists()
            with csv_path.open("r", encoding="utf-8", newline="") as fh:
                reader = csv.DictReader(fh)
                assert tuple(reader.fieldnames or ()) == expected_cols
                for row in reader:
                    assert row["world_id"] == wid


def test_deterministic_reproducibility_across_identical_runs(six_world_suite: Path) -> None:
    cfg = EvolutionConfig(
        module1_root=six_world_suite / "outputs" / "module1",
        module2_root=six_world_suite / "outputs" / "module2",
        output_root=six_world_suite / "outputs" / "module3",
        max_generations=10,
        serialize_outputs=False,
    )
    run_a = run_world_evolution("thalassa_supercritical", bias_mode="RELATABLE_ALIEN", config=cfg)
    run_b = run_world_evolution("thalassa_supercritical", bias_mode="RELATABLE_ALIEN", config=cfg)

    assert run_a.generations_run == run_b.generations_run
    assert [s.to_dict() for s in run_a.species_genes] == [s.to_dict() for s in run_b.species_genes]
    assert run_a.trophic_lineage_edges == run_b.trophic_lineage_edges
