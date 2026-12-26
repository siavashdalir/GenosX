from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from types import MappingProxyType

import pytest

from module2_chemistry_realm import (
    GuardrailViolationError,
    Module0Adapter,
    Module2Config,
    Module2Pipeline,
    NonFiniteValueError,
    SchemaContractQuarantineError,
)
from module2_chemistry_realm.guardrails import (
    measure_depth,
    measure_json_bytes,
    sanitize_and_freeze_emergent_params,
)
from legacy_test_fixtures import build_fake_evaluators, build_fake_snapshot, write_module1_bundle


def test_multi_backbone_discovery_beyond_top_hint(tmp_path: Path) -> None:
    bundle_dir = write_module1_bundle(tmp_path, world_id="multi_backbone_world")
    out_dir = tmp_path / "out" / "multi_backbone_world"

    m0 = Module0Adapter(snapshot=build_fake_snapshot(), evaluators=build_fake_evaluators())
    pipeline = Module2Pipeline(m0)
    pair, files = pipeline.run(bundle_dir, out_dir)

    shelf = next(p for p in pair.biome_chemistries if p.biome_id == "temperate_shelf")
    assert len(shelf.viable_backbones) == 2
    assert {b.polymer_id for b in shelf.viable_backbones} == {"POLYPEPTIDE", "POLYSACCHARIDE"}
    assert [b.rank for b in shelf.viable_backbones] == [1, 2]
    assert shelf.viable_backbones[0].phase_window == "CONTINUOUS"

    # Check gallium biome emergent flags
    ga_basin = next(p for p in pair.biome_chemistries if p.biome_id == "geothermal_ga_basin")
    assert ga_basin.viable_backbones[0].emergent_params["liquid_metal_solvent"] is True
    assert ga_basin.viable_backbones[0].emergent_params["magnetoreception_native"] is True

    # Verify serialized CSV & JSON match Section B contract
    payload = json.loads(files["world_realm_pair.json"].read_text(encoding="utf-8"))
    assert len(payload["biome_chemistries"][0]["viable_backbones"]) == 2

    with files["biome_chemistries.csv"].open("r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 4
    assert "nerve_signal_velocity_m_s" in rows[0]


def test_sterile_world_passthrough_gate_and_abiotic_realms(tmp_path: Path) -> None:
    bundle_dir = write_module1_bundle(tmp_path, world_id="sterile_world", world_viability="STERILE_WORLD")
    out_dir = tmp_path / "out" / "sterile_world"

    m0 = Module0Adapter(snapshot=build_fake_snapshot(), evaluators=build_fake_evaluators())
    pair, files = Module2Pipeline(m0).run(bundle_dir, out_dir)

    assert pair.world_viability == "STERILE_WORLD"
    assert all(len(p.viable_backbones) == 0 for p in pair.biome_chemistries)
    assert pair.migration_chemistry_deltas == ()
    assert pair.emergent_params["sterile_world_passthrough"] is True
    assert pair.realm_layers["PLASMA"].energy_leak_budget > 0.0
    assert len(pair.unique_solvents) == 2

    with files["biome_chemistries.csv"].open("r", encoding="utf-8") as fh:
        csv_rows = list(csv.reader(fh))
    assert len(csv_rows) == 1  # Header-only CSV


def test_stratified_six_realm_layers_coupling_and_exotic_filtering(tmp_path: Path) -> None:
    bundle_dir = write_module1_bundle(tmp_path, world_id="realm_world")
    out_dir = tmp_path / "out" / "realm_world"
    m0 = Module0Adapter(snapshot=build_fake_snapshot(), evaluators=build_fake_evaluators())
    pair, _ = Module2Pipeline(m0).run(bundle_dir, out_dir)

    assert set(pair.realm_layers.keys()) == {"AIR", "LIQUID", "SOLID", "PLASMA", "SUPERCRITICAL", "COMPOUND"}
    assert pair.realm_layers["AIR"].cohesion_mode == "FIELD_MEMORY"
    assert "COLLOID_SOLID_LIQUID" in pair.realm_layers["COMPOUND"].available_state_primitives
    assert "MAGNETIC_FERROFLUID" in pair.realm_layers["COMPOUND"].available_state_primitives

    for layer in pair.realm_layers.values():
        assert 0.005 <= layer.coupling_to_physical <= 0.05
        assert 0.01 <= layer.cross_level_bleed <= 0.08
        assert "EX_HIGH_FLOOR_IMPOSSIBLE" not in layer.allowed_exotic_primitive_ids


def test_migration_chemistry_deltas_computed_correctly(tmp_path: Path) -> None:
    bundle_dir = write_module1_bundle(tmp_path, world_id="migration_world")
    out_dir = tmp_path / "out" / "migration_world"
    m0 = Module0Adapter(snapshot=build_fake_snapshot(), evaluators=build_fake_evaluators())
    pair, _ = Module2Pipeline(m0).run(bundle_dir, out_dir)

    assert len(pair.migration_chemistry_deltas) == 1
    delta = pair.migration_chemistry_deltas[0]
    assert delta.from_biome_id == "temperate_shelf"
    assert delta.to_biome_id == "geothermal_ga_basin"
    assert delta.shared_solvent is False
    assert delta.shared_polymer is False
    assert delta.pressure_adaptation_ratio == pytest.approx(4.5, rel=1e-4)
    assert 0.0 < delta.chemical_barrier_difficulty <= 1.0


def test_empty_unique_pockets_csv_emits_header_only_registry(tmp_path: Path) -> None:
    bundle_dir = write_module1_bundle(tmp_path, world_id="no_pockets", pocket_rows=[])
    out_dir = tmp_path / "out" / "no_pockets"
    m0 = Module0Adapter(snapshot=build_fake_snapshot(), evaluators=build_fake_evaluators())
    pair, files = Module2Pipeline(m0).run(bundle_dir, out_dir)

    assert pair.unique_solvents == ()
    with files["unique_solvent_registry.csv"].open("r", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    assert len(rows) == 1


def test_1500_colliding_pockets_zero_recipe_hash_collisions(tmp_path: Path) -> None:
    # 1500 pockets with identical physical inputs to force intense collision perturbation
    pockets = [
        [
            "stress_1500", f"PKT_{idx:04d}", "temperate_shelf", "SUPERCRITICAL",
            450.0, 75.0, 0.65, "Si|B|Fe", "HYDROTHERMAL_CHIMNEY", 0.80,
        ]
        for idx in range(1500)
    ]
    bundle_dir = write_module1_bundle(tmp_path, world_id="stress_1500", pocket_rows=pockets)
    out_dir = tmp_path / "out" / "stress_1500"

    m0 = Module0Adapter(snapshot=build_fake_snapshot(), evaluators=build_fake_evaluators())
    pair, files = Module2Pipeline(m0).run(bundle_dir, out_dir)

    assert len(pair.unique_solvents) == 1500
    hashes = {r.recipe_hash for r in pair.unique_solvents}
    solvent_ids = {r.solvent_id for r in pair.unique_solvents}
    assert len(hashes) == 1500
    assert len(solvent_ids) == 1500

    # Verify synthesis window strictly encloses original pocket T & P (reverse-engineerable)
    for r in pair.unique_solvents:
        assert r.p_min_atm <= 75.0 <= r.p_max_atm
        assert r.t_min_K <= 450.0 <= r.t_max_K
        unlocked = r.unlocked_exotic_primitives_pipe.split("|")
        assert 1 <= len(unlocked) <= 3

    with files["unique_solvent_registry.csv"].open("r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 1500


def test_missing_0b_compound_state_uses_fallback_matrix(tmp_path: Path) -> None:
    pockets = [
        ["no_compound", "PKT_CMP", "temperate_shelf", "COMPOUND", 310.0, 15.0, 0.50, "Si|B", "VENT", 0.70]
    ]
    bundle_dir = write_module1_bundle(tmp_path, world_id="no_compound", pocket_rows=pockets)
    out_dir = tmp_path / "out" / "no_compound"

    m0 = Module0Adapter(
        snapshot=build_fake_snapshot(omit_compound_states=True),
        evaluators=build_fake_evaluators(),
    )
    pair, _ = Module2Pipeline(m0).run(bundle_dir, out_dir)
    assert len(pair.unique_solvents) == 1
    assert pair.unique_solvents[0].realm_level in {"SUPERCRITICAL", "LIQUID", "SOLID", "AIR", "PLASMA"}


def test_zero_viable_pairs_on_viable_world_triggers_sterile_graceful_downgrade(tmp_path: Path) -> None:
    bundle_dir = write_module1_bundle(tmp_path, world_id="empty_viable_biome")
    out_dir = tmp_path / "out" / "empty_viable_biome"

    m0 = Module0Adapter(
        snapshot=build_fake_snapshot(),
        evaluators=build_fake_evaluators(zero_viable_biomes=True),
    )
    pair, _ = Module2Pipeline(m0).run(bundle_dir, out_dir)
    assert all(len(p.viable_backbones) == 0 for p in pair.biome_chemistries)
    assert all(p.emergent_params["abiotic_biome_downgrade"] is True for p in pair.biome_chemistries)
    assert pair.migration_chemistry_deltas[0].chemical_barrier_difficulty == 1.0


def test_nan_biomechanics_sanitized_cleanly(tmp_path: Path) -> None:
    bundle_dir = write_module1_bundle(tmp_path, world_id="nan_biomech")
    out_dir = tmp_path / "out" / "nan_biomech"

    m0 = Module0Adapter(
        snapshot=build_fake_snapshot(),
        evaluators=build_fake_evaluators(nan_biomechanics=True),
    )
    pair, files = Module2Pipeline(m0).run(bundle_dir, out_dir)
    entry = pair.biome_chemistries[0].viable_backbones[0]
    assert math.isfinite(entry.physical_chemistry_vector.nerve_signal_velocity_m_s)
    assert math.isfinite(entry.physical_chemistry_vector.em_shielding_index)
    assert entry.emergent_params["biomechanics_sanitized"] is True
    # Valid strict JSON without NaN
    json.loads(files["world_realm_pair.json"].read_text(encoding="utf-8"))


def test_corrupt_module1_bundle_triggers_schema_contract_quarantine(tmp_path: Path) -> None:
    bundle_dir = write_module1_bundle(tmp_path, world_id="corrupt_world")
    out_dir = tmp_path / "out" / "corrupt_world"

    # Corrupt unique_pockets.csv by removing required header column
    (bundle_dir / "unique_pockets.csv").write_text("world_id,pocket_id\ncorrupt_world,PKT_1\n", encoding="utf-8")

    m0 = Module0Adapter(snapshot=build_fake_snapshot(), evaluators=build_fake_evaluators())
    with pytest.raises(SchemaContractQuarantineError):
        Module2Pipeline(m0).run(bundle_dir, out_dir)
    assert not out_dir.exists()


def test_emergent_params_guardrails() -> None:
    with pytest.raises(NonFiniteValueError):
        sanitize_and_freeze_emergent_params({"bad": float("nan")})

    frozen = sanitize_and_freeze_emergent_params(
        {
            "mandatory": True,
            "deep": {"a": {"b": {"c": {"d": 123}}}},
            "huge_blob": "x" * 10000,
        },
        mandatory_keys=("mandatory",),
        max_depth=4,
        max_bytes=8192,
        prune_on_overflow=True,
    )
    assert isinstance(frozen, MappingProxyType)
    assert frozen["mandatory"] is True
    assert measure_depth(frozen) <= 4
    assert measure_json_bytes(frozen) <= 8192

    with pytest.raises(GuardrailViolationError):
        sanitize_and_freeze_emergent_params(
            {"mandatory_too_big": "y" * 9000},
            mandatory_keys=("mandatory_too_big",),
            max_bytes=8192,
            prune_on_overflow=True,
        )


def test_deterministic_reproducibility(tmp_path: Path) -> None:
    bundle_dir = write_module1_bundle(tmp_path, world_id="repro_world", seed=777)
    m0 = Module0Adapter(snapshot=build_fake_snapshot(), evaluators=build_fake_evaluators())

    _, files_a = Module2Pipeline(m0).run(bundle_dir, tmp_path / "out_a")
    _, files_b = Module2Pipeline(m0).run(bundle_dir, tmp_path / "out_b")

    for key in ("world_realm_pair.json", "biome_chemistries.csv", "unique_solvent_registry.csv"):
        assert files_a[key].read_text(encoding="utf-8") == files_b[key].read_text(encoding="utf-8")
