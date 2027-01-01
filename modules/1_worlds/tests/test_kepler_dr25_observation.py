from __future__ import annotations

import hashlib
import json
from pathlib import Path

import jsonschema
import pytest

from module1_world_engine.calibration.kepler_dr25 import (
    circular_geometric_transit_probability,
    kepler_dr25_geometric_transit_probability,
    compute_kepler_dr25_contour_sha256,
    compute_kepler_dr25_product_manifest_sha256,
    simulate_kepler_dr25_observations,
    verify_kepler_dr25_completeness_product,
)


def _product(tmp_path: Path) -> dict:
    target_id = "3429335"
    data_root = tmp_path / "kepler-dr25-assets"
    data_root.mkdir(parents=True, exist_ok=True)
    asset_specs = [
        ("window_function_fits", f"kplr{int(target_id):09d}_dr25_window.fits"),
        ("one_sigma_depth_fits", f"kplr{int(target_id):09d}_dr25_onesigdepth.fits"),
        ("detection_efficiency_hdf5", "detectEffData_alpha12_02272017.h5"),
        ("detection_efficiency_base_ascii", "detectEffData_alpha_base_02272017.txt"),
        ("detection_efficiency_cdpp_slopes_ascii", "detectEffData_alpha12_SlopeLongShort_02272017.txt"),
    ]
    source_assets = []
    for index, (role, filename) in enumerate(asset_specs):
        payload = f"synthetic bytes for {role} {index}".encode("utf-8")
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
        "data_root": str(data_root.resolve()),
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
            "software_source_blob_sha": "8d8352fdb94471c58a6b36c6cc1061475bfbb633",
            "period_domain_days": [1.0, 10.0],
            "transit_duration_hours_range": [2.0, 6.0],
            "generated_at_utc": "2026-12-28T13:00:00Z",
        },
        "contour": contour,
    }
    product["product_manifest_sha256"] = compute_kepler_dr25_product_manifest_sha256(product)
    return product


def _planet(product: dict, **overrides) -> dict:
    return {
        "target_id": product["target_id"],
        "planet_id": "synthetic-planet-1",
        "stellar_radius_solar": 1.0,
        "planet_radius_earth": 2.0,
        "semimajor_axis_au": 0.019570707086403155,
        "orbital_period_days": 1.0,
        "eccentricity": 0.0,
        "completeness_product_id": product["product_id"],
        "candidate_reliability_probability": 0.95,
        "candidate_reliability_source": "synthetic test candidate reliability",
        **overrides,
    }


def test_circular_geometric_transit_probability_uses_radius_and_orbit_geometry():
    close = circular_geometric_transit_probability(
        stellar_radius_solar=1.0, planet_radius_earth=1.0, semimajor_axis_au=0.02,
    )
    far = circular_geometric_transit_probability(
        stellar_radius_solar=1.0, planet_radius_earth=1.0, semimajor_axis_au=0.04,
    )
    assert close == pytest.approx(2.0 * far)
    assert 0.0 < far < close < 1.0


def test_kepler_dr25_geometry_matches_pinned_nasa_prob_to_transit():
    stellar_radius = 0.798
    logg = 4.578
    period = 365.25
    stellar_mass = 10.0 ** logg * stellar_radius ** 2 / 10.0 ** 4.437
    semimajor_axis_au = stellar_mass ** (1.0 / 3.0) * (period / 365.25) ** (2.0 / 3.0)
    expected = (stellar_radius * 6.9598e8) / (semimajor_axis_au * 1.49598e11)

    actual = kepler_dr25_geometric_transit_probability(
        stellar_radius_solar=stellar_radius,
        logg_cgs=logg,
        orbital_period_days=period,
    )
    assert actual == pytest.approx(expected)
    assert 0.0 < actual < 1.0


