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
    if holdout_frozen > calibration_started:
        raise CalibrationProtocolError(
            "blind holdout must be frozen before calibration begins"
        )
    if payload["calibration_owner"].strip().casefold() == payload[
        "blind_holdout_custodian"
    ].strip().casefold():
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
    role_counts = {"fit": 0, "validation": 0, "blind_holdout": 0}
    for dataset in datasets:
        role = dataset["role"]
        role_counts[role] += 1
        for group_hash in dataset["independent_group_sha256"]:
            previous_role = group_owner.get(group_hash)
            if previous_role is not None and previous_role != role:
                raise CalibrationProtocolError(
                    "independent group leakage across calibration splits: "
                    f"group {group_hash} appears in both {previous_role} and {role}"
                )
            group_owner[group_hash] = role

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
    if fit_ids - set(likelihood_dataset_ids):
        raise CalibrationProtocolError(
            "every fit dataset must be represented by a predeclared likelihood"
        )

    parameter_ids = [row["parameter_id"] for row in payload["parameter_priors"]]
    if len(parameter_ids) != len(set(parameter_ids)):
        raise CalibrationProtocolError("parameter prior IDs must be unique")
    nuisance_ids = [row["nuisance_id"] for row in payload["nuisance_priors"]]
    if len(nuisance_ids) != len(set(nuisance_ids)):
        raise CalibrationProtocolError("nuisance prior IDs must be unique")

    return {
        "schema_version": "1.0",
        "protocol_id": payload["protocol_id"],
        "status": "protocol_validated_not_calibrated",
        "calibration_run_performed": False,
        "calibrated_parameter_count": 0,
        "fit_dataset_count": role_counts["fit"],
        "validation_dataset_count": role_counts["validation"],
        "blind_holdout_dataset_count": role_counts["blind_holdout"],
        "fit_independent_group_count": sum(
            len(row["independent_group_sha256"])
            for row in datasets if row["role"] == "fit"
        ),
        "validation_independent_group_count": sum(
            len(row["independent_group_sha256"])
            for row in datasets if row["role"] == "validation"
        ),
        "blind_holdout_independent_group_count": sum(
            len(row["independent_group_sha256"])
            for row in datasets if row["role"] == "blind_holdout"
        ),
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
