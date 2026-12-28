from pathlib import Path
import pytest
from genosx_core import CapabilityExecutionError, CapabilityExecutor, CapabilityRegistry, PayloadValidationError

ROOT = Path(__file__).resolve().parents[2]

@pytest.fixture
def executor():
    return CapabilityExecutor(CapabilityRegistry.load(ROOT / "contracts" / "registry.json"))

def test_executor_invokes_registered_ev01_adapter_and_validates_result(executor):
    result = executor.execute(
        "module1.ev01.catalogue_sizing",
        {"sizing_request": {"canonical_life_enabled_systems": 6}},
        version="1.0.0",
    )
    sizing = result["sizing_result"]
    assert sizing["canonical_life_enabled_systems"] == 6
    assert sizing["full_world_systems"] == 6
    assert sizing["recommended_total_systems"] == 144

def test_executor_blocks_registered_single_system_generator_without_review(executor):
    with pytest.raises(CapabilityExecutionError, match="production-readiness approval"):
        executor.execute(
            "module1.system.generate_single",
            {"request": {"root_seed": 31, "system_index": 0, "settings": {}}},
            version="1.0.0",
        )

def test_executor_rejects_invalid_inputs_before_execution(executor):
    with pytest.raises(PayloadValidationError):
        executor.execute(
            "module1.ev01.catalogue_sizing",
            {"sizing_request": {"canonical_life_enabled_systems": 0}},
        )

def test_executor_rejects_unknown_capabilities(executor):
    with pytest.raises(KeyError):
        executor.execute("module1.not_registered", {})


def test_single_system_adapter_cannot_be_called_around_executor_gate():
    from module1_world_engine.capability_adapters import generate_single_system
    with pytest.raises(CapabilityExecutionError, match="production-readiness approval"):
        generate_single_system(
            inputs={"request": {"root_seed": 1, "system_index": 0, "settings": {}}},
            context={},
        )


def test_ev02_audit_adapter_cannot_be_called_directly_without_review():
    from module1_world_engine.capability_adapters import audit_formation
    with pytest.raises(CapabilityExecutionError, match="production-readiness approval"):
        audit_formation(inputs={}, context={})


def _make_integrity_test_checkout(tmp_path, tracked_files):
    import subprocess

    repository = tmp_path / "integrity-checkout"
    repository.mkdir()
    subprocess.run(["/usr/bin/git", "init", "-q", str(repository)], check=True)
    subprocess.run(
        ["/usr/bin/git", "-C", str(repository), "config", "user.name", "GenosX tests"],
        check=True,
    )
    subprocess.run(
        ["/usr/bin/git", "-C", str(repository), "config", "user.email", "tests@genosx.invalid"],
        check=True,
    )
    for relative, content in tracked_files.items():
        target = repository / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    subprocess.run(["/usr/bin/git", "-C", str(repository), "add", "-A"], check=True)
    subprocess.run(
        ["/usr/bin/git", "-C", str(repository), "commit", "-qm", "integrity fixture"],
        check=True,
    )
    return repository


def test_runtime_integrity_detects_skip_worktree_source_edits(tmp_path):
    import subprocess
    from genosx_core.executor import verify_runtime_code_integrity

    relative = "modules/1_worlds/code/module1_world_engine/engine.py"
    repository = _make_integrity_test_checkout(tmp_path, {relative: "SAFE = True\n"})
    subprocess.run(
        ["/usr/bin/git", "-C", str(repository), "update-index", "--skip-worktree", relative],
        check=True,
    )
    (repository / relative).write_text("SAFE = False\n", encoding="utf-8")
    with pytest.raises(CapabilityExecutionError, match="differs from reviewed HEAD"):
        verify_runtime_code_integrity(
            repository, require_immutable_runtime=False, validate_loaded_packages=False
        )


def test_runtime_integrity_detects_ignored_python_injection(tmp_path):
    from genosx_core.executor import verify_runtime_code_integrity

    tracked = "modules/1_worlds/code/module1_world_engine/__init__.py"
    repository = _make_integrity_test_checkout(tmp_path, {tracked: ""})
    exclude = repository / ".git" / "info" / "exclude"
    exclude.write_text(
        "modules/1_worlds/code/module1_world_engine/sitecustomize.py\n",
        encoding="utf-8",
    )
    injected = repository / "modules/1_worlds/code/module1_world_engine/sitecustomize.py"
    injected.write_text("INJECTED = True\n", encoding="utf-8")
    with pytest.raises(CapabilityExecutionError, match="Untracked Python source"):
        verify_runtime_code_integrity(
            repository, require_immutable_runtime=False, validate_loaded_packages=False
        )


def test_runtime_integrity_rejects_genosx_package_loaded_from_foreign_path(monkeypatch):
    import sys
    from types import ModuleType
    from genosx_core.executor import verify_runtime_code_integrity

    foreign = ModuleType("module1_world_engine")
    foreign.__file__ = "/tmp/foreign/module1_world_engine/__init__.py"
    monkeypatch.setitem(sys.modules, "module1_world_engine", foreign)
    repository = Path(__file__).resolve().parents[2]
    with pytest.raises(CapabilityExecutionError, match="imported from outside"):
        verify_runtime_code_integrity(repository, require_immutable_runtime=False)


