from __future__ import annotations

import math

import json
from pathlib import Path

import pytest

from module1_world_engine.ensemble_statistics import (
    summarize_ensemble,
    write_ensemble_artifacts,
)


def sample_systems():
    return [
        {
            "system_id": "s1", "seed": 11,
            "star": {"mass_solar": 1.0, "age_myr": 4500.0},
            "disk": {"initial_mass_solar": 0.03, "solid_mass_earth": 99.0,
                     "metallicity_dex": 0.0, "lifetime_myr": 3.0,
                     "characteristic_radius_au": 50.0},
            "planets": [
                {"planet_id": "s1p1", "mass_earth": 1.0, "radius_earth": 1.0, "orbital_au": 1.0},
                {"planet_id": "s1p2", "mass_earth": 2.0, "radius_earth": 1.2, "orbital_au": 2.0},
            ],
        },
        {
            "system_id": "s2", "seed": 12,
            "star": {"mass_solar": 0.8, "age_myr": 2000.0},
            "disk": {"initial_mass_solar": 0.01, "solid_mass_earth": 20.0,
                     "metallicity_dex": -0.2, "lifetime_myr": 1.5,
                     "characteristic_radius_au": 30.0},
            "planets": [],
        },
        {
            "system_id": "s3", "seed": 13,
            "star": {"mass_solar": 1.2, "age_myr": 7000.0},
            "disk": {"initial_mass_solar": 0.06, "solid_mass_earth": 150.0,
                     "metallicity_dex": 0.3, "lifetime_myr": 5.0,
                     "characteristic_radius_au": 80.0},
            "planets": [
                {"planet_id": "s3p1", "mass_earth": 0.5, "radius_earth": 0.8, "orbital_au": 0.5},
            ],
        },
    ]


def test_ev03_counts_zero_planet_systems_and_separates_weighting():
    result = summarize_ensemble(
        sample_systems(), root_seed=44, configuration_sha256="abc",
        bootstrap_seed=7, bootstrap_replicates=100,
    )
    assert result["system_count"] == 3
    assert result["planet_count"] == 3
    assert result["zero_planet_systems"] == 1
    assert result["zero_planet_fraction"] == pytest.approx(1 / 3)
    assert result["multiplicity_distribution_system_weighted"] == {"0": 1, "1": 1, "2": 1}
    assert result["multiplicity_probability_distribution_system_weighted"] == {
        "0": pytest.approx(1/3), "1": pytest.approx(1/3), "2": pytest.approx(1/3)
    }
    assert result["system_weighted"]["planets_per_system"]["sample_count"] == 3
    assert result["planet_weighted"]["planet_mass_earth"]["sample_count"] == 3
    assert result["system_weighted"]["stellar_age_myr"]["sample_count"] == 3
    assert result["system_weighted"]["disk_characteristic_radius_au"]["sample_count"] == 3
    assert result["quality"]["calibrated_occurrence_claim_permitted"] is False


def test_ev03_is_deterministic_for_fixed_seed_and_configuration():
    args = dict(root_seed=44, configuration_sha256="abc", bootstrap_seed=9, bootstrap_replicates=100)
    a = summarize_ensemble(sample_systems(), **args)
    b = summarize_ensemble(sample_systems(), **args)
    assert a == b


def test_ev03_correlations_are_reported_without_causal_claims():
    result = summarize_ensemble(
        sample_systems(), root_seed=44, configuration_sha256="abc",
        bootstrap_replicates=20,
    )
    assert "disk_mass_solar" in result["system_level_correlations"]
    assert result["system_level_correlations"]["disk_mass_solar"]["planet_count"]["spearman"] is not None
    assert result["system_level_correlations_pearson"]["disk_mass_solar"]["planet_count"]["coefficient"] is not None
    assert result["system_level_correlations"]["disk_mass_solar"]["planet_count"]["sample_count"] == 3
    assert result["limitations"]


def test_ev03_rejects_duplicate_ids_and_invalid_planet_values():
    rows = sample_systems()
    with pytest.raises(ValueError, match="duplicated"):
        summarize_ensemble([rows[0], rows[0]], root_seed=1, configuration_sha256="x")
    rows[0]["planets"][0]["mass_earth"] = 0
    with pytest.raises(ValueError, match="non-positive"):
        summarize_ensemble(rows, root_seed=1, configuration_sha256="x")