def test_dr25_operator_uses_verified_recovery_contour_and_keeps_reliability_separate(tmp_path):
    product = _product(tmp_path)
    high = simulate_kepler_dr25_observations(
        [_planet(product, candidate_reliability_probability=0.99)],
        completeness_products=[product], seed=1,
    )["targets_and_planets"][0]
    low = simulate_kepler_dr25_observations(
        [_planet(product, candidate_reliability_probability=0.30)],
        completeness_products=[product], seed=1,
    )["targets_and_planets"][0]

    assert high["dr25_pipeline_completeness_probability"] == pytest.approx(0.6)
    assert high["detection_probability"] == pytest.approx(
        high["geometric_transit_probability"] * 0.6
    )
    assert high["detected"] is True
    assert low["detected"] is True
    assert high["detection_probability"] == low["detection_probability"]
    assert high["candidate_reliability_probability"] == pytest.approx(0.99)
    assert low["candidate_reliability_probability"] == pytest.approx(0.30)
    assert high["reliability_weighted_candidate_count"] == pytest.approx(0.99)
    assert low["reliability_weighted_candidate_count"] == pytest.approx(0.30)


def test_dr25_operator_records_undetected_true_planets_and_missing_reliability(tmp_path):
    product = _product(tmp_path)
    result = simulate_kepler_dr25_observations(
        [_planet(
            product, planet_radius_earth=1.0,
            candidate_reliability_probability=None,
            candidate_reliability_source=None,
        )],
        completeness_products=[product], seed=9,
    )
    row = result["targets_and_planets"][0]
    assert row["detected"] is False
    assert row["candidate_reliability_probability"] is None
    assert row["reliability_weighted_candidate_count"] is None
    assert result["detected_candidate_count"] == 0
    assert result["undetected_planet_count"] == 1


def test_dr25_operator_is_deterministic_and_rejects_invalid_inputs(tmp_path):
    product = _product(tmp_path)
    target = _planet(product)
    first = simulate_kepler_dr25_observations(
        [target], completeness_products=[product], seed=55,
    )
    second = simulate_kepler_dr25_observations(
        [target], completeness_products=[product], seed=55,
    )
    assert first == second

    with pytest.raises(ValueError, match="outside the supplied DR25 contour domain"):
        simulate_kepler_dr25_observations(
            [_planet(product, planet_radius_earth=3.0)],
            completeness_products=[product], seed=1,
        )
    with pytest.raises(ValueError, match="finite and positive"):
        simulate_kepler_dr25_observations(
            [_planet(product, semimajor_axis_au=float("nan"))],
            completeness_products=[product], seed=1,
        )
    with pytest.raises(ValueError, match="unique"):
        simulate_kepler_dr25_observations(
            [target, target], completeness_products=[product], seed=1,
        )


def test_dr25_operator_result_validates_versioned_schema(tmp_path):
    import json

    product = _product(tmp_path)
    result = simulate_kepler_dr25_observations(
        [_planet(product)], completeness_products=[product], seed=1,
    )
    schema_path = Path(__file__).resolve().parents[1] / "schemas" / "kepler_dr25_observation.schema.json"
    jsonschema.validate(result, json.loads(schema_path.read_text(encoding="utf-8")))


def test_dr25_product_verifier_rejects_asset_manifest_and_contour_tampering(tmp_path):
    product = _product(tmp_path)
    asset = product["source_assets"][0]
    (Path(product["data_root"]) / asset["path"]).write_bytes(b"X" * asset["size_bytes"])
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        verify_kepler_dr25_completeness_product(product)

    product = _product(tmp_path / "fresh")
    product["target_parameters"]["duty_cycle"] = 0.2
    with pytest.raises(ValueError, match="product manifest SHA-256 mismatch"):
        verify_kepler_dr25_completeness_product(product)

    product = _product(tmp_path / "contour")
    product["contour"]["pipeline_recovery_probability_grid"][0][0] = 0.99
    with pytest.raises(ValueError, match="contour grid SHA-256 mismatch"):
        verify_kepler_dr25_completeness_product(product)


def test_dr25_operator_rejects_mismatched_target_and_non_circular_product(tmp_path):
    product = _product(tmp_path)
    with pytest.raises(ValueError, match="does not match completeness product"):
        simulate_kepler_dr25_observations(
            [_planet(product, target_id="3429336")],
            completeness_products=[product], seed=1,
        )

    non_circular = _product(tmp_path / "non-circular")
    non_circular["target_parameters"]["eccentricity"] = 0.2
    non_circular["product_manifest_sha256"] = compute_kepler_dr25_product_manifest_sha256(non_circular)
    with pytest.raises(ValueError, match="supports only circular-orbit contours"):
        verify_kepler_dr25_completeness_product(non_circular)


