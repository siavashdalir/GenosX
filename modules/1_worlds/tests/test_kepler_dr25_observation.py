from __future__ import annotations

import hashlib
from pathlib import Path

import jsonschema
import pytest

from module1_world_engine.calibration.kepler_dr25 import (
    circular_geometric_transit_probability,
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
    with pytest.raises(ValueError, match="only supports circular-orbit contours"):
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
