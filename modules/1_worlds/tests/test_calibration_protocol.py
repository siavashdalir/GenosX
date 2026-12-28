from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import pytest

from module1_world_engine.calibration_protocol import (
    CalibrationProtocolError,
    validate_calibration_protocol,
)


def valid_protocol():
    hashes = {
        "fit_manifest": "a" * 64,
        "validation_manifest": "b" * 64,
        "holdout_manifest": "c" * 64,
        "fit_group": "1" * 64,
        "validation_group": "2" * 64,
        "holdout_group": "3" * 64,
        "covariance": "d" * 64,
    }
    datasets = [
        {
            "dataset_id": "lupus-fit",
            "survey_id": "ALMA-Lupus",
            "release": "2016-CDS",
            "role": "fit",
            "source_manifest_sha256": hashes["fit_manifest"],
            "target_count": 20,
            "observation_operator_id": "lupus-continuum",
            "observation_operator_version": "1.0.0",
            "selection_operator_id": "lupus-selection",
            "selection_operator_version": "1.0.0",
            "independent_group_sha256": [hashes["fit_group"]],
            "measurement_covariance_sha256": hashes["covariance"],
        },
        {
            "dataset_id": "alma-validation",
            "survey_id": "ALMA-validation",
            "release": "release-1",
            "role": "validation",
            "source_manifest_sha256": hashes["validation_manifest"],
            "target_count": 10,
            "observation_operator_id": "lupus-continuum",
            "observation_operator_version": "1.0.0",
            "selection_operator_id": "lupus-selection",
            "selection_operator_version": "1.0.0",
            "independent_group_sha256": [hashes["validation_group"]],
        },
        {
            "dataset_id": "kepler-blind",
            "survey_id": "Kepler-DR25",
            "release": "Q1-Q17-DR25",
            "role": "blind_holdout",
            "source_manifest_sha256": hashes["holdout_manifest"],
            "target_count": 30,
            "observation_operator_id": "kepler-dr25",
            "observation_operator_version": "1.0.0",
            "selection_operator_id": "kepler-completeness",
            "selection_operator_version": "1.0.0",
            "independent_group_sha256": [hashes["holdout_group"]],
        },
    ]
    return {
        "schema_version": "1.0",
        "protocol_id": "genosx-calibration-prereg-001",
        "model_id": "reduced-order-disk-growth",
        "model_version": "2.0",
        "calibration_owner": "calibration-team",
        "blind_holdout_custodian": "independent-validation-team",
        "split": {
            "independence_unit": "target",
            "protocol_frozen_at": "2026-12-27T10:00:00Z",
            "blind_holdout_frozen_at": "2026-12-27T11:00:00Z",
            "calibration_started_at": "2026-12-27T12:00:00Z",
            "blind_holdout_manifest_sha256": hashes["holdout_manifest"],
        },
        "datasets": datasets,
        "likelihoods": [
            {
                "likelihood_id": "lupus-dust-mass",
                "dataset_id": "lupus-fit",
                "family": "lognormal",
                "censoring_model": "upper_limit",
                "observation_operator_id": "lupus-continuum",
                "observation_operator_version": "1.0.0",
                "selection_operator_id": "lupus-selection",
                "selection_operator_version": "1.0.0",
                "covariance_sha256": hashes["covariance"],
            }
        ],
        "parameter_priors": [
            {
                "parameter_id": "disk-solid-mass-scale",
                "model_parameter_path": "formation.disk.mass_ratio_median",
                "unit": "dimensionless",
                "distribution": "lognormal",
                "parameters": {"mu": -3.5, "sigma": 0.5},
            }
        ],
        "nuisance_priors": [
            {
                "nuisance_id": "alma-calibration",
                "survey_id": "ALMA-Lupus",
                "parameter_name": "absolute_flux_calibration_fraction",
                "unit": "fraction",
                "distribution": "normal",
                "parameters": {"mean": 0.1, "sigma": 0.02},
            }
        ],
        "calibration_algorithm": {
            "name": "NUTS",
            "version": "1.0.0",
            "seed": 20261228,
            "chains": 4,
            "warmup_iterations": 1000,
            "sampling_iterations": 2000,
            "maximum_rhat": 1.01,
            "minimum_effective_sample_size": 400,
        },
        "posterior_predictive_checks": [
            {
                "metric_id": "fit-dust-mass",
                "dataset_role": "fit",
                "statistic": "median_log_dust_mass",
                "acceptance_lower": -2.0,
                "acceptance_upper": 2.0,
                "unit": "log10(M_earth)",
            },
            {
                "metric_id": "validation-dust-mass",
                "dataset_role": "validation",
                "statistic": "median_log_dust_mass",
                "acceptance_lower": -2.0,
                "acceptance_upper": 2.0,
                "unit": "log10(M_earth)",
            },
            {
                "metric_id": "blind-dust-mass",
                "dataset_role": "blind_holdout",
                "statistic": "median_log_dust_mass",
                "acceptance_lower": -2.0,
                "acceptance_upper": 2.0,
                "unit": "log10(M_earth)",
            },
        ],
    }


