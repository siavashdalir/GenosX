from __future__ import annotations
import csv
import json
import math
from pathlib import Path
import numpy as np
import pytest
from module1_world_engine.v3_engine import WorldGenerationConfig, _physics, validate_world_output
from module1_world_engine.worldgen import generate_world


def read_csv(path: Path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))

def test_live_snapshot_is_strict_and_immutable(m0_snapshot):
    assert m0_snapshot.state == "ready_immutable"
    assert m0_snapshot.any_fallback is False
    assert tuple(m0_snapshot.cross_ref_warnings) == ()

@pytest.mark.parametrize("world_id", ["earth_prime", "boron_nitrogen", "cryogenic_silane", "siloxane_dense", "sulfur_chain", "nyx_sterile"])
def test_six_world_contracts(world_id, six_world_outputs):
    output = six_world_outputs[world_id]
    result = validate_world_output(output)
    assert result["valid"] and 12 <= result["biome_count"] <= 20
    ws = json.loads((output / "world_state.json").read_text())
    assert ws["module0_fallback_active"] is False
    assert ws["module0_provenance"]["registry_state"] == "ready_immutable"
    assert all(b["biome_id"].split("::")[1] == world_id for b in ws["biomes"])
    assert all({p["realm_level"] for p in b["common_exotic_pools"]} ==
               {"AIR", "LIQUID", "SOLID", "PLASMA", "SUPERCRITICAL", "COMPOUND"} for b in ws["biomes"])
    timeline = read_csv(output / "world_geologic_timescale.csv")
    assert timeline and all(r["biotic_realized"].lower() == "false" for r in timeline)
    events = read_csv(output / "perturbation_events.csv")
    assert events == []
    assert ws["timescale_summary"]["legacy_structural_timeline_role"] == (
        "single_present_day_abiotic_envelope_not_a_causal_chronology"
    )
    assert ws["timescale_summary"]["causal_history_artifact"] == "planetary_evolution.json"

@pytest.mark.parametrize("world_id", ["earth_prime", "nyx_sterile"])
def test_sterile_worlds_never_claim_biotic_realization(world_id, six_world_outputs):
    output = six_world_outputs[world_id]
    ws = json.loads((output / "world_state.json").read_text())
    assert ws["world_viability"] == "STERILE_WORLD"
    assert ws["timescale_summary"]["legacy_structural_timeline"] is True
    assert ws["timescale_summary"]["legacy_structural_timeline_role"] == "single_present_day_abiotic_envelope_not_a_causal_chronology"
    rows = read_csv(output / "world_geologic_timescale.csv")
    assert rows and all(r["biotic_realized"].lower() == "false" for r in rows)
    assert all(r["slot_id"] not in {"EARLY_BIOSPHERE", "COMPLEX_BIOSPHERE"} for r in rows)

def test_earth_physical_sanity(six_world_outputs):
    output = six_world_outputs["earth_prime"]
    ws = json.loads((output / "world_state.json").read_text())
    p = ws["planetary_globals"]
    assert 0.95 <= p["gravity_g"] <= 1.05
    assert 0.95 <= p["base_surface_pressure_atm"] <= 1.05
    assert 245 <= p["radiative_eq_temp_K"] <= 265
    rows = [r for r in read_csv(output / "biomes_summary.csv") if r["vertical_layer"] == "SURFACE"]
    mean_temp = np.mean([float(r["temp_mean_K"]) for r in rows])
    assert 283 <= mean_temp <= 293
    with np.load(output / "world_geography_grid.npz") as grid:
        coverage = float(np.mean(grid["solvent_mask"]))
        relief = float(np.max(grid["elevation_m"]) - np.min(grid["elevation_m"]))
        assert 0.0 <= coverage <= 1.0
        assert 15000 <= relief <= 25000
        # The mask represents actual solvent coverage, not merely a cell where
        # the solvent could be liquid. Dry cells must never be marked covered.
        assert np.all(grid["solvent_depth_m"][grid["solvent_mask"].astype(bool)] > 1.0)
        assert np.all(grid["solvent_mask"][grid["solvent_depth_m"] <= 1.0] == 0)
        coast = [float(r["temp_swing_K"]) for r in rows if r["primary_stratum"] in ("coastal", "ocean", "abyssal")]
        inland = [float(r["temp_swing_K"]) for r in rows if r["primary_stratum"] not in ("coastal", "ocean", "abyssal")]
        assert coast and inland and np.mean(coast) < np.mean(inland)
        assert "environment_pressure_atm_map" in grid.files
        assert np.all(grid["environment_pressure_atm_map"] >= grid["pressure_map"])
        for field in ("wind_shear_map", "erosion_rate_map", "radiation_flux_map", "uv_shield_map", "shadow_map"):
            assert field in grid.files
            assert np.all(np.isfinite(grid[field]))
        assert np.all((grid["erosion_rate_map"] >= 0) & (grid["erosion_rate_map"] <= 1))
        assert np.all((grid["uv_shield_map"] >= 0) & (grid["uv_shield_map"] <= 1))