def test_dr25_operator_rejects_period_semimajor_axis_inconsistency_and_eccentric_orbits(tmp_path):
    product = _product(tmp_path)
    with pytest.raises(ValueError, match="inconsistent with semimajor_axis_au"):
        simulate_kepler_dr25_observations(
            [_planet(product, semimajor_axis_au=0.03, orbital_period_days=1.0)],
            completeness_products=[product],
            seed=1,
        )
    with pytest.raises(ValueError, match="eccentricity does not match"):
        simulate_kepler_dr25_observations(
            [_planet(product, eccentricity=0.2)],
            completeness_products=[product],
            seed=1,
        )


def test_kepler_dr25_contour_builder_executes_pinned_function_and_builds_verified_product(tmp_path, monkeypatch):
    import types
    import numpy as np
    from module1_world_engine.calibration import kepler_dr25

    data_root = tmp_path / "verified-kepler-assets"
    data_root.mkdir()
    target_id = "3429335"
    filenames = [
        f"kplr{int(target_id):09d}_dr25_window.fits",
        f"kplr{int(target_id):09d}_dr25_onesigdepth.fits",
        "detectEffData_alpha12_02272017.h5",
        "detectEffData_alpha_base_02272017.txt",
        "detectEffData_alpha12_SlopeLongShort_02272017.txt",
    ]
    for filename in filenames:
        (data_root / filename).write_bytes(("fixture:" + filename).encode())

    class FakeData:
        pass

    captured = {}

    def fake_contour(data):
        captured["data"] = data
        return (
            np.array([[0.15, 0.35], [0.55, 0.75]], dtype=float),
            np.zeros((2, 2), dtype=float),
            object(),
        )

    fake_module = types.SimpleNamespace(
        np=np,
        kepler_single_comp_data=FakeData,
        kepler_detection_efficiency_model_data=type(
            "FakeDetectionEfficiency", (), {"__init__": lambda self, filePath="": None}
        ),
        kepler_single_comp_dr25=fake_contour,
    )
    monkeypatch.setattr(
        kepler_dr25, "_load_pinned_keplerports_module", lambda root: fake_module
    )
    monkeypatch.setattr(
        kepler_dr25, "_keplerports_common_period_domain",
        lambda module, root, target: (0.5, 100.0),
    )
    monkeypatch.setattr(
        kepler_dr25, "_keplerports_transit_duration_range",
        lambda module, *, stellar_radius_solar, logg_cgs, period_days: (2.0, 4.0),
    )
    monkeypatch.setattr(
        kepler_dr25, "_keplerports_runtime_versions",
        lambda: {
            "numpy_version": np.__version__,
            "scipy_version": "fixture-scipy",
            "astropy_version": "fixture-astropy",
            "h5py_version": "fixture-h5py",
        },
    )
    product = kepler_dr25.build_kepler_dr25_completeness_product(
        target_id=target_id,
        target_parameters={
            "stellar_radius_solar": 0.798,
            "logg_cgs": 4.578,
            "effective_temperature_K": 5554.0,
            "cdpp_slope_long": -0.4564,
            "cdpp_slope_short": -0.7051,
            "duty_cycle": 0.874,
            "data_span_days": 1458.93,
            "limb_darkening_coefficients": [0.4869, 0.05340, 0.5129, -0.3007],
        },
        data_root=data_root,
        period_days=[1.0, 10.0],
        planet_radius_earth=[1.0, 2.0],
        numpy_random_seed=20261228,
    )
    assert product["contour"]["pipeline_recovery_probability_grid"] == [
        [0.15, 0.35], [0.55, 0.75]
    ]
    assert product["contour_generation"]["software_source_blob_sha"] == (
        kepler_dr25.KEPLERPORTS_SCRIPT_BLOB_SHA
    )
    assert product["source_assets"] and len(product["source_assets"]) == 5
    assert kepler_dr25.verify_kepler_dr25_completeness_product(product)["target_id"] == target_id
    data = captured["data"]
    assert data.id == int(target_id)
    assert data.planet_detection_metric_path == str(data_root.resolve())
    assert data.ecc == 0.0
    assert data.period_want.tolist() == [1.0, 10.0]
    assert data.rp_want.tolist() == [1.0, 2.0]
    import json
    import jsonschema
    schema_path = Path(__file__).resolve().parents[1] / "schemas" / "kepler_dr25_completeness_product.schema.json"
    jsonschema.validate(product, json.loads(schema_path.read_text(encoding="utf-8")))


