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


def _valid_kepler_dr25_product(tmp_path):
    import hashlib
    from module1_world_engine.calibration.kepler_dr25 import (
        compute_kepler_dr25_contour_sha256,
        compute_kepler_dr25_product_manifest_sha256,
        KEPLERPORTS_SCRIPT_BLOB_SHA,
    )

    target_id = "3429335"
    data_root = tmp_path / "kepler-dr25-assets"
    data_root.mkdir(parents=True)
    assets = [
        ("window_function_fits", f"kplr{int(target_id):09d}_dr25_window.fits"),
        ("one_sigma_depth_fits", f"kplr{int(target_id):09d}_dr25_onesigdepth.fits"),
        ("detection_efficiency_hdf5", "detectEffData_alpha12_02272017.h5"),
        ("detection_efficiency_base_ascii", "detectEffData_alpha_base_02272017.txt"),
        ("detection_efficiency_cdpp_slopes_ascii", "detectEffData_alpha12_SlopeLongShort_02272017.txt"),
    ]
    source_assets = []
    for index, (role, filename) in enumerate(assets):
        payload = f"test-only placeholder bytes for {role} {index}".encode("utf-8")
        (data_root / filename).write_bytes(payload)
        source_assets.append({
            "role": role,
            "path": filename,
            "size_bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
        })

    contour = {
        "probability_semantics": (
            "pipeline_detection_efficiency_times_window_function; "
            "excludes_geometric_transit_probability"
        ),
        "period_days": [1.0, 10.0],
        "planet_radius_earth": [1.0, 2.0],
        "pipeline_recovery_probability_grid": [
            [0.2, 0.4],
            [0.6, 0.8],
        ],
    }
    contour["contour_sha256"] = compute_kepler_dr25_contour_sha256(contour)
    product = {
        "schema_version": "1.0",
        "product_id": "kic-3429335-dr25-test-product",
        "data_release": "Q1-Q17 DR25",
        "pipeline_version": "SOC 9.3",
        "completeness_model_id": "NASA-KeplerPORTs-KSCI-19111-001",
        "target_id": target_id,
        "software_source": {
            "repository": "https://github.com/nasa/KeplerPORTs",
            "commit_sha": "6770bc14516592f4e502a20d5c67e61d361c050f",
            "source_path": "KeplerPORTs.py",
            "source_blob_sha": "8d8352fdb94471c58a6b36c6cc1061475bfbb633",
        },
        "data_root": str(data_root),
        "source_assets": source_assets,
        "target_parameters": {
            "stellar_radius_solar": 1.0,
            "logg_cgs": 4.437,
            "effective_temperature_K": 5778.0,
            "cdpp_slope_long": -0.3,
            "cdpp_slope_short": -0.2,
            "duty_cycle": 0.92,
            "data_span_days": 1470.0,
            "eccentricity": 0.0,
            "limb_darkening_coefficients": [0.4, 0.2],
        },
        "contour_generation": {
            "function_name": "kepler_single_comp_dr25",
            "numpy_random_seed": 20261228,
            "numpy_version": "1.26.4",
            "scipy_version": "1.13.1",
            "astropy_version": "6.1.0",
            "h5py_version": "3.11.0",
            "software_source_blob_sha": KEPLERPORTS_SCRIPT_BLOB_SHA,
            "period_domain_days": [1.0, 10.0],
            "transit_duration_hours_range": [1.5, 14.99],
            "generated_at_utc": "2026-12-28T13:00:00Z",
        },
        "contour": contour,
    }
    product["product_manifest_sha256"] = compute_kepler_dr25_product_manifest_sha256(product)
    return product