def test_history_sums_and_current_state_are_exact(six_world_outputs):
    for output in six_world_outputs.values():
        validate_world_output(output)
        ws = json.loads((output / "world_state.json").read_text())
        current = ws["timescale_summary"]["current_period_id"]
        base = {r["biome_id"]: r for r in read_csv(output / "biomes_summary.csv")}
        period = [r for r in read_csv(output / "biome_period_timeseries.csv") if r["timeslice_id"] == current]
        assert len(period) == len(base)
        for r in period:
            b = base[r["biome_id"]]
            assert float(r["temp_day_peak_K"]) == pytest.approx(float(b["temp_day_peak_K"]))
            assert float(r["temp_night_min_K"]) == pytest.approx(float(b["temp_night_min_K"]))
            assert float(r["local_pressure_atm"]) == pytest.approx(float(b["local_pressure_atm"]))
            assert json.loads(r["active_perturbation_ids_json"]) == []

def test_abiotic_envelope_preserves_only_present_day_corridor_state(six_world_outputs):
    for output in six_world_outputs.values():
        base = read_csv(output / "biome_adjacency.csv")
        history = read_csv(output / "biome_adjacency_periods.csv")
        base_state = {
            (row["from_biome_id"], row["to_biome_id"]): row["corridor_state"]
            for row in base
        }
        assert len(history) == len(base)
        for row in history:
            key = (row["from_biome_id"], row["to_biome_id"])
            assert row["timeslice_id"].endswith("present_day_abiotic_envelope_period")
            assert row["corridor_state"] == base_state[key]
            assert row["cause_event_ids_json"] == "[]"

def test_determinism_and_pocket_budget_independence(tmp_path, configs, m0_snapshot, m0_data, allow_test_world_generation):
    raw = dict(configs["boron_nitrogen"]); raw["pocket_budget"] = 36
    a = generate_world(raw, tmp_path / "a", snapshot=m0_snapshot, module0_data_dir=m0_data, grid_override=(24, 48))
    b = generate_world(raw, tmp_path / "b", snapshot=m0_snapshot, module0_data_dir=m0_data, grid_override=(24, 48))
    for name in ("world_state.json", "biomes_summary.csv", "biome_adjacency.csv", "unique_pockets.csv", "biome_period_timeseries.csv"):
        assert (Path(a["output_dir"]) / name).read_bytes() == (Path(b["output_dir"]) / name).read_bytes()
    raw["pocket_budget"] = 40
    c = generate_world(raw, tmp_path / "c", snapshot=m0_snapshot, module0_data_dir=m0_data, grid_override=(24, 48))
    with np.load(Path(a["output_dir"]) / "world_geography_grid.npz") as za, np.load(Path(c["output_dir"]) / "world_geography_grid.npz") as zc:
        for key in ("elevation_m", "plate_id_map", "biome_index_map", "solvent_mask", "temp_day_map", "temp_night_map"):
            assert np.array_equal(za[key], zc[key])
    assert len(read_csv(Path(a["output_dir"]) / "unique_pockets.csv")) == 36
    assert len(read_csv(Path(c["output_dir"]) / "unique_pockets.csv")) == 40

