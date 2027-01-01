from __future__ import annotations

import math

import pytest

from module1_world_engine.calibration.observation_operators import (
    ContinuumObservationSettings,
    predict_optically_thin_dust_flux_mjy,
    simulate_lupus_continuum_observations,
)


def test_optically_thin_flux_scales_linearly_with_dust_mass_and_opacity():
    base = predict_optically_thin_dust_flux_mjy(
        dust_mass_earth=1.0, distance_pc=150.0,
    )
    doubled_mass = predict_optically_thin_dust_flux_mjy(
        dust_mass_earth=2.0, distance_pc=150.0,
    )
    doubled_opacity = predict_optically_thin_dust_flux_mjy(
        dust_mass_earth=1.0, distance_pc=150.0,
        settings=ContinuumObservationSettings(opacity_cm2_per_g=6.74),
    )
    assert base > 0.0
    assert doubled_mass == pytest.approx(2.0 * base)
    assert doubled_opacity == pytest.approx(2.0 * base)


def test_optically_thin_flux_obeys_inverse_square_distance():
    near = predict_optically_thin_dust_flux_mjy(
        dust_mass_earth=1.0, distance_pc=100.0,
    )
    far = predict_optically_thin_dust_flux_mjy(
        dust_mass_earth=1.0, distance_pc=200.0,
    )
    assert far == pytest.approx(near / 4.0)


def test_forward_operator_is_seed_deterministic_and_retains_censoring():
    targets = [
        {
            "target_id": "detected",
            "observed_by_alma": True,
            "dust_mass_earth": 10.0,
            "distance_pc": 150.0,
            "rms_mjy_per_beam": 0.05,
        },
        {
            "target_id": "nondetected",
            "observed_by_alma": True,
            "dust_mass_earth": 0.0,
            "distance_pc": 150.0,
            "rms_mjy_per_beam": 0.05,
        },
        {
            "target_id": "unobserved-parent",
            "observed_by_alma": False,
        },
    ]
    args = dict(
        seed=0,
        calibration_standard_normal=0.5,
        targets=targets,
    )
    first = simulate_lupus_continuum_observations(**args)
    second = simulate_lupus_continuum_observations(**args)
    assert first == second
    assert first["sample_accounting"] == {
        "parent_target_count": 3,
        "observed_target_count": 2,
        "not_observed_target_count": 1,
        "detected_target_count": 1,
        "nondetected_target_count": 1,
    }
    rows = {row["target_id"]: row for row in first["targets"]}
    assert rows["detected"]["detection_status"] == "detected"
    assert rows["nondetected"]["detection_status"] == "not_detected"
    assert rows["nondetected"]["measured_flux_mjy"] < 0.0
    assert rows["nondetected"]["upper_limit_mjy"] == pytest.approx(0.15)
    assert rows["unobserved-parent"]["detection_status"] == "not_observed"
    assert rows["unobserved-parent"]["upper_limit_mjy"] is None
    assert first["calibration_factor"] == pytest.approx(1.05)


def test_shared_absolute_calibration_changes_targets_coherently():
    targets = [
        {
            "target_id": f"t{index}", "dust_mass_earth": 1.0,
            "distance_pc": 150.0, "rms_mjy_per_beam": 1e-9,
        }
        for index in range(2)
    ]
    zero = simulate_lupus_continuum_observations(
        targets, seed=7, calibration_standard_normal=0.0,
    )
    high = simulate_lupus_continuum_observations(
        targets, seed=7, calibration_standard_normal=1.0,
    )
    for left, right in zip(zero["targets"], high["targets"]):
        assert right["calibrated_flux_mjy"] == pytest.approx(
            left["calibrated_flux_mjy"] * 1.10
        )
    assert high["calibration_factor"] == pytest.approx(1.10)


def test_forward_operator_rejects_bad_target_inputs_and_duplicate_ids():
    duplicate = [
        {"target_id": "same", "dust_mass_earth": 1.0, "distance_pc": 150.0, "rms_mjy_per_beam": 0.1},
        {"target_id": "same", "dust_mass_earth": 1.0, "distance_pc": 150.0, "rms_mjy_per_beam": 0.1},
    ]
    with pytest.raises(ValueError, match="missing or duplicated"):
        simulate_lupus_continuum_observations(duplicate, seed=1)

    bad_mass = [{
        "target_id": "bad", "dust_mass_earth": math.nan,
        "distance_pc": 150.0, "rms_mjy_per_beam": 0.1,
    }]
    with pytest.raises(ValueError, match="finite and non-negative"):
        simulate_lupus_continuum_observations(bad_mass, seed=1)

    with pytest.raises(ValueError, match="observed_by_alma must be a boolean"):
        simulate_lupus_continuum_observations(
            [{"target_id": "bad", "observed_by_alma": "false"}], seed=1,
        )