def test_ev03_artifacts_are_written_with_hashes_and_relative_names(tmp_path):
    summary = summarize_ensemble(
        sample_systems(), root_seed=5, configuration_sha256="cfg",
        bootstrap_replicates=10,
    )
    manifest = write_ensemble_artifacts(summary, tmp_path)
    assert set(manifest["artifacts"]) == {
        "systems.jsonl", "ensemble_summary.json", "ensemble_diagnostics.json"
    }
    assert all(Path(item["path"]).name == item["path"] for item in manifest["artifacts"].values())
    assert json.loads((tmp_path / "ensemble_summary.json").read_text())["system_count"] == 3
    assert len((tmp_path / "systems.jsonl").read_text().splitlines()) == 3


def test_repository_root_discovery_uses_config_ancestors_and_not_fixed_depth(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from module1_world_engine import pipeline

    repo_root = Path(__file__).resolve().parents[3]
    config_path = repo_root / "fixtures" / "generation" / "default.json"
    monkeypatch.chdir(tmp_path)
    assert pipeline.discover_repository_root(config_path) == repo_root

    # Exercise run_pipeline with the actual default config, but replace the
    # production generator and registry bootstrap so no world/system batch runs.
    settings = json.loads(config_path.read_text(encoding="utf-8"))
    settings["output_dir"] = str(tmp_path / "pipeline-output")
    snapshot = SimpleNamespace(
        s0a=SimpleNamespace(schema_version="0A.3.0"),
        s0b=SimpleNamespace(schema_version="0B.3.0"),
        s0c=SimpleNamespace(schema_version="0C.3.0"),
        s0d=SimpleNamespace(schema_version="0D.1.0"),
        s0e=SimpleNamespace(schema_version="0E.3.0"),
        s0f=SimpleNamespace(schema_version="0F.1.0"),
    )
    class FakeExecutor:
        def __init__(self, registry):
            pass

        def validate_production_approval(self, approval, expected_commit_sha=None):
            return {"signature_verified": True, "reviewed_commit_sha": expected_commit_sha}

        def execute(self, capability_id, inputs, *, context=None, version=None, approval=None, expected_commit_sha=None):
            if capability_id == "module0.snapshot.load_live":
                return {"snapshot": snapshot}
            if capability_id == "module1.systems.generate":
                return {"generation_manifest": {"status": "completed"}}
            raise AssertionError(f"unexpected capability: {capability_id}")

    from genosx_core.pee import InMemoryArtifactRegistrar

    class TestArtifactRegistrar(InMemoryArtifactRegistrar):
        deployment_trust_anchor_verified = True
        require_signatures = True

        def ensure_signing_ready(self):
            return "test-only ephemeral registrar; not production SAR"

    monkeypatch.setattr(
        pipeline, "SQLiteArtifactRegistrar",
        lambda *args, **kwargs: TestArtifactRegistrar(),
    )
    monkeypatch.setattr(pipeline, "CapabilityExecutor", FakeExecutor)
    monkeypatch.setattr(
        pipeline, "verify_production_readiness_approval",
        lambda approval, expected_commit_sha=None, repo_root=None: {
            "reviewer": "claude", "decision": "production_ready",
            "reviewed_commit_sha": "c" * 40,
            "review_reference": "test-only pipeline fixture",
            "reviewed_at": "2026-12-28T00:00:00Z",
            "signature_algorithm": "ed25519", "signature": "A" * 88,
            "public_key_sha256": "d" * 64,
            "running_commit_sha": "c" * 40,
            "working_tree_clean": True, "signature_verified": True,
        },
    )
    result = pipeline.run_pipeline(settings, config_path=config_path)
    assert result["status"] == "completed"
    assert result["module_results"]["1"]["status"] == "completed"


def test_sky_catalogue_has_reproducible_positions_photometry_and_namespaced_ids():
    from module1_world_engine.sky_catalogue import build_sky_catalogue

    formation = {
        "limits": {"max_systems": 10},
        "star": {"mass_solar_min": 0.8, "mass_solar_max": 1.2},
        "disk": {
            "mass_ratio_min": 0.03, "mass_ratio_max": 0.03,
            "dust_to_gas_ratio": 0.01,
            "characteristic_radius_median_au": 50.0,
            "characteristic_radius_log_sigma": 0.0,
            "characteristic_radius_min_au": 50.0,
            "characteristic_radius_max_au": 50.0,
            "lifetime_median_myr": 3.0, "lifetime_log_sigma": 0.0,
            "lifetime_min_myr": 3.0, "lifetime_max_myr": 3.0,
        },
        "population": {"migration_log_sigma": 0.08},
        "sky_catalogue": {"distance_pc_min": 20.0, "distance_pc_max": 500.0},
    }
    first = build_sky_catalogue(count=3, root_seed=78, formation_settings=formation)
    second = build_sky_catalogue(count=3, root_seed=78, formation_settings=formation)
    assert first == second
    assert first["full_world_generation_count"] == 0
    for system in first["systems"]:
        assert system["system_id"].startswith("sky_")
        assert system["source_system_id"] != system["system_id"]
        obs = system["sky_observables"]
        xyz = obs["sky_position_pc"]
        distance = (xyz["x"]**2 + xyz["y"]**2 + xyz["z"]**2) ** 0.5
        assert distance == pytest.approx(obs["distance_pc"])
        assert 20.0 <= distance <= 500.0
        assert obs["parallax_mas"] == pytest.approx(1000.0 / distance)
        assert all(math.isfinite(obs[key]) for key in (
            "apparent_magnitude_v_proxy", "absolute_magnitude_v_proxy",
            "color_index_bv_proxy", "effective_temperature_K_proxy",
        ))



def test_ev03_reports_strata_audit_failures_and_keeps_all_systems_in_denominators():
    rows = sample_systems()
    audits = [
        {"system_id": "s1", "embryo_mass_ledger_complete": True, "status": "passed"},
        {"system_id": "s2", "embryo_mass_ledger_complete": False, "status": "incomplete"},
        {"system_id": "s3", "embryo_mass_ledger_complete": True, "status": "passed"},
    ]
    result = summarize_ensemble(
        rows, root_seed=8, configuration_sha256="cfg",
        bootstrap_replicates=20, audit_results=audits,
    )
    assert result["system_count"] == 3
    assert result["sample_accounting"]["systems"] == {
        "input_count": 3, "included_count": 3, "missing_count": 0, "excluded_count": 0
    }
    assert result["system_level_correlations_pearson"]["disk_mass_solar"]["planet_count"]["sample_count"] == 3
    assert result["quality"]["audited_system_count"] == 3
    assert result["quality"]["audit_failure_or_incomplete_count"] == 1
    assert result["quality"]["excluded_system_count"] == 0
    assert result["quality"]["statistics_are_not_conditioned_on_audit_success"] is True
    for predictor in ("star_mass_solar", "metallicity_dex", "disk_mass_solar", "disk_lifetime_myr"):
        groups = result["stratified_system_summaries"][predictor]
        assert sum(group["sample_count"] for group in groups) == 3


def test_ev03_rejects_audit_records_for_unknown_or_duplicate_systems():
    with pytest.raises(ValueError, match="unknown systems"):
        summarize_ensemble(
            sample_systems(), root_seed=1, configuration_sha256="cfg",
            audit_results=[{"system_id": "missing", "embryo_mass_ledger_complete": False}],
        )
    duplicate = [
        {"system_id": "s1", "embryo_mass_ledger_complete": True},
        {"system_id": "s1", "embryo_mass_ledger_complete": False},
    ]
    with pytest.raises(ValueError, match="duplicated"):
        summarize_ensemble(
            sample_systems(), root_seed=1, configuration_sha256="cfg",
            audit_results=duplicate,
        )


def test_ev03_small_end_to_end_experiment_writes_complete_manifest(tmp_path):
    from module1_world_engine.ensemble_statistics import run_ensemble_experiment

    manifest = run_ensemble_experiment(
        count=3, root_seed=222, formation_settings={
            "limits": {"max_systems": 5},
            "star": {"mass_solar_min": 0.9, "mass_solar_max": 1.1},
            "disk": {
                "mass_ratio_min": 0.03, "mass_ratio_max": 0.03,
                "dust_to_gas_ratio": 0.01,
                "characteristic_radius_median_au": 50.0,
                "characteristic_radius_log_sigma": 0.0,
                "characteristic_radius_min_au": 50.0,
                "characteristic_radius_max_au": 50.0,
                "lifetime_median_myr": 3.0, "lifetime_log_sigma": 0.0,
                "lifetime_min_myr": 3.0, "lifetime_max_myr": 3.0,
            },
            "population": {"migration_log_sigma": 0.08},
        }, output_dir=tmp_path, bootstrap_replicates=20, bootstrap_seed=9,
    )
    assert manifest["milestone"] == "EV-03"
    assert manifest["system_count"] == 3
    assert manifest["bootstrap_seed"] == 9
    assert len(manifest["system_seeds"]) == 3
    assert (tmp_path / "ensemble_manifest.json").exists()
    saved_manifest = json.loads((tmp_path / "ensemble_manifest.json").read_text())
    assert saved_manifest["bootstrap_seed"] == 9
    assert saved_manifest["schema_version"] == "1.1"
    assert saved_manifest["artifact_verification"]["status"] == "verified"
    assert saved_manifest["formation_settings"]["limits"]["max_systems"] == 5
    import jsonschema
    schema_dir = Path(__file__).resolve().parents[1] / "schemas"
    jsonschema.validate(
        saved_manifest,
        json.loads((schema_dir / "ensemble_manifest.schema.json").read_text()),
    )
    summary_payload = json.loads((tmp_path / "ensemble_summary.json").read_text())
    jsonschema.validate(
        summary_payload,
        json.loads((schema_dir / "ensemble_summary.schema.json").read_text()),
    )
    assert summary_payload["schema_version"] == "1.1"
    assert summary_payload["sample_size_interpretation"] == "exploratory_small_sample"
    assert summary_payload["statistical_methods"]["quantiles"] == "linear_interpolation_type_7"
    assert len(saved_manifest["system_seeds"]) == 3
    assert set(saved_manifest["artifacts"]) == {
        "systems.jsonl", "ensemble_summary.json", "ensemble_diagnostics.json"
    }
    assert (tmp_path / "ensemble_summary.json").exists()
    assert (tmp_path / "ensemble_diagnostics.json").exists()
    assert len((tmp_path / "systems.jsonl").read_text().splitlines()) == 3



def test_documented_ev03_cli_smoke_command(tmp_path, monkeypatch, capsys):
    import sys
    from module1_world_engine import ensemble_statistics

    repo_root = Path(__file__).resolve().parents[3]
    fixture = repo_root / "fixtures" / "ensemble" / "ev03_smoke_formation.json"
    output = tmp_path / "ev03-cli"
    monkeypatch.setattr(sys, "argv", [
        "module1_world_engine.ensemble_statistics",
        "--count", "3", "--seed", "222",
        "--bootstrap-seed", "9", "--bootstrap-replicates", "20",
        "--formation-json", str(fixture), "--output", str(output),
    ])
    ensemble_statistics.main()
    printed = json.loads(capsys.readouterr().out)
    saved = json.loads((output / "ensemble_manifest.json").read_text())
    assert printed["milestone"] == "EV-03"
    assert saved["system_count"] == 3
    assert len((output / "systems.jsonl").read_text().splitlines()) == 3


def test_ev03_audit_status_preserves_pass_failed_incomplete_and_not_run():
    result = summarize_ensemble(
        sample_systems(), root_seed=4, configuration_sha256="cfg",
        bootstrap_replicates=10,
        audit_results=[
            {"system_id": "s1", "status": "passed", "embryo_mass_ledger_complete": True},
            {"system_id": "s2", "status": "failed", "embryo_mass_ledger_complete": False, "error": "audit exploded"},
        ],
    )
    records = {row["system_id"]: row for row in result["system_records"]}
    assert records["s1"]["audit_status"] == "passed"
    assert records["s2"]["audit_status"] == "failed"
    assert records["s3"]["audit_status"] == "not_run"
    assert result["quality"]["audit_passed_count"] == 1
    assert result["quality"]["audit_failed_count"] == 1
    assert result["quality"]["audit_not_run_count"] == 1
    assert result["quality"]["audit_failure_or_incomplete_count"] == 1


def test_ev03_spearman_uses_average_ranks_for_ties():
    from module1_world_engine.ensemble_statistics import _average_ranks, _spearman
    assert _average_ranks([10.0, 10.0, 20.0, 30.0]) == [1.5, 1.5, 3.0, 4.0]
    assert _spearman([1.0, 2.0, 2.0, 4.0], [4.0, 3.0, 3.0, 1.0]) == pytest.approx(-1.0)


def test_ev03_artifact_verifier_detects_tampering_and_missing_files(tmp_path):
    from module1_world_engine.ensemble_statistics import verify_ensemble_artifacts
    summary = summarize_ensemble(
        sample_systems(), root_seed=5, configuration_sha256="cfg",
        bootstrap_replicates=10,
    )
    write_ensemble_artifacts(summary, tmp_path)
    assert verify_ensemble_artifacts(tmp_path)["status"] == "verified"
    target = tmp_path / "systems.jsonl"
    target.write_text(target.read_text() + "{}\\n")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        verify_ensemble_artifacts(tmp_path)
    target.unlink()
    with pytest.raises(FileNotFoundError, match="missing"):
        verify_ensemble_artifacts(tmp_path)


def test_ev03_artifact_verifier_rejects_path_traversal(tmp_path):
    from module1_world_engine.ensemble_statistics import verify_ensemble_artifacts
    manifest = {
        "artifacts": {
            "escape": {"path": "../outside.json", "sha256": "0" * 64, "size_bytes": 0}
        }
    }
    (tmp_path / "ensemble_manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="unsafe artifact path"):
        verify_ensemble_artifacts(tmp_path)


def test_ev03_rejects_invalid_count_before_generator_invocation(monkeypatch, tmp_path):
    from module1_world_engine import system_generation, ensemble_statistics
    called = False
    def forbidden(**kwargs):
        nonlocal called
        called = True
        raise AssertionError("generator must not run")
    monkeypatch.setattr(system_generation, "generate_system_population", forbidden)
    with pytest.raises(ValueError, match="positive integer"):
        ensemble_statistics.run_ensemble_experiment(
            count=0, root_seed=1, formation_settings={}, output_dir=tmp_path
        )
    assert called is False


def test_ev03_reports_population_generator_failure_without_false_manifest(monkeypatch, tmp_path):
    from module1_world_engine import system_generation, ensemble_statistics
    def fail(**kwargs):
        raise ValueError("synthetic generator failure")
    monkeypatch.setattr(system_generation, "generate_system_population", fail)
    with pytest.raises(RuntimeError, match="requested_system_count=3"):
        ensemble_statistics.run_ensemble_experiment(
            count=3, root_seed=17, formation_settings={"limits": {"max_systems": 5}},
            output_dir=tmp_path,
        )
    assert not (tmp_path / "ensemble_manifest.json").exists()
    failure = json.loads((tmp_path / "ev03_generation_failure.json").read_text())
    assert failure["status"] == "population_generation_failed"
    assert failure["requested_system_count"] == 3
    assert failure["failed_generation_count"] == 3
    assert failure["statistics_emitted"] is False


def test_ev03_rejects_requested_count_above_configured_limit(monkeypatch, tmp_path):
    from module1_world_engine import system_generation, ensemble_statistics
    def forbidden(**kwargs):
        raise AssertionError("generator must not run")
    monkeypatch.setattr(system_generation, "generate_system_population", forbidden)
    with pytest.raises(ValueError, match="exceeds formation limit"):
        ensemble_statistics.run_ensemble_experiment(
            count=6, root_seed=17, formation_settings={"limits": {"max_systems": 5}},
            output_dir=tmp_path,
        )


def test_ev03_rejects_generator_return_count_mismatch(monkeypatch, tmp_path):
    from module1_world_engine import system_generation, ensemble_statistics
    monkeypatch.setattr(system_generation, "generate_system_population", lambda **kwargs: [])
    with pytest.raises(RuntimeError, match="returned 0 systems for 3 requested"):
        ensemble_statistics.run_ensemble_experiment(
            count=3, root_seed=18, formation_settings={"limits": {"max_systems": 5}},
            output_dir=tmp_path,
        )
    assert not (tmp_path / "ensemble_manifest.json").exists()


def test_ev03_rejects_invalid_bootstrap_replicates_before_generation(monkeypatch, tmp_path):
    from module1_world_engine import system_generation, ensemble_statistics
    called = False
    def forbidden(**kwargs):
        nonlocal called
        called = True
        raise AssertionError("generator must not run")
    monkeypatch.setattr(system_generation, "generate_system_population", forbidden)
    with pytest.raises(ValueError, match="bootstrap_replicates"):
        ensemble_statistics.run_ensemble_experiment(
            count=3, root_seed=18, formation_settings={"limits": {"max_systems": 5}},
            output_dir=tmp_path, bootstrap_replicates=0,
        )
    assert called is False


def test_ev03_diagnostic_generation_is_strictly_bounded(tmp_path):
    from module1_world_engine.ensemble_statistics import run_ensemble_experiment

    output = tmp_path / "oversized"
    with pytest.raises(ValueError, match="limited to 50 systems"):
        run_ensemble_experiment(
            count=51, root_seed=9,
            formation_settings={"limits": {"max_systems": 100}},
            output_dir=output,
        )
    assert not output.exists()


def test_sky_catalogue_supports_more_than_preview_ceiling_without_full_worlds(monkeypatch):
    from types import SimpleNamespace
    from module1_world_engine import sky_catalogue

    calls = []
    class Planet:
        planet_id = "p1"
        mass_earth = 1.0
        radius_earth = 1.0
        orbital_au = 1.0

    class System:
        def __init__(self, index):
            self.system_id = f"system_{index + 1:04d}"
            self.seed = index + 100
            self.star = {"mass_solar": 1.0, "luminosity_solar": 1.0}
            self.disk = {
                "initial_mass_solar": 0.03, "solid_mass_earth": 10.0,
                "metallicity_dex": 0.0, "lifetime_myr": 3.0,
                "characteristic_radius_au": 50.0, "snow_line_au": 2.7,
                "snow_line_solid_enhancement": 2.0,
            }
            self.planets = (Planet(),)

    def fake_generate(*, root_seed, system_index, settings):
        calls.append(system_index)
        return System(system_index)

    monkeypatch.setattr(sky_catalogue, "generate_planetary_system", fake_generate)
    result = sky_catalogue.build_sky_catalogue(
        count=138, root_seed=7, formation_settings={"limits": {"max_systems": 200}},
    )
    assert len(calls) == 138
    assert result["system_count"] == 138
    assert result["full_world_generation_count"] == 0
    assert result["production_generation"] is False
    assert all(row["full_world_generated"] is False for row in result["systems"])


def test_sky_catalogue_rejects_non_integer_and_over_limit_counts():
    from module1_world_engine.sky_catalogue import build_sky_catalogue

    for count in (True, 0, -1, 1.5):
        with pytest.raises(ValueError, match="positive integer"):
            build_sky_catalogue(count=count, root_seed=7, formation_settings={})
    with pytest.raises(ValueError, match="exceeds configured maximum"):
        build_sky_catalogue(
            count=138, root_seed=7, formation_settings={"limits": {"max_systems": 100}},
        )


def test_ev03_rejects_output_inside_checkout_before_generation(monkeypatch):
    from pathlib import Path
    from module1_world_engine import ensemble_statistics

    repository = Path(__file__).resolve().parents[3]
    called = []
    monkeypatch.setattr(
        ensemble_statistics,
        "generate_system_population",
        lambda **kwargs: called.append(kwargs),
        raising=False,
    )
    with pytest.raises(ValueError, match="outside the GenosX source checkout"):
        ensemble_statistics.run_ensemble_experiment(
            count=3,
            root_seed=11,
            formation_settings={"limits": {"max_systems": 10}},
            output_dir=repository / "outputs" / "unsafe-ev03",
            bootstrap_replicates=5,
        )
    assert called == []


def test_ev03_rejects_coerced_seed_limits_and_nonfinite_settings_before_generation(
    monkeypatch, tmp_path
):
    from module1_world_engine import system_generation
    from module1_world_engine.ensemble_statistics import run_ensemble_experiment

    called = []
    monkeypatch.setattr(
        system_generation,
        "generate_system_population",
        lambda **kwargs: called.append(kwargs),
    )
    base = {
        "count": 2,
        "root_seed": 7,
        "formation_settings": {"limits": {"max_systems": 5}},
        "output_dir": tmp_path / "ev03",
        "bootstrap_replicates": 5,
    }
    invalid_cases = [
        ({**base, "root_seed": True}, "root_seed must be a non-negative integer"),
        ({**base, "formation_settings": []}, "formation_settings must be an object"),
        (
            {**base, "formation_settings": {"limits": {"max_systems": True}}},
            "max_systems must be a positive integer",
        ),
        (
            {**base, "formation_settings": {"disk": {"mass_ratio_min": float("nan")}}},
            "finite JSON data",
        ),
        ({**base, "bootstrap_seed": True}, "bootstrap_seed must be a non-negative integer"),
    ]
    for arguments, message in invalid_cases:
        with pytest.raises(ValueError, match=message):
            run_ensemble_experiment(**arguments)
    assert called == []