def test_require_life_is_bounded_and_does_not_invent_chemistry(tmp_path, configs, m0_snapshot, m0_data, allow_test_world_generation):
    raw = dict(configs["nyx_sterile"]); raw["require_life"] = True
    original_abundances = dict(raw["planet"]["element_abundances"])
    result = generate_world(raw, tmp_path / "nyx_require_life", snapshot=m0_snapshot,
                            module0_data_dir=m0_data, grid_override=(24, 48))
    ws = json.loads((Path(result["output_dir"]) / "world_state.json").read_text())
    manifest = json.loads((Path(result["output_dir"]) / "module1_manifest.json").read_text())
    assert ws["world_viability"] == "STERILE_WORLD"
    assert manifest["nudges_applied"]
    assert raw["planet"]["element_abundances"] == original_abundances
    assert set(raw["planet"]["element_abundances"]) == {"He", "Ne"}

def test_multiple_moons_and_tidal_lock_are_finite():
    raw = {"world_id": "tidal_test", "seed": 12, "star": {"luminosity_solar": 1.0},
           "planet": {"mass_earth": 1.0, "radius_earth": 1.0, "orbital_au": 1.0,
                      "tidally_locked": True, "axial_tilt_deg": 8.0},
           "cycle_triggers": {"rotation_hours": 100.0, "orbital_period_hours": 8760.0},
           "moons": [{"mass_ratio": 0.01, "orbital_distance_earth_moon": 1.0},
                     {"mass_ratio": 0.002, "orbital_distance_earth_moon": 2.0}]}
    p = _physics(WorldGenerationConfig.from_dict(raw))
    assert p["moon_count"] == 2 and p["tidal_heating_index"] > 0
    assert p["tidally_locked"] is True
    assert math.isfinite(p["solar_cycle_hours"]) and p["solar_cycle_hours"] > 0

def test_solvent_mask_never_marks_zero_depth_cells(six_world_outputs):
    for output in six_world_outputs.values():
        with np.load(output / "world_geography_grid.npz") as grid:
            mask = grid["solvent_mask"].astype(bool)
            depth = grid["solvent_depth_m"]
            assert np.all(depth[mask] > 1.0)
            assert np.all(~mask[depth <= 1.0])


def test_young_planet_gets_age_limited_abiotic_timeline(tmp_path, configs, m0_snapshot, m0_data, allow_test_world_generation):
    raw = dict(configs["earth_prime"])
    raw["host_star_age_myr"] = 1000.0
    raw["planet_age_myr"] = 1000.0
    result = generate_world(
        raw, tmp_path / "young_planet", snapshot=m0_snapshot,
        module0_data_dir=m0_data, grid_override=(24, 48),
    )
    output = Path(result["output_dir"])
    validation = validate_world_output(output)
    assert validation["valid"]
    world = json.loads((output / "world_state.json").read_text())
    assert world["planetary_globals"]["planet_age_myr"] == 1000.0
    assert world["planetary_globals"]["host_star_age_myr"] == 1000.0
    assert world["timescale_summary"]["eon_count"] == 1
    assert world["timescale_summary"]["duration_myr"] == pytest.approx(1000.0)
    assert world["timescale_summary"]["current_period_id"].endswith("present_day_abiotic_envelope_period")
    timeline = read_csv(output / "world_geologic_timescale.csv")
    assert [row["level"] for row in timeline] == ["EON", "ERA", "PERIOD"]
    assert all(row["biotic_realized"].lower() == "false" for row in timeline)
    assert all(float(row["start_myr_bp"]) == pytest.approx(1000.0) for row in timeline)
    assert all(float(row["end_myr_bp"]) == pytest.approx(0.0) for row in timeline)
    assert all(row["boundary_event_id"] == "" for row in timeline)


def test_output_validator_rejects_artifact_tampering(six_world_outputs, tmp_path):
    import shutil
    output = next(iter(six_world_outputs.values()))
    copied = tmp_path / "tampered_output"
    shutil.copytree(output, copied)
    with (copied / "world_state.json").open("a", encoding="utf-8") as stream:
        stream.write(" ")
    with pytest.raises(ValueError, match="SHA-256 mismatch: world_state.json"):
        validate_world_output(copied)


