from __future__ import annotations

import pytest

from module1_world_engine.calibration.kepler_dr25 import (
    circular_geometric_transit_probability,
    simulate_kepler_dr25_observations,
)


def _planet(**overrides):
    return {
        "target_id": "kepler-target-1",
        "planet_id": "synthetic-planet-1",
        "stellar_radius_solar": 1.0,
        "planet_radius_earth": 1.0,
        "semimajor_axis_au": 0.02,
        "orbital_period_days": 1.03,
        "dr25_pipeline_completeness_probability": 1.0,
        "completeness_model_id": "NASA-KeplerPORTs-KSCI-19111-002",
        "completeness_input_manifest_sha256": "a" * 64,
        "candidate_reliability_probability": 0.95,
        "candidate_reliability_source": "synthetic test candidate reliability",
        **overrides,
    }


def test_circular_geometric_transit_probability_uses_radius_and_orbit_geometry():
    close = circular_geometric_transit_probability(
        stellar_radius_solar=1.0,
        planet_radius_earth=1.0,
        semimajor_axis_au=0.02,
    )
    far = circular_geometric_transit_probability(
        stellar_radius_solar=1.0,
        planet_radius_earth=1.0,
        semimajor_axis_au=0.04,
    )
    assert close == pytest.approx(2.0 * far)
    assert 0.0 < far < close < 1.0


def test_dr25_operator_uses_recovery_probability_and_keeps_reliability_separate():
    high_reliability = simulate_kepler_dr25_observations(
        [_planet(candidate_reliability_probability=0.99)],
        seed=1,
    )
    low_reliability = simulate_kepler_dr25_observations(
        [_planet(candidate_reliability_probability=0.30)],
        seed=1,
    )
    high = high_reliability["targets_and_planets"][0]
    low = low_reliability["targets_and_planets"][0]

    assert high["detection_probability"] == pytest.approx(
        high["geometric_transit_probability"]
    )
    assert high["detected"] is True
    assert low["detected"] is True
    assert high["detection_probability"] == low["detection_probability"]
    assert high["candidate_reliability_probability"] == pytest.approx(0.99)
    assert low["candidate_reliability_probability"] == pytest.approx(0.30)
    assert high["reliability_weighted_candidate_count"] == pytest.approx(0.99)
    assert low["reliability_weighted_candidate_count"] == pytest.approx(0.30)


def test_dr25_operator_records_undetected_true_planets_and_missing_reliability():
    result = simulate_kepler_dr25_observations(
        [
            _planet(
                semimajor_axis_au=1.0,
                dr25_pipeline_completeness_probability=0.0,
                candidate_reliability_probability=None,
                candidate_reliability_source=None,
            )
        ],
        seed=9,
    )
    row = result["targets_and_planets"][0]
    assert row["detected"] is False
    assert row["candidate_reliability_probability"] is None
    assert row["reliability_weighted_candidate_count"] is None
    assert result["detected_candidate_count"] == 0
    assert result["undetected_planet_count"] == 1


def test_dr25_operator_is_deterministic_and_rejects_invalid_inputs():
    target = _planet()
    first = simulate_kepler_dr25_observations([target], seed=55)
    second = simulate_kepler_dr25_observations([target], seed=55)
    assert first == second

    with pytest.raises(ValueError, match="within \[0, 1\]"):
        simulate_kepler_dr25_observations(
            [_planet(dr25_pipeline_completeness_probability=1.1)], seed=1,
        )
    with pytest.raises(ValueError, match="finite and positive"):
        simulate_kepler_dr25_observations(
            [_planet(semimajor_axis_au=float("nan"))], seed=1,
        )
    with pytest.raises(ValueError, match="unique"):
        simulate_kepler_dr25_observations([target, target], seed=1)


def test_dr25_operator_result_validates_versioned_schema():
    import json
    from pathlib import Path
    import jsonschema

    result = simulate_kepler_dr25_observations([_planet()], seed=1)
    schema_path = (
        Path(__file__).resolve().parents[1]
        / "schemas" / "kepler_dr25_observation.schema.json"
    )
    jsonschema.validate(
        result, json.loads(schema_path.read_text(encoding="utf-8"))
    )


def test_dr25_operator_requires_completeness_hash_and_candidate_reliability_source():
    with pytest.raises(ValueError, match="lowercase SHA-256 digest"):
        simulate_kepler_dr25_observations(
            [_planet(completeness_input_manifest_sha256="not-a-digest")],
            seed=2,
        )

    with pytest.raises(ValueError, match="candidate_reliability_source must identify"):
        simulate_kepler_dr25_observations(
            [_planet(candidate_reliability_probability=0.9, candidate_reliability_source=None)],
            seed=2,
        )