def test_executor_runs_kepler_dr25_operator_with_verified_per_target_contour(executor, tmp_path):
    product = _valid_kepler_dr25_product(tmp_path)
    result = executor.execute(
        "module1.ev05.kepler_dr25_transit_observation",
        {
            "observation_request": {
                "seed": 1,
                "data_release": "Q1-Q17 DR25",
                "completeness_products": [product],
                "planets": [
                    {
                        "target_id": "3429335",
                        "planet_id": "synthetic-short-period-planet",
                        "stellar_radius_solar": 1.0,
                        "planet_radius_earth": 2.0,
                        "semimajor_axis_au": 0.019570707086403155,
                        "orbital_period_days": 1.0,
                        "completeness_product_id": product["product_id"],
                        "candidate_reliability_probability": 0.9,
                        "candidate_reliability_source": "separate synthetic reliability fixture",
                    }
                ],
            }
        },
        version="2.0.0",
    )
    observation = result["observation_result"]
    row = observation["targets_and_planets"][0]
    assert observation["schema_version"] == "2.0"
    assert row["dr25_pipeline_completeness_probability"] == pytest.approx(0.6)
    assert row["completeness_model_id"] == "NASA-KeplerPORTs-KSCI-19111-001"
    assert row["completeness_input_manifest_sha256"] == product["product_manifest_sha256"]
    assert row["completeness_contour_sha256"] == product["contour"]["contour_sha256"]
    assert row["candidate_reliability_probability"] == pytest.approx(0.9)
    assert row["detection_probability"] == pytest.approx(
        row["geometric_transit_probability"] * 0.6
    )


def test_kepler_dr25_operator_rejects_tampered_source_asset(executor, tmp_path):
    from genosx_core import CapabilityExecutionError

    product = _valid_kepler_dr25_product(tmp_path)
    asset = product["source_assets"][0]
    (Path(product["data_root"]) / asset["path"]).write_bytes(b"X" * asset["size_bytes"])
    with pytest.raises(CapabilityExecutionError, match="SHA-256 mismatch"):
        executor.execute(
            "module1.ev05.kepler_dr25_transit_observation",
            {
                "observation_request": {
                    "seed": 2,
                    "completeness_products": [product],
                    "planets": [{
                        "target_id": product["target_id"],
                        "planet_id": "p1",
                        "stellar_radius_solar": 1.0,
                        "planet_radius_earth": 1.5,
                        "semimajor_axis_au": 0.05722509467001106,
                        "orbital_period_days": 5.0,
                        "completeness_product_id": product["product_id"],
                    }],
                }
            },
            version="2.0.0",
        )


def test_kepler_dr25_operator_rejects_target_mismatch_and_contour_extrapolation(executor, tmp_path):
    from genosx_core import CapabilityExecutionError

    product = _valid_kepler_dr25_product(tmp_path)
    with pytest.raises(CapabilityExecutionError, match="does not match completeness product"):
        executor.execute(
            "module1.ev05.kepler_dr25_transit_observation",
            {
                "observation_request": {
                    "seed": 2,
                    "completeness_products": [product],
                    "planets": [{
                        "target_id": "3429336",
                        "planet_id": "wrong-target",
                        "stellar_radius_solar": 1.0,
                        "planet_radius_earth": 1.5,
                        "semimajor_axis_au": 0.05,
                        "orbital_period_days": 5.0,
                        "completeness_product_id": product["product_id"],
                    }],
                }
            },
            version="2.0.0",
        )

    with pytest.raises(CapabilityExecutionError, match="extrapolation is forbidden"):
        executor.execute(
            "module1.ev05.kepler_dr25_transit_observation",
            {
                "observation_request": {
                    "seed": 2,
                    "completeness_products": [product],
                    "planets": [{
                        "target_id": product["target_id"],
                        "planet_id": "outside-contour",
                        "stellar_radius_solar": 1.0,
                        "planet_radius_earth": 2.5,
                        "semimajor_axis_au": 0.05722509467001106,
                        "orbital_period_days": 5.0,
                        "completeness_product_id": product["product_id"],
                    }],
                }
            },
            version="2.0.0",
        )