def test_output_validator_checks_array_hash_even_if_archive_hash_is_updated(six_world_outputs, tmp_path):
    import hashlib
    import shutil
    output = next(iter(six_world_outputs.values()))
    copied = tmp_path / "tampered_array"
    shutil.copytree(output, copied)
    archive = copied / "world_geography_grid.npz"
    with np.load(archive, allow_pickle=False) as loaded:
        arrays = {name: loaded[name] for name in loaded.files}
    arrays["temp_day_map"] = arrays["temp_day_map"].copy()
    arrays["temp_day_map"][0, 0] += 0.5
    with archive.open("wb") as stream:
        np.savez_compressed(stream, **arrays)
    manifest_path = copied / "module1_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    record = next(item for item in manifest["files"] if item["path"] == "world_geography_grid.npz")
    record["bytes"] = archive.stat().st_size
    record["sha256"] = hashlib.sha256(archive.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Grid array SHA-256 mismatch: temp_day_map"):
        validate_world_output(copied)


def test_staged_output_promotion_restores_previous_output_on_rename_failure(tmp_path, monkeypatch):
    from module1_world_engine.worldgen import _promote_staged_output
    output = tmp_path / "world"
    stage = tmp_path / "world.staging"
    output.mkdir()
    stage.mkdir()
    (output / "marker.txt").write_text("previous")
    (stage / "marker.txt").write_text("new")
    original_rename = Path.rename

    def fail_stage_rename(self, target):
        if self == stage:
            raise OSError("simulated stage promotion failure")
        return original_rename(self, target)

    monkeypatch.setattr(Path, "rename", fail_stage_rename)
    with pytest.raises(OSError, match="simulated stage promotion failure"):
        _promote_staged_output(stage, output)
    assert (output / "marker.txt").read_text() == "previous"
    assert not stage.exists()
    assert not (tmp_path / "world.previous").exists()


def test_subsurface_solvent_depth_is_local_and_zero_without_local_solvent(six_world_outputs):
    for output in six_world_outputs.values():
        world = json.loads((output / "world_state.json").read_text(encoding="utf-8"))
        for biome in world["biomes"]:
            if biome["vertical_layer"] != "SUBSURFACE":
                continue
            if not biome["solvent_id"]:
                assert biome["solvent_depth_ratio"] == 0.0
            else:
                assert 0.0 < biome["solvent_depth_ratio"] <= 1.0


def test_public_world_generation_api_requires_signed_review_before_writing(tmp_path):
    from genosx_core.executor import CapabilityExecutionError
    from module1_world_engine.v3_engine import generate_world as protected_generate_world

    output = tmp_path / "unapproved-world"
    with pytest.raises(CapabilityExecutionError, match="production-readiness approval"):
        protected_generate_world(
            {"world_id": "blocked", "seed": 1, "planet": {"mass_earth": 1.0, "radius_earth": 1.0}},
            output,
        )
    assert not output.exists()


def test_public_multi_world_generation_api_requires_signed_review(tmp_path):
    from genosx_core.executor import CapabilityExecutionError
    from module1_world_engine.worldgen import generate_many

    output = tmp_path / "unapproved-batch"
    with pytest.raises(CapabilityExecutionError, match="production-readiness approval"):
        generate_many(
            [{"world_id": "blocked", "seed": 1}],
            output,
            module0_data_dir=tmp_path,
        )
    assert not output.exists()


def test_internal_world_generation_kernel_cannot_bypass_production_approval(tmp_path):
    from genosx_core.executor import CapabilityExecutionError
    from module1_world_engine.worldgen import _generate_world_impl

    output = tmp_path / "unapproved-internal-kernel"
    with pytest.raises(CapabilityExecutionError, match="production-readiness approval"):
        _generate_world_impl(
            {"world_id": "blocked-internal", "seed": 1,
             "planet": {"mass_earth": 1.0, "radius_earth": 1.0}},
            output,
        )
    assert not output.exists()


def test_public_world_generation_rejects_output_inside_checkout(tmp_path, allow_test_world_generation):
    repository = Path(__file__).resolve().parents[3]
    output = repository / "outputs" / "must-not-be-created"
    with pytest.raises(ValueError, match="outside the GenosX source checkout"):
        generate_world(
            {"world_id": "blocked-path", "seed": 1},
            output,
            production_approval={"test_fixture": True},
        )
    assert not output.exists()