def test_runtime_integrity_detects_root_level_ignored_python_shadowing(tmp_path):
    from genosx_core.executor import verify_runtime_code_integrity

    repository = _make_integrity_test_checkout(
        tmp_path, {"core/genosx_core/__init__.py": ""}
    )
    exclude = repository / ".git" / "info" / "exclude"
    exclude.write_text("genosx_core.py\n", encoding="utf-8")
    injected = repository / "genosx_core.py"
    injected.write_text("INJECTED = True\n", encoding="utf-8")
    with pytest.raises(CapabilityExecutionError, match="Untracked Python source"):
        verify_runtime_code_integrity(
            repository, require_immutable_runtime=False, validate_loaded_packages=False
        )


def test_executor_runs_ev05_continuum_observation_with_contract_validation(executor):
    result = executor.execute(
        "module1.ev05.lupus_continuum_observation",
        {
            "observation_request": {
                "seed": 0,
                "calibration_standard_normal": 0.5,
                "targets": [
                    {
                        "target_id": "synthetic-disk",
                        "observed_by_alma": True,
                        "dust_mass_earth": 10.0,
                        "distance_pc": 150.0,
                        "rms_mjy_per_beam": 0.05,
                    },
                    {
                        "target_id": "parent-only",
                        "observed_by_alma": False,
                    },
                ],
            }
        },
        version="1.0.0",
    )
    observation = result["observation_result"]
    assert observation["operator_id"] == "lupus_2016_890um_continuum"
    assert observation["sample_accounting"]["parent_target_count"] == 2
    assert observation["sample_accounting"]["observed_target_count"] == 1
    assert observation["sample_accounting"]["not_observed_target_count"] == 1
    assert observation["targets"][1]["detection_status"] == "not_observed"
    assert observation["not_calibration"]


def test_ev05_capability_rejects_observed_target_without_rms_or_distance(executor):
    with pytest.raises(PayloadValidationError):
        executor.execute(
            "module1.ev05.lupus_continuum_observation",
            {
                "observation_request": {
                    "seed": 2,
                    "targets": [
                        {
                            "target_id": "incomplete",
                            "observed_by_alma": True,
                            "dust_mass_earth": 1.0,
                        }
                    ],
                }
            },
            version="1.0.0",
        )


def test_executor_runs_kepler_dr25_operator_and_validates_result(executor):
    result = executor.execute(
        "module1.ev05.kepler_dr25_transit_observation",
        {
            "observation_request": {
                "seed": 1,
                "data_release": "Q1-Q17 DR25",
                "planets": [
                    {
                        "target_id": "synthetic-kepler-target",
                        "planet_id": "synthetic-short-period-planet",
                        "stellar_radius_solar": 1.0,
                        "planet_radius_earth": 1.0,
                        "semimajor_axis_au": 0.02,
                        "orbital_period_days": 1.03,
                        "dr25_pipeline_completeness_probability": 1.0,
                        "completeness_model_id": "NASA-KeplerPORTs-KSCI-19111-002",
                        "completeness_input_manifest_sha256": "b" * 64,
                        "candidate_reliability_probability": 0.9,
                        "candidate_reliability_source": "synthetic capability fixture",
                    }
                ],
            }
        },
        version="1.0.0",
    )
    observation = result["observation_result"]
    row = observation["targets_and_planets"][0]
    assert row["detected"] is True
    assert row["candidate_reliability_probability"] == pytest.approx(0.9)
    assert row["detection_probability"] == pytest.approx(
        row["geometric_transit_probability"]
    )


def test_kepler_dr25_capability_rejects_invalid_recovery_probability(executor):
    with pytest.raises(PayloadValidationError):
        executor.execute(
            "module1.ev05.kepler_dr25_transit_observation",
            {
                "observation_request": {
                    "seed": 1,
                    "planets": [
                        {
                            "target_id": "t",
                            "planet_id": "p",
                            "stellar_radius_solar": 1.0,
                            "planet_radius_earth": 1.0,
                            "semimajor_axis_au": 1.0,
                            "orbital_period_days": 365.25,
                            "dr25_pipeline_completeness_probability": 1.1,
                            "completeness_model_id": "NASA-KeplerPORTs-KSCI-19111-002",
                            "completeness_input_manifest_sha256": "c" * 64,
                        }
                    ],
                }
            },
            version="1.0.0",
        )


def test_kepler_dr25_capability_requires_completeness_provenance(executor):
    with pytest.raises(PayloadValidationError):
        executor.execute(
            "module1.ev05.kepler_dr25_transit_observation",
            {
                "observation_request": {
                    "seed": 3,
                    "planets": [
                        {
                            "target_id": "t",
                            "planet_id": "p",
                            "stellar_radius_solar": 1.0,
                            "planet_radius_earth": 1.0,
                            "semimajor_axis_au": 1.0,
                            "orbital_period_days": 365.25,
                            "dr25_pipeline_completeness_probability": 0.7,
                            "completeness_model_id": "NASA-KeplerPORTs-KSCI-19111-002",
                        }
                    ],
                }
            },
            version="1.0.0",
        )