def test_kepler_dr25_product_rejects_manifest_hash_or_contour_grid_tampering(tmp_path):
    from module1_world_engine.calibration.kepler_dr25 import (
        verify_kepler_dr25_completeness_product,
    )

    product = _valid_kepler_dr25_product(tmp_path)
    product["target_parameters"]["duty_cycle"] = 0.2
    with pytest.raises(ValueError, match="product manifest SHA-256 mismatch"):
        verify_kepler_dr25_completeness_product(product)

    product = _valid_kepler_dr25_product(tmp_path / "fresh")
    product["contour"]["pipeline_recovery_probability_grid"][0][0] = 0.9
    with pytest.raises(ValueError, match="contour grid SHA-256 mismatch"):
        verify_kepler_dr25_completeness_product(product)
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


def test_repository_state_uses_the_running_source_checkout_without_runtime_flags():
    from genosx_core.executor import get_repository_state

    commit_sha, worktree_status = get_repository_state(ROOT)
    assert len(commit_sha) == 40
    assert all(character in "0123456789abcdef" for character in commit_sha)
    assert worktree_status == ""


def test_immutable_directory_chain_rejects_writable_parent_replacement(tmp_path):
    import os
    from genosx_core.executor import _assert_immutable_directory_chain

    trusted_root = tmp_path / "trusted"
    package_root = trusted_root / "packages"
    package_dir = package_root / "module1_world_engine"
    package_dir.mkdir(parents=True)
    module_file = package_dir / "engine.py"
    module_file.write_text("SAFE = True\\n", encoding="utf-8")
    module_file.chmod(0o444)
    for directory in (trusted_root, package_root, package_dir):
        directory.chmod(0o555)

    _assert_immutable_directory_chain(
        module_file,
        boundary=trusted_root,
        owner_uid=os.geteuid(),
        label="test imported module",
    )

    package_root.chmod(0o777)
    with pytest.raises(CapabilityExecutionError, match="directory chain is not owned"):
        _assert_immutable_directory_chain(
            module_file,
            boundary=trusted_root,
            owner_uid=os.geteuid(),
            label="test imported module",
        )


def test_production_import_paths_ignore_only_missing_stdlib_zip_entries(tmp_path):
    import os
    from genosx_core.executor import (
        _resolve_production_import_roots,
        CapabilityExecutionError,
    )

    root = tmp_path / "stdlib"
    root.mkdir()
    archive = root / "third_party.zip"
    archive.write_bytes(b"not a real import archive; path validation only")
    archive.chmod(0o444)
    root.chmod(0o555)
    tmp_path.chmod(0o555)
    absent_zip = root / "python313.zip"
    resolved = _resolve_production_import_roots(
        [str(absent_zip), str(root)],
        owner_uid=os.geteuid(),
        boundary=tmp_path,
    )
    assert resolved == [root.resolve()]

    resolved = _resolve_production_import_roots(
        [str(archive), str(root)],
        owner_uid=os.geteuid(),
        boundary=tmp_path,
    )
    assert resolved == [archive.resolve(), root.resolve()]

    archive.chmod(0o666)
    with pytest.raises(CapabilityExecutionError, match="zip import archive must be owned"):
        _resolve_production_import_roots(
            [str(archive)],
            owner_uid=os.geteuid(),
            boundary=tmp_path,
        )




def test_missing_zip_import_entry_is_not_ignored_under_writable_parent(tmp_path):
    import os
    from genosx_core.executor import (
        _resolve_production_import_roots,
        CapabilityExecutionError,
    )

    writable = tmp_path / "writable"
    writable.mkdir()
    writable.chmod(0o777)
    tmp_path.chmod(0o555)
    with pytest.raises(CapabilityExecutionError, match="directory chain is not owned"):
        _resolve_production_import_roots(
            [str(writable / "stdlib.zip")],
            owner_uid=os.geteuid(),
            boundary=tmp_path,
        )