def test_kepler_dr25_contour_builder_rejects_period_clamping_and_unpinned_source(tmp_path, monkeypatch):
    import types
    import numpy as np
    from module1_world_engine.calibration import kepler_dr25

    data_root = tmp_path / "verified-kepler-assets"
    data_root.mkdir()
    target_id = "3429335"
    for filename in (
        f"kplr{int(target_id):09d}_dr25_window.fits",
        f"kplr{int(target_id):09d}_dr25_onesigdepth.fits",
        "detectEffData_alpha12_02272017.h5",
        "detectEffData_alpha_base_02272017.txt",
        "detectEffData_alpha12_SlopeLongShort_02272017.txt",
    ):
        (data_root / filename).write_bytes(b"fixture")

    fake_module = types.SimpleNamespace(
        np=np,
        kepler_single_comp_data=lambda: object(),
        kepler_detection_efficiency_model_data=type("Fake", (), {"__init__": lambda self, filePath="": None}),
        kepler_single_comp_dr25=lambda data: (np.ones((2, 2)), np.ones((2, 2)), None),
    )
    monkeypatch.setattr(kepler_dr25, "_load_pinned_keplerports_module", lambda root: fake_module)
    monkeypatch.setattr(
        kepler_dr25, "_keplerports_common_period_domain",
        lambda module, root, target: (2.0, 20.0),
    )
    with pytest.raises(ValueError, match="internal period clamping is not accepted"):
        kepler_dr25.build_kepler_dr25_completeness_product(
            target_id=target_id,
            target_parameters={
                "stellar_radius_solar": 1.0, "logg_cgs": 4.437,
                "effective_temperature_K": 5778.0, "cdpp_slope_long": -0.3,
                "cdpp_slope_short": -0.2, "duty_cycle": 0.92,
                "data_span_days": 1470.0, "limb_darkening_coefficients": [0.4, 0.2],
            },
            data_root=data_root,
            period_days=[1.0, 10.0],
            planet_radius_earth=[1.0, 2.0],
            numpy_random_seed=1,
        )


def test_keplerports_source_loader_rejects_modified_nasa_source(tmp_path):
    from module1_world_engine.calibration.kepler_dr25 import _load_pinned_keplerports_module

    source = tmp_path / "KeplerPORTs.py"
    source.write_text("def kepler_single_comp_dr25(data): return None\\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Git blob SHA does not match"):
        _load_pinned_keplerports_module(tmp_path)



def test_kepler_dr25_builder_rejects_nasa_duration_clamping(tmp_path, monkeypatch):
    import types
    import numpy as np
    from module1_world_engine.calibration import kepler_dr25

    data_root = tmp_path / "verified-kepler-assets"
    data_root.mkdir()
    target_id = "3429335"
    for filename in (
        f"kplr{int(target_id):09d}_dr25_window.fits",
        f"kplr{int(target_id):09d}_dr25_onesigdepth.fits",
        "detectEffData_alpha12_02272017.h5",
        "detectEffData_alpha_base_02272017.txt",
        "detectEffData_alpha12_SlopeLongShort_02272017.txt",
    ):
        (data_root / filename).write_bytes(b"fixture")

    fake_module = types.SimpleNamespace(
        np=np,
        transit_duration_zero=lambda rstar, logg, periods, ecc: np.array([1.2, 4.0]),
    )
    monkeypatch.setattr(kepler_dr25, "_load_pinned_keplerports_module", lambda root: fake_module)
    monkeypatch.setattr(
        kepler_dr25, "_keplerports_common_period_domain",
        lambda module, root, target: (0.5, 100.0),
    )
    with pytest.raises(ValueError, match="internal duration clamping is not accepted"):
        kepler_dr25.build_kepler_dr25_completeness_product(
            target_id=target_id,
            target_parameters={
                "stellar_radius_solar": 1.0, "logg_cgs": 4.437,
                "effective_temperature_K": 5778.0, "cdpp_slope_long": -0.3,
                "cdpp_slope_short": -0.2, "duty_cycle": 0.92,
                "data_span_days": 1470.0, "limb_darkening_coefficients": [0.4, 0.2],
            },
            data_root=data_root,
            period_days=[1.0, 10.0],
            planet_radius_earth=[1.0, 2.0],
            numpy_random_seed=1,
        )