def test_shared_calibration_factor_must_remain_positive():
    with pytest.raises(ValueError, match="positive flux scale"):
        simulate_lupus_continuum_observations(
            [{
                "target_id": "t", "dust_mass_earth": 1.0,
                "distance_pc": 150.0, "rms_mjy_per_beam": 0.1,
            }],
            seed=1,
            calibration_standard_normal=-20.0,
        )


def test_forward_observation_result_validates_versioned_schema():
    import json
    from pathlib import Path
    import jsonschema

    from module1_world_engine.calibration.observation_operators import (
        simulate_lupus_continuum_observations,
    )

    result = simulate_lupus_continuum_observations(
        [
            {
                "target_id": "observed",
                "dust_mass_earth": 0.5,
                "distance_pc": 160.0,
                "rms_mjy_per_beam": 0.1,
            },
            {"target_id": "parent-only", "observed_by_alma": False},
        ],
        seed=91,
    )
    schema_path = (
        Path(__file__).resolve().parents[1]
        / "schemas" / "lupus_continuum_observation.schema.json"
    )
    jsonschema.validate(
        result, json.loads(schema_path.read_text(encoding="utf-8"))
    )

    corrupted = dict(result)
    corrupted["operator_version"] = "0.0.0"
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(
            corrupted, json.loads(schema_path.read_text(encoding="utf-8"))
        )


def test_lupus_forward_operator_recovers_declared_gaussian_detection_probability():
    count = 3000
    mass = 1.0
    distance = 150.0
    rms = 0.8
    settings = ContinuumObservationSettings(detection_sigma=3.0)
    predicted = predict_optically_thin_dust_flux_mjy(
        dust_mass_earth=mass,
        distance_pc=distance,
        settings=settings,
    )
    threshold = settings.detection_sigma * rms
    expected_detection_fraction = 0.5 * math.erfc(
        (threshold - predicted) / (math.sqrt(2.0) * rms)
    )
    targets = [
        {
            "target_id": f"recovery-{index:04d}",
            "dust_mass_earth": mass,
            "distance_pc": distance,
            "rms_mjy_per_beam": rms,
        }
        for index in range(count)
    ]
    result = simulate_lupus_continuum_observations(
        targets,
        seed=20270101,
        settings=settings,
        calibration_standard_normal=0.0,
    )
    observed_fraction = (
        result["sample_accounting"]["detected_target_count"] / count
    )
    # Five binomial standard errors plus a small floor for finite-sample noise.
    tolerance = 5.0 * math.sqrt(
        expected_detection_fraction * (1.0 - expected_detection_fraction) / count
    ) + 0.005
    assert observed_fraction == pytest.approx(
        expected_detection_fraction, abs=tolerance
    )
    assert result["sample_accounting"]["not_observed_target_count"] == 0
    assert result["sample_accounting"]["nondetected_target_count"] + (
        result["sample_accounting"]["detected_target_count"]
    ) == count


def test_integrated_flux_noise_scales_with_effective_independent_beam_count():
    common = {
        "target_id": "resolved-target",
        "dust_mass_earth": 1.0,
        "distance_pc": 150.0,
        "rms_mjy_per_beam": 0.1,
    }
    one_beam = simulate_lupus_continuum_observations(
        [{**common, "effective_noise_beam_count": 1.0}],
        seed=17,
        calibration_standard_normal=0.0,
    )["targets"][0]
    four_beams = simulate_lupus_continuum_observations(
        [{**common, "effective_noise_beam_count": 4.0}],
        seed=17,
        calibration_standard_normal=0.0,
    )["targets"][0]
    assert four_beams["statistical_noise_sigma_mjy"] == pytest.approx(
        2.0 * one_beam["statistical_noise_sigma_mjy"]
    )
    assert four_beams["detection_threshold_mjy"] == pytest.approx(
        2.0 * one_beam["detection_threshold_mjy"]
    )
    assert four_beams["effective_noise_beam_count"] == 4.0


def test_integrated_noise_beam_count_must_be_at_least_one():
    with pytest.raises(ValueError, match="must be at least one"):
        simulate_lupus_continuum_observations(
            [{
                "target_id": "bad-beams",
                "dust_mass_earth": 1.0,
                "distance_pc": 150.0,
                "rms_mjy_per_beam": 0.1,
                "effective_noise_beam_count": 0.5,
            }],
            seed=1,
        )


def test_lupus_request_schema_accepts_and_bounds_effective_noise_beams():
    import json
    from pathlib import Path
    import jsonschema

    schema_path = (
        Path(__file__).resolve().parents[3]
        / "contracts" / "schemas" / "ev05_lupus_continuum_request.schema.json"
    )
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    request = {
        "seed": 5,
        "targets": [{
            "target_id": "resolved",
            "observed_by_alma": True,
            "dust_mass_earth": 1.0,
            "distance_pc": 150.0,
            "rms_mjy_per_beam": 0.1,
            "effective_noise_beam_count": 4.0,
        }],
    }
    jsonschema.validate(request, schema)
    request["targets"][0]["effective_noise_beam_count"] = 0.5
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(request, schema)
