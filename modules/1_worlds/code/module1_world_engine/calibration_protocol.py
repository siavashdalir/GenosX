"""EV-06 pre-registration and leakage checks for scientific calibration plans.

This module validates the *protocol* for a future calibration run. It does not
load raw survey data, evaluate likelihoods, fit parameters, produce posterior
samples or claim that GenosX has been empirically calibrated.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Mapping
import json
import math

import jsonschema


PROTOCOL_SCHEMA = (
    Path(__file__).resolve().parents[2]
    / "schemas"
    / "ev06_calibration_protocol.schema.json"
)


class CalibrationProtocolError(ValueError):
    """A proposed calibration plan violates its preregistered evidence contract."""


def validate_calibration_protocol(
    protocol: Mapping[str, Any],
) -> dict[str, Any]:
    """Validate the EV-06 protocol, provenance commitments and group separation.

    All dataset and group identifiers are manifest commitments. The raw source
    files themselves must be separately retrieved and SHA-256 verified by the
    EV-04 ingestion layer before a calibration job uses this protocol.
    """
    if not isinstance(protocol, Mapping):
        raise CalibrationProtocolError("calibration protocol must be an object")
    payload = dict(protocol)
    try:
        schema = json.loads(PROTOCOL_SCHEMA.read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator(schema).validate(payload)
    except jsonschema.ValidationError as exc:
        location = ".".join(str(part) for part in exc.absolute_path)
        raise CalibrationProtocolError(
            f"calibration protocol schema violation at {location or '<root>'}: {exc.message}"
        ) from exc
    except OSError as exc:
        raise CalibrationProtocolError(
            f"cannot read EV-06 calibration protocol schema: {exc}"
        ) from exc

    def _time(value: str, field: str) -> datetime:
        try:
            result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise CalibrationProtocolError(f"{field} must be an ISO-8601 timestamp") from exc
        if result.tzinfo is None:
            raise CalibrationProtocolError(f"{field} must include a timezone")
        return result

    split = payload["split"]
    protocol_frozen = _time(split["protocol_frozen_at"], "split.protocol_frozen_at")
    holdout_frozen = _time(split["blind_holdout_frozen_at"], "split.blind_holdout_frozen_at")
    calibration_started = _time(
        split["calibration_started_at"], "split.calibration_started_at"
    )
    if protocol_frozen > holdout_frozen:
        raise CalibrationProtocolError(
            "protocol_frozen_at must be no later than blind_holdout_frozen_at"
        )
    if holdout_frozen >= calibration_started:
        raise CalibrationProtocolError(
            "blind holdout must be frozen before calibration begins"
        )
    calibration_owner = payload["calibration_owner"].strip()
    holdout_custodian = payload["blind_holdout_custodian"].strip()
    if not calibration_owner or not holdout_custodian:
        raise CalibrationProtocolError(
            "calibration_owner and blind_holdout_custodian must be non-blank"
        )
    if calibration_owner.casefold() == holdout_custodian.casefold():
        raise CalibrationProtocolError(
            "blind_holdout_custodian must be independent of calibration_owner"
        )

    datasets = payload["datasets"]
    by_id = {row["dataset_id"]: row for row in datasets}
    if len(by_id) != len(datasets):
        raise CalibrationProtocolError("dataset_id values must be unique")

    expected_roles = {"fit", "validation", "blind_holdout"}
    observed_roles = {row["role"] for row in datasets}
    if observed_roles != expected_roles:
        missing = sorted(expected_roles - observed_roles)
        extra = sorted(observed_roles - expected_roles)
        raise CalibrationProtocolError(
            f"datasets must cover fit, validation and blind_holdout roles; "
            f"missing={missing}, extra={extra}"
        )

    group_owner: dict[str, str] = {}
    manifest_owner: dict[str, str] = {}
    groups_by_role = {
        "fit": set(), "validation": set(), "blind_holdout": set()
    }
    role_counts = {"fit": 0, "validation": 0, "blind_holdout": 0}
    for dataset in datasets:
        role = dataset["role"]
        role_counts[role] += 1
        manifest_hash = dataset["source_manifest_sha256"]
        previous_manifest_role = manifest_owner.get(manifest_hash)
        if previous_manifest_role is not None and previous_manifest_role != role:
            raise CalibrationProtocolError(
                "source manifest is shared across calibration splits: "
                f"manifest {manifest_hash} appears in both "
                f"{previous_manifest_role} and {role}; split manifests must be immutable and role-specific"
            )
        manifest_owner[manifest_hash] = role
        for group_hash in dataset["independent_group_sha256"]:
            previous_role = group_owner.get(group_hash)
            if previous_role is not None and previous_role != role:
                raise CalibrationProtocolError(
                    "independent group leakage across calibration splits: "
                    f"group {group_hash} appears in both {previous_role} and {role}"
                )
            group_owner[group_hash] = role
            groups_by_role[role].add(group_hash)

    holdout_rows = [row for row in datasets if row["role"] == "blind_holdout"]
    if not holdout_rows:
        raise CalibrationProtocolError("at least one blind_holdout dataset is required")
    holdout_manifest_hashes = {row["source_manifest_sha256"] for row in holdout_rows}
    if split["blind_holdout_manifest_sha256"] not in holdout_manifest_hashes:
        raise CalibrationProtocolError(
            "blind_holdout_manifest_sha256 must match a declared blind_holdout dataset manifest"
        )

    fit_ids = {row["dataset_id"] for row in datasets if row["role"] == "fit"}
    validation_ids = {
        row["dataset_id"] for row in datasets if row["role"] == "validation"
    }
    holdout_ids = {
        row["dataset_id"] for row in datasets if row["role"] == "blind_holdout"
    }
    likelihood_dataset_ids = [row["dataset_id"] for row in payload["likelihoods"]]
    if len(likelihood_dataset_ids) != len(set(likelihood_dataset_ids)):
        raise CalibrationProtocolError("likelihood dataset references must be unique")
    for dataset_id in likelihood_dataset_ids:
        if dataset_id not in fit_ids:
            if dataset_id in validation_ids:
                raise CalibrationProtocolError(
                    "validation datasets must not contribute to the parameter-fitting likelihood"
                )
            if dataset_id in holdout_ids:
                raise CalibrationProtocolError(
                    "blind holdout datasets must not be exposed to the fitting likelihood"
                )
            raise CalibrationProtocolError(
                f"likelihood references undeclared dataset {dataset_id!r}"
            )
        dataset = by_id[dataset_id]
        likelihood = next(row for row in payload["likelihoods"] if row["dataset_id"] == dataset_id)
        for field in (
            "observation_operator_id", "observation_operator_version",
            "selection_operator_id", "selection_operator_version",
        ):
            if likelihood[field] != dataset[field]:
                raise CalibrationProtocolError(
                    f"likelihood {likelihood['likelihood_id']!r} {field} does not match "
                    f"dataset {dataset_id!r}"
                )
        if likelihood.get("covariance_sha256") != dataset.get("measurement_covariance_sha256"):
            raise CalibrationProtocolError(
                f"likelihood covariance hash does not match dataset {dataset_id!r} measurement covariance"
            )
        if likelihood["family"] == "custom_versioned" and not likelihood.get("implementation_reference"):
            raise CalibrationProtocolError(
                f"custom likelihood {likelihood['likelihood_id']!r} requires a versioned implementation_reference"
            )
    if fit_ids - set(likelihood_dataset_ids):
        raise CalibrationProtocolError(
            "every fit dataset must be represented by a predeclared likelihood"
        )

    prior_parameter_names = {
        "uniform": {"lower", "upper"},
        "normal": {"mean", "sigma"},
        "lognormal": {"mu", "sigma"},
        "beta": {"alpha", "beta"},
        "gamma": {"shape", "scale"},
        "truncated_normal": {"mean", "sigma", "lower", "upper"},
    }

    def _validate_prior(row: Mapping[str, Any], *, label: str) -> None:
        distribution = row["distribution"]
        parameters = row["parameters"]
        expected = prior_parameter_names[distribution]
        if set(parameters) != expected:
            raise CalibrationProtocolError(
                f"{label} prior parameters for {distribution} must be exactly {sorted(expected)}"
            )
        if any(
            not isinstance(value, (int, float)) or isinstance(value, bool)
            or not math.isfinite(float(value))
            for value in parameters.values()
        ):
            raise CalibrationProtocolError(f"{label} prior parameters must be finite numbers")
        if distribution == "uniform":
            if not parameters["lower"] < parameters["upper"]:
                raise CalibrationProtocolError(f"{label} uniform prior requires lower < upper")
        elif distribution in {"normal", "lognormal"}:
            sigma_key = "sigma"
            if parameters[sigma_key] <= 0:
                raise CalibrationProtocolError(f"{label} {distribution} prior sigma must be positive")
        elif distribution == "beta":
            if parameters["alpha"] <= 0 or parameters["beta"] <= 0:
                raise CalibrationProtocolError(f"{label} beta prior alpha and beta must be positive")
        elif distribution == "gamma":
            if parameters["shape"] <= 0 or parameters["scale"] <= 0:
                raise CalibrationProtocolError(f"{label} gamma prior shape and scale must be positive")
        elif distribution == "truncated_normal":
            if parameters["sigma"] <= 0 or not parameters["lower"] < parameters["upper"]:
                raise CalibrationProtocolError(
                    f"{label} truncated_normal prior requires sigma > 0 and lower < upper"
                )

    parameter_ids = [row["parameter_id"] for row in payload["parameter_priors"]]
    if len(parameter_ids) != len(set(parameter_ids)):
        raise CalibrationProtocolError("parameter prior IDs must be unique")
    parameter_paths = [row["model_parameter_path"] for row in payload["parameter_priors"]]
    if len(parameter_paths) != len(set(parameter_paths)):
        raise CalibrationProtocolError("model_parameter_path values must be unique")
    for row in payload["parameter_priors"]:
        _validate_prior(row, label=row["parameter_id"])

    nuisance_ids = [row["nuisance_id"] for row in payload["nuisance_priors"]]
    if len(nuisance_ids) != len(set(nuisance_ids)):
        raise CalibrationProtocolError("nuisance prior IDs must be unique")
    for row in payload["nuisance_priors"]:
        _validate_prior(row, label=row["nuisance_id"])

    algorithm = payload["calibration_algorithm"]
    for key in ("maximum_rhat",):
        if not math.isfinite(float(algorithm[key])):
            raise CalibrationProtocolError(
                f"calibration_algorithm.{key} must be finite"
            )
    predictive_roles = set()
    predictive_ids = []
    for check in payload["posterior_predictive_checks"]:
        predictive_ids.append(check["metric_id"])
        predictive_roles.add(check["dataset_role"])
        if not math.isfinite(float(check["acceptance_lower"])) or not math.isfinite(float(check["acceptance_upper"])):
            raise CalibrationProtocolError(
                f"posterior predictive check {check['metric_id']!r} bounds must be finite"
            )
        if check["acceptance_lower"] > check["acceptance_upper"]:
            raise CalibrationProtocolError(
                f"posterior predictive check {check['metric_id']!r} has lower bound above upper bound"
            )
    if len(predictive_ids) != len(set(predictive_ids)):
        raise CalibrationProtocolError("posterior predictive metric IDs must be unique")
    if predictive_roles != expected_roles:
        raise CalibrationProtocolError(
            "posterior_predictive_checks must be predeclared for fit, validation and blind_holdout roles"
        )

    return {
        "schema_version": "1.0",
        "protocol_id": payload["protocol_id"],
        "status": "protocol_validated_not_calibrated",
        "calibration_run_performed": False,
        "calibrated_parameter_count": 0,
        "fit_dataset_count": role_counts["fit"],
        "validation_dataset_count": role_counts["validation"],
        "blind_holdout_dataset_count": role_counts["blind_holdout"],
        "fit_independent_group_count": len(groups_by_role["fit"]),
        "validation_independent_group_count": len(groups_by_role["validation"]),
        "blind_holdout_independent_group_count": len(groups_by_role["blind_holdout"]),
        "independent_group_leakage": False,
        "blind_holdout_manifest_frozen_before_calibration": True,
        "blind_holdout_not_used_in_fit_likelihood": True,
        "likelihood_count": len(payload["likelihoods"]),
        "parameter_prior_count": len(parameter_ids),
        "nuisance_prior_count": len(nuisance_ids),
        "limitations": [
            "This validates only protocol structure, manifest commitments and group separation.",
            "Raw files and source manifests must be downloaded and hash-verified by EV-04 ingestion.",
            "The validator does not fit parameters, compute posteriors, test identifiability or assess model discrepancy.",
            "The independent custodian must keep blind-holdout data inaccessible until predictions are frozen.",
        ],
    }


__all__ = ["CalibrationProtocolError", "validate_calibration_protocol"]