def test_ev06_protocol_validates_without_claiming_calibration():
    result = validate_calibration_protocol(valid_protocol())
    assert result["status"] == "protocol_validated_not_calibrated"
    assert result["calibration_run_performed"] is False
    assert result["calibrated_parameter_count"] == 0
    assert result["fit_dataset_count"] == 1
    assert result["validation_dataset_count"] == 1
    assert result["blind_holdout_dataset_count"] == 1
    assert result["fit_independent_group_count"] == 1
    assert result["blind_holdout_not_used_in_fit_likelihood"] is True


def test_ev06_rejects_a_source_manifest_shared_across_splits():
    protocol = valid_protocol()
    protocol["datasets"][1]["source_manifest_sha256"] = protocol["datasets"][0]["source_manifest_sha256"]
    with pytest.raises(CalibrationProtocolError, match="source manifest is shared across"):
        validate_calibration_protocol(protocol)


def test_ev06_rejects_independent_group_leakage():
    protocol = valid_protocol()
    protocol["datasets"][1]["independent_group_sha256"] = protocol["datasets"][0]["independent_group_sha256"]
    with pytest.raises(CalibrationProtocolError, match="independent group leakage"):
        validate_calibration_protocol(protocol)


def test_ev06_requires_likelihood_operators_and_covariance_to_match_dataset():
    protocol = valid_protocol()
    protocol["likelihoods"][0]["observation_operator_version"] = "9.9.9"
    with pytest.raises(CalibrationProtocolError, match="does not match dataset"):
        validate_calibration_protocol(protocol)


def test_ev06_requires_a_valid_distribution_parameterization():
    protocol = valid_protocol()
    protocol["parameter_priors"][0]["parameters"]["sigma"] = 0.0
    with pytest.raises(CalibrationProtocolError, match="sigma must be positive"):
        validate_calibration_protocol(protocol)


def test_ev06_requires_predictive_checks_for_every_split_and_valid_intervals():
    protocol = valid_protocol()
    protocol["posterior_predictive_checks"].pop()
    with pytest.raises(CalibrationProtocolError, match="predeclared for fit, validation and blind_holdout"):
        validate_calibration_protocol(protocol)

    protocol = valid_protocol()
    protocol["posterior_predictive_checks"][0]["acceptance_lower"] = 3.0
    protocol["posterior_predictive_checks"][0]["acceptance_upper"] = 2.0
    with pytest.raises(CalibrationProtocolError, match="lower bound above upper bound"):
        validate_calibration_protocol(protocol)


def test_ev06_protocol_capability_is_registered_and_schema_validated():
    from genosx_core import CapabilityExecutor, CapabilityRegistry

    repository = Path(__file__).resolve().parents[3]
    registry = CapabilityRegistry.load(repository / "contracts" / "registry.json")
    executor = CapabilityExecutor(registry)
    result = executor.execute(
        "module1.ev06.calibration_protocol.validate",
        {"protocol_request": {"protocol": valid_protocol()}},
        version="1.0.0",
    )
    validation = result["validation_result"]
    assert validation["status"] == "protocol_validated_not_calibrated"
    assert validation["calibration_run_performed"] is False


def test_ev06_requires_holdout_freeze_strictly_before_calibration_start():
    protocol = valid_protocol()
    protocol["split"]["calibration_started_at"] = protocol["split"]["blind_holdout_frozen_at"]
    with pytest.raises(CalibrationProtocolError, match="blind holdout must be frozen before calibration begins"):
        validate_calibration_protocol(protocol)


def test_ev06_rejects_nonfinite_prior_values():
    protocol = valid_protocol()
    protocol["parameter_priors"][0]["parameters"]["sigma"] = float("nan")
    with pytest.raises(CalibrationProtocolError, match="finite numbers"):
        validate_calibration_protocol(protocol)


def test_ev06_rejects_likelihood_covariance_not_bound_to_dataset_manifest():
    protocol = valid_protocol()
    protocol["likelihoods"][0]["covariance_sha256"] = "e" * 64
    with pytest.raises(CalibrationProtocolError, match="covariance hash does not match"):
        validate_calibration_protocol(protocol)


def test_ev06_rejects_nonfinite_predictive_bounds_and_convergence_thresholds():
    protocol = valid_protocol()
    protocol["posterior_predictive_checks"][0]["acceptance_lower"] = float("nan")
    with pytest.raises(CalibrationProtocolError, match="bounds must be finite"):
        validate_calibration_protocol(protocol)

    protocol = valid_protocol()
    protocol["calibration_algorithm"]["maximum_rhat"] = float("inf")
    with pytest.raises(CalibrationProtocolError, match="maximum_rhat must be finite"):
        validate_calibration_protocol(protocol)


def test_ev06_rejects_blank_calibration_owners():
    protocol = valid_protocol()
    protocol["blind_holdout_custodian"] = "   "
    with pytest.raises(CalibrationProtocolError, match="must be non-blank"):
        validate_calibration_protocol(protocol)