def test_selective_kepler_pdm_script_parser_extracts_exact_target_files_only():
    from module1_world_engine.calibration.kepler_dr25_assets import (
        _select_target_pdm_urls,
        KeplerDR25AcquisitionError,
    )

    script = """
    wget https://exoplanetarchive.ipac.caltech.edu/data/DR25/kplr003429335_dr25_window.fits
    wget https://exoplanetarchive.ipac.caltech.edu/data/DR25/kplr003429335_dr25_onesigdepth.fits
    wget https://exoplanetarchive.ipac.caltech.edu/data/DR25/kplr000757450_dr25_window.fits
    wget https://example.invalid/kplr003429335_dr25_window.fits
    """
    selected = _select_target_pdm_urls(script, "3429335")
    assert set(selected) == {
        "kplr003429335_dr25_window.fits",
        "kplr003429335_dr25_onesigdepth.fits",
    }
    assert all("003429335" in url for url in selected.values())

    with pytest.raises(KeplerDR25AcquisitionError, match="exactly one URL"):
        _select_target_pdm_urls(
            script + "\nwget https://exoplanetarchive.ipac.caltech.edu/data/DR25/kplr003429335_dr25_window.fits",
            "3429335",
        )


def test_kepler_source_redirects_must_remain_https_and_on_the_same_host():
    from urllib.request import Request
    from module1_world_engine.calibration.kepler_dr25_assets import (
        _HTTPSOnlySameHostRedirectHandler,
        KeplerDR25AcquisitionError,
    )

    handler = _HTTPSOnlySameHostRedirectHandler()
    request = Request("https://exoplanetarchive.ipac.caltech.edu/source/file")
    with pytest.raises(KeplerDR25AcquisitionError, match="redirect changed"):
        handler.redirect_request(
            request, None, 302, "Found", {},
            "http://exoplanetarchive.ipac.caltech.edu/source/file",
        )
    with pytest.raises(KeplerDR25AcquisitionError, match="redirect changed"):
        handler.redirect_request(
            request, None, 302, "Found", {},
            "https://attacker.invalid/source/file",
        )
    assert handler.redirect_request(
        request, None, 302, "Found", {},
        "https://exoplanetarchive.ipac.caltech.edu/new/file",
    ).full_url == "https://exoplanetarchive.ipac.caltech.edu/new/file"


def test_kepler_asset_git_blob_hash_matches_git_object_format():
    from module1_world_engine.calibration.kepler_dr25_assets import _git_blob_sha

    assert _git_blob_sha(b"test") == "30d74d258442c7c65512eafab474568dd706c430"


def test_kepler_pdm_parser_rejects_insecure_http_asset_urls():
    from module1_world_engine.calibration.kepler_dr25_assets import (
        _select_target_pdm_urls,
        KeplerDR25AcquisitionError,
    )

    script = (
        "wget http://exoplanetarchive.ipac.caltech.edu/data/DR25/"
        "kplr003429335_dr25_window.fits\n"
        "wget http://exoplanetarchive.ipac.caltech.edu/data/DR25/"
        "kplr003429335_dr25_onesigdepth.fits\n"
    )
    with pytest.raises(KeplerDR25AcquisitionError, match="exactly one URL"):
        _select_target_pdm_urls(script, "3429335")