def test_executor_runs_bounded_ev07_formation_mesh_sensitivity(executor):
    config = {
        "limits": {"max_systems": 6},
        "star": {"mass_solar_min": 0.8, "mass_solar_max": 1.2},
        "disk": {
            "mass_ratio_min": 0.03,
            "mass_ratio_max": 0.03,
            "dust_to_gas_ratio": 0.01,
            "characteristic_radius_median_au": 50.0,
            "characteristic_radius_log_sigma": 0.0,
            "characteristic_radius_min_au": 50.0,
            "characteristic_radius_max_au": 50.0,
            "lifetime_median_myr": 3.0,
            "lifetime_log_sigma": 0.0,
            "lifetime_min_myr": 3.0,
            "lifetime_max_myr": 3.0,
            "radial_resolution_log": 0.14,
        },
        "population": {"migration_log_sigma": 0.08},
    }
    result = executor.execute(
        "module1.ev07.formation_mesh_sensitivity",
        {
            "sensitivity_request": {
                "root_seed": 41,
                "count": 6,
                "settings": config,
                "formation_resolution_log_values": [0.28, 0.14, 0.07],
            }
        },
        version="1.0.0",
    )
    diagnostic = result["formation_mesh_sensitivity"]
    assert diagnostic["analysis_type"] == "formation_mesh_sensitivity"
    assert diagnostic["production_generation"] is False
    assert diagnostic["scientific_convergence_certified"] is False
    assert len(diagnostic["runs"]) == 3


def test_executor_runs_ev04_lupus_ingestion_capability_with_verified_manifest(executor, monkeypatch, tmp_path):
    from module1_world_engine.calibration import fetch_lupus_2016

    digest = "a" * 64
    manifest = {
        "manifest_schema_version": "1.0",
        "catalog_id": "J/ApJ/828/46",
        "paper_doi": "10.3847/0004-637X/828/1/46",
        "retrieved_at_utc": "2026-12-28T12:00:00+00:00",
        "source_urls": {
            "ReadMe": "https://cdsarc.cds.unistra.fr/ftp/J/ApJ/828/46/ReadMe",
            "table1.dat": "https://cdsarc.cds.unistra.fr/ftp/J/ApJ/828/46/table1.dat",
            "table2.dat": "https://cdsarc.cds.unistra.fr/ftp/J/ApJ/828/46/table2.dat",
            "table3.dat": "https://cdsarc.cds.unistra.fr/ftp/J/ApJ/828/46/table3.dat",
        },
        "source_files": [
            {"path": name, "size_bytes": 128, "sha256": digest}
            for name in ("ReadMe", "table1.dat", "table2.dat", "table3.dat")
        ],
        "ingestion_policy": {
            "raw_tables_preserved_without_rewriting": True,
            "limit_flags_preserved": True,
            "signed_continuum_fluxes_preserved": True,
            "unobserved_parent_sample_targets_are_not_nondetections": True,
            "dust_and_gas_masses_are_not_treated_as_direct_disk_masses": True,
            "model_prior_fitting_performed": False,
        },
    }
    verification = {
        "status": "verified",
        "catalog_id": "J/ApJ/828/46",
        "paper_doi": "10.3847/0004-637X/828/1/46",
        "parent_sample_count": 93,
        "observed_target_count": 89,
        "source_table_row_counts": {
            "table1.dat": 93, "table2.dat": 89, "table3.dat": 89,
        },
        "detection_counts": {
            "continuum_3sigma": 62, "f13co": 36, "c18o": 11,
        },
        "source_table_sha256": {
            "table1.dat": digest, "table2.dat": digest, "table3.dat": digest,
        },
    }
    calls = []
    monkeypatch.setattr(
        fetch_lupus_2016,
        "download_lupus_2016_catalog",
        lambda destination, timeout_seconds: calls.append((str(destination), timeout_seconds)) or manifest,
    )
    monkeypatch.setattr(
        fetch_lupus_2016,
        "verify_lupus_2016_dataset",
        lambda destination: verification,
    )
    destination = tmp_path / "lupus-source"
    result = executor.execute(
        "module1.ev04.lupus_catalog.ingest",
        {"ingestion_request": {
            "destination_directory": str(destination),
            "timeout_seconds": 12.0,
        }},
        version="1.0.0",
    )
    ingestion = result["ingestion_result"]
    assert ingestion["status"] == "verified"
    assert ingestion["verification"]["parent_sample_count"] == 93
    assert ingestion["verification"]["observed_target_count"] == 89
    assert ingestion["verification"]["detection_counts"] == {
        "continuum_3sigma": 62, "f13co": 36, "c18o": 11,
    }
    assert calls == [(str(destination), 12.0)]