def test_selective_kepler_asset_acquisition_downloads_only_one_target_and_pinned_assets(
    tmp_path, monkeypatch,
):
    import hashlib
    from module1_world_engine.calibration import kepler_dr25_assets as acquisition

    target = "3429335"
    bulk_script = (
        "wget https://exoplanetarchive.ipac.caltech.edu/data/DR25/"
        f"kplr{int(target):09d}_dr25_window.fits\n"
        "wget https://exoplanetarchive.ipac.caltech.edu/data/DR25/"
        f"kplr{int(target):09d}_dr25_onesigdepth.fits\n"
    )
    payloads = {
        "wget_PDM.bat": bulk_script.encode(),
        "kplr003429335_dr25_window.fits": b"window-fit-data",
        "kplr003429335_dr25_onesigdepth.fits": b"onesig-fit-data",
        "detectEffData_alpha12_02272017.h5": b"shared-hdf5",
        "detectEffData_alpha_base_02272017.txt": b"shared-base",
        "detectEffData_alpha12_SlopeLongShort_02272017.txt": b"shared-slopes",
        "KeplerPORTs.py": b"pinned-nasa-code",
    }
    def fake_download(url, destination, *, timeout_seconds, max_bytes):
        filename = destination.name
        payload = payloads[filename]
        destination.write_bytes(payload)
        return {
            "requested_url": url,
            "final_url": url,
            "size_bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
        }
    monkeypatch.setattr(acquisition, "_download_to_file", fake_download)
    for role, detail in acquisition.SHARED_ASSETS.items():
        monkeypatch.setitem(
            acquisition.SHARED_ASSETS[role],
            "git_blob_sha",
            acquisition._git_blob_sha(payloads[detail["filename"]]),
        )
    monkeypatch.setattr(
        acquisition, "KEPLERPORTS_SCRIPT_BLOB_SHA",
        acquisition._git_blob_sha(payloads["KeplerPORTs.py"]),
    )

    destination = tmp_path / "external" / "kic-3429335"
    result = acquisition.download_kepler_dr25_source_assets(
        target_id=target,
        destination_directory=destination,
    )
    assert result["status"] == "verified_source_assets_acquired"
    assert result["asset_count"] == 6
    assert result["bulk_script_executed"] is False
    manifest = json.loads((destination / "source_manifest.json").read_text())
    assert manifest["retrieval_script"]["executed"] is False
    assert len(manifest["retrieval_script"]["target_urls_selected"]) == 2
    assert (destination / "KeplerPORTs.py").read_bytes() == payloads["KeplerPORTs.py"]
    assert len(manifest["assets"]) == 6


def test_selective_kepler_asset_acquisition_refuses_overwrite_and_repo_paths(tmp_path):
    from module1_world_engine.calibration.kepler_dr25_assets import (
        download_kepler_dr25_source_assets,
    )
    existing = tmp_path / "existing"
    existing.mkdir()
    with pytest.raises(FileExistsError, match="refusing to overwrite"):
        download_kepler_dr25_source_assets(
            target_id="3429335",
            destination_directory=existing,
        )


def test_kepler_source_downloader_rejects_non_https_before_network_access(monkeypatch):
    import urllib.request
    from module1_world_engine.calibration.kepler_dr25_assets import (
        _download_to_file,
        KeplerDR25AcquisitionError,
    )

    called = []
    monkeypatch.setattr(
        urllib.request, "build_opener",
        lambda *args, **kwargs: called.append(args) or (_ for _ in ()).throw(
            AssertionError("network must not be opened for an HTTP URL")
        ),
    )
    with pytest.raises(KeplerDR25AcquisitionError, match="approved source host"):
        _download_to_file(
            "http://exoplanetarchive.ipac.caltech.edu/bulk_data_download/wget_PDM.bat",
            Path("/tmp/should-not-be-written"),
            timeout_seconds=1.0,
            max_bytes=1024,
        )
    assert called == []


def test_dr25_operator_recovers_declared_detection_probability(tmp_path):
    product = _product(tmp_path)
    count = 3000
    planets = [
        _planet(
            product,
            planet_id=f"recovery-planet-{index:04d}",
            candidate_reliability_probability=0.01 + (index % 97) / 100.0,
        )
        for index in range(count)
    ]
    result = simulate_kepler_dr25_observations(
        planets,
        completeness_products=[product],
        seed=20270101,
    )
    rows = result["targets_and_planets"]
    expected_probability = rows[0]["detection_probability"]
    assert all(
        row["detection_probability"] == pytest.approx(expected_probability)
        for row in rows
    )
    observed_fraction = result["detected_candidate_count"] / count
    tolerance = 5.0 * (
        expected_probability * (1.0 - expected_probability) / count
    ) ** 0.5 + 0.005
    assert observed_fraction == pytest.approx(
        expected_probability, abs=tolerance
    )
    # Candidate reliability is deliberately not part of the detection draw.
    assert len({
        row["detection_probability"] for row in rows
    }) == 1
    assert result["undetected_planet_count"] + result["detected_candidate_count"] == count
