#!/usr/bin/env python3
"""Run bounded live-data validation for EV-04 and EV-05.

This opt-in integration runner downloads the official Lupus 2016 catalog and
one Kepler DR25 target's source assets, then executes the importer and a small
NASA KeplerPORTs contour/observation experiment. It never runs full production
world generation or a population-scale survey simulation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import random
import re
import subprocess
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

import numpy as np

from module1_world_engine.calibration.fetch_lupus_2016 import (
    download_lupus_2016_catalog,
    verify_lupus_2016_dataset,
)
from module1_world_engine.calibration.lupus_2016 import load_lupus_2016
from module1_world_engine.calibration.kepler_dr25_assets import (
    download_kepler_dr25_source_assets,
)
from module1_world_engine.calibration.kepler_dr25 import (
    _keplerports_common_period_domain,
    _load_pinned_keplerports_module,
    build_kepler_dr25_completeness_product,
    simulate_kepler_dr25_observations,
    verify_kepler_dr25_completeness_product,
)
from module1_world_engine.calibration.observation_operators import (
    ContinuumObservationSettings,
    simulate_lupus_continuum_observations,
)


TARGET_ID = "3429335"
NASA_EXAMPLE_TARGET_PARAMETERS = {
    "stellar_radius_solar": 0.798,
    "logg_cgs": 4.578,
    "effective_temperature_K": 5554.0,
    "cdpp_slope_long": -0.4564,
    "cdpp_slope_short": -0.7051,
    "duty_cycle": 0.874,
    "data_span_days": 1458.93,
    "limb_darkening_coefficients": [0.4869, 0.05340, 0.5129, -0.3007],
    "eccentricity": 0.0,
}


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def _external_output_root(path: Path) -> Path:
    repository = Path(__file__).resolve().parents[1]
    output = path.expanduser().resolve()
    if output == repository or output.is_relative_to(repository):
        raise ValueError("EV live-validation outputs must be outside the Git checkout")
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"Refusing to overwrite a non-empty output directory: {output}")
    output.mkdir(parents=True, exist_ok=True)
    return output




def _supported_period_grid(
    data_root: Path,
    *,
    target_id: str,
    target_parameters: dict[str, Any],
    coordinate_count: int = 101,
) -> list[float]:
    """Choose a bounded log grid within the target FITS and NASA duration domains."""
    if isinstance(coordinate_count, bool) or not isinstance(coordinate_count, int) or not 2 <= coordinate_count <= 500:
        raise ValueError("coordinate_count must be an integer in [2, 500]")
    module = _load_pinned_keplerports_module(data_root)
    lower, upper = _keplerports_common_period_domain(module, data_root, target_id)
    candidates = np.geomspace(lower, upper, 2001)
    duration_hours = np.asarray(
        module.transit_duration_zero(
            target_parameters["stellar_radius_solar"],
            target_parameters["logg_cgs"],
            candidates,
            0.0,
        ),
        dtype=float,
    ).reshape(-1)
    if duration_hours.shape != candidates.shape or not np.all(np.isfinite(duration_hours)):
        raise RuntimeError("Pinned NASA code returned an invalid transit-duration vector")
    supported = np.flatnonzero(
        (duration_hours >= 1.5) & (duration_hours <= 14.99)
    )
    if supported.size < coordinate_count:
        raise RuntimeError(
            "The requested bounded grid cannot be populated inside both the target FITS "
            "period domain and NASA's searched transit-duration domain."
        )
    selected_indices = np.rint(
        np.linspace(int(supported[0]), int(supported[-1]), coordinate_count)
    ).astype(int)
    periods = candidates[selected_indices]
    if len(np.unique(periods)) != coordinate_count:
        raise RuntimeError("The selected bounded period grid contains duplicate coordinates")
    return [float(value) for value in periods]


def _source_revision() -> tuple[str, bool]:
    repository = Path(__file__).resolve().parents[1]
    head = subprocess.run(
        ["git", "-C", str(repository), "rev-parse", "HEAD"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    if not re.fullmatch(r"[0-9a-f]{40}", head):
        raise RuntimeError("Unable to resolve an exact 40-character Git commit SHA")
    requested = os.environ.get("GENOSX_SOURCE_SHA")
    if requested is not None and requested != head:
        raise RuntimeError(
            f"GENOSX_SOURCE_SHA {requested!r} does not match checked-out HEAD {head!r}"
        )
    dirty = subprocess.run(
        ["git", "-C", str(repository), "status", "--porcelain", "--untracked-files=all"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    return head, not bool(dirty)


def _runtime_versions() -> dict[str, str]:
    versions = {"python": platform.python_version()}
    for distribution in ("numpy", "scipy", "astropy", "h5py"):
        try:
            versions[distribution] = version(distribution)
        except PackageNotFoundError as exc:
            raise RuntimeError(
                f"Required EV-04/05 runtime distribution is missing: {distribution}"
            ) from exc
    return versions


def _validate_bundle_schema(manifest: dict[str, Any]) -> None:
    import jsonschema

    schema_path = (
        Path(__file__).resolve().parents[1]
        / "modules" / "1_worlds" / "schemas"
        / "ev04_ev05_live_validation_bundle_manifest.schema.json"
    )
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator(schema).validate(manifest)


def build_bundle_manifest(
    output_root: Path,
    *,
    source_commit_sha: str,
    working_tree_clean: bool,
    completed_at_utc: str,
) -> dict[str, Any]:
    root = Path(output_root).expanduser().resolve(strict=True)
    if not root.is_dir():
        raise ValueError("bundle output root must be a directory")
    if not re.fullmatch(r"[0-9a-f]{40}", source_commit_sha):
        raise ValueError("source_commit_sha must be a full lowercase Git SHA")
    if not isinstance(working_tree_clean, bool):
        raise ValueError("working_tree_clean must be a boolean")
    timestamp = datetime.fromisoformat(completed_at_utc.replace("Z", "+00:00"))
    if timestamp.tzinfo is None:
        raise ValueError("completed_at_utc must include a timezone")

    files: list[dict[str, Any]] = []
    total_bytes = 0
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"symlinks are not permitted in the EV evidence bundle: {path}")
        if not path.is_file() or path.name == "bundle_manifest.json":
            continue
        resolved = path.resolve(strict=True)
        if not resolved.is_relative_to(root):
            raise ValueError(f"bundle file escapes output root: {path}")
        payload = path.read_bytes()
        files.append({
            "path": path.relative_to(root).as_posix(),
            "size_bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
        })
        total_bytes += len(payload)

    manifest: dict[str, Any] = {
        "schema_version": "1.0",
        "suite": "bounded_live_survey_reference_validation",
        "source_commit_sha": source_commit_sha,
        "working_tree_clean": working_tree_clean,
        "completed_at_utc": timestamp.astimezone(timezone.utc).isoformat(),
        "production_generation": False,
        "full_population_generation": False,
        "runtime_versions": _runtime_versions(),
        "file_count": len(files),
        "total_bytes": total_bytes,
        "files": files,
    }
    canonical = json.dumps(
        manifest, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")
    manifest["manifest_sha256"] = hashlib.sha256(canonical).hexdigest()
    _validate_bundle_schema(manifest)
    return manifest


def verify_bundle_manifest(output_root: Path) -> dict[str, Any]:
    root = Path(output_root).expanduser().resolve(strict=True)
    manifest_path = root / "bundle_manifest.json"
    if not manifest_path.is_file() or manifest_path.is_symlink():
        raise FileNotFoundError("EV live-validation bundle_manifest.json is missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    _validate_bundle_schema(manifest)
    recorded_hash = manifest.get("manifest_sha256")
    unsigned = {key: value for key, value in manifest.items() if key != "manifest_sha256"}
    expected_hash = hashlib.sha256(
        json.dumps(
            unsigned, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode("utf-8")
    ).hexdigest()
    if recorded_hash != expected_hash:
        raise ValueError("EV live-validation bundle manifest self-hash mismatch")

    rows = manifest.get("files")
    if not isinstance(rows, list):
        raise ValueError("EV live-validation bundle manifest files must be an array")
    listed: set[str] = set()
    byte_count = 0
    for candidate in root.rglob("*"):
        if candidate.is_symlink():
            raise ValueError(f"symlinks are not permitted in the verified EV bundle: {candidate}")

    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("EV live-validation bundle file entries must be objects")
        relative = row.get("path")
        if not isinstance(relative, str) or not relative:
            raise ValueError("EV live-validation bundle file path must be non-empty")
        relative_path = Path(relative)
        if relative_path.is_absolute() or any(part in {"", ".", ".."} for part in relative_path.parts):
            raise ValueError(f"unsafe EV live-validation bundle path: {relative!r}")
        if relative in listed or relative == "bundle_manifest.json":
            raise ValueError(f"duplicate or reserved EV live-validation bundle path: {relative!r}")
        listed.add(relative)
        candidate = root / relative_path
        if candidate.is_symlink():
            raise ValueError(f"EV live-validation bundle path is a symlink: {relative}")
        path = candidate.resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError(f"EV live-validation bundle file is missing or unsafe: {relative}")
        payload = path.read_bytes()
        if len(payload) != row.get("size_bytes"):
            raise ValueError(f"EV live-validation bundle byte-size mismatch: {relative}")
        if hashlib.sha256(payload).hexdigest() != row.get("sha256"):
            raise ValueError(f"EV live-validation bundle SHA-256 mismatch: {relative}")
        byte_count += len(payload)

    actual = {
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_file() and not path.is_symlink() and path.name != "bundle_manifest.json"
    }
    if listed != actual:
        raise ValueError(
            "EV live-validation bundle file set changed after manifest creation: "
            f"missing={sorted(actual - listed)}, unexpected={sorted(listed - actual)}"
        )
    if manifest.get("file_count") != len(rows) or manifest.get("total_bytes") != byte_count:
        raise ValueError("EV live-validation bundle aggregate accounting mismatch")
    return {
        "status": "verified",
        "manifest_sha256": recorded_hash,
        "file_count": len(rows),
        "total_bytes": byte_count,
        "source_commit_sha": manifest["source_commit_sha"],
    }


def run(output_dir: Path) -> dict[str, Any]:
    source_commit_sha, working_tree_clean = _source_revision()
    output = _external_output_root(output_dir)

    # EV-04: acquire the exact published ReadMe + three raw CDS tables and
    # verify the parsed 93/89/89 row totals and 62/36/11 detection totals.
    lupus_root = output / "ev04" / "lupus_2016_source"
    lupus_manifest = download_lupus_2016_catalog(lupus_root)
    lupus_verification = verify_lupus_2016_dataset(lupus_root)
    lupus_catalog = load_lupus_2016(lupus_root)
    if not lupus_catalog.row_counts_match_reference:
        raise RuntimeError("Live Lupus catalog row counts do not match the published ReadMe")
    if not lupus_catalog.detection_counts_match_reference:
        raise RuntimeError("Live Lupus catalog detection totals do not match the published values")
    ev04 = {
        "status": "live_source_acquired_and_verified",
        "catalog_id": lupus_verification["catalog_id"],
        "paper_doi": lupus_verification["paper_doi"],
        "parent_sample_count": lupus_verification["parent_sample_count"],
        "observed_target_count": lupus_verification["observed_target_count"],
        "source_table_row_counts": lupus_verification["source_table_row_counts"],
        "detection_counts": lupus_verification["detection_counts"],
        "source_file_count": len(lupus_manifest["source_files"]),
        "source_manifest_path": (lupus_root / "source_manifest.json").relative_to(output).as_posix(),
    }
    _write_json(output / "ev04" / "verification.json", ev04)

    # Run the Lupus continuum operator against real sample membership, target
    # distances and RMS values, with explicitly synthetic latent dust masses.
    latent_rng = random.Random(20261228)
    lupus_operator_targets = []
    for target in lupus_catalog.targets:
        row = {
            "target_id": target.source_name,
            "observed_by_alma": target.observed_by_alma,
        }
        if target.observed_by_alma:
            row["distance_pc"] = float(target.stellar["distance_pc"])
            row["rms_mjy_per_beam"] = float(
                target.continuum["image_rms_mjy_per_beam"]
            )
            row["dust_mass_earth"] = math.exp(
                latent_rng.gauss(math.log(10.0), 0.8)
            )
        lupus_operator_targets.append(row)
    lupus_observation = simulate_lupus_continuum_observations(
        lupus_operator_targets,
        seed=20261228,
        settings=ContinuumObservationSettings(),
        calibration_standard_normal=0.0,
    )
    lupus_observation_path = (
        output / "ev05" / "lupus_continuum_synthetic_observation.json"
    )
    _write_json(lupus_observation_path, lupus_observation)

    # EV-05 Kepler branch: acquire one KIC only, run a bounded NASA contour.
    kepler_root = output / "ev05" / f"kic_{TARGET_ID}_source"
    acquisition = download_kepler_dr25_source_assets(
        target_id=TARGET_ID,
        destination_directory=kepler_root,
        timeout_seconds=60.0,
    )
    periods = _supported_period_grid(
        kepler_root,
        target_id=TARGET_ID,
        target_parameters=NASA_EXAMPLE_TARGET_PARAMETERS,
        coordinate_count=101,
    )
    radii = np.geomspace(0.5, 15.0, 101).tolist()
    product = build_kepler_dr25_completeness_product(
        target_id=TARGET_ID,
        target_parameters=NASA_EXAMPLE_TARGET_PARAMETERS,
        data_root=kepler_root,
        period_days=periods,
        planet_radius_earth=radii,
        numpy_random_seed=20261228,
        product_id=f"kic-{TARGET_ID}-dr25-live-reference",
    )
    product_verification = verify_kepler_dr25_completeness_product(product)
    product_path = output / "ev05" / "kepler_dr25_completeness_product.json"
    _write_json(product_path, product)

    stellar_radius = NASA_EXAMPLE_TARGET_PARAMETERS["stellar_radius_solar"]
    stellar_mass = (
        10.0 ** NASA_EXAMPLE_TARGET_PARAMETERS["logg_cgs"]
        * stellar_radius ** 2
        / 10.0 ** 4.437
    )
    synthetic_planets = []
    period_indices = np.rint(
        np.linspace(0, len(periods) - 1, 6)
    ).astype(int)
    synthetic_periods = [periods[int(index)] for index in period_indices]
    for period in synthetic_periods:
        semimajor_axis = (
            stellar_mass ** (1.0 / 3.0)
            * (period / 365.25) ** (2.0 / 3.0)
        )
        for radius in (0.5, 1.0, 2.0, 5.0, 10.0):
            synthetic_planets.append({
                "target_id": TARGET_ID,
                "planet_id": f"kic-{TARGET_ID}-synthetic-p{int(period)}-r{radius:g}",
                "stellar_radius_solar": stellar_radius,
                "planet_radius_earth": radius,
                "semimajor_axis_au": semimajor_axis,
                "orbital_period_days": period,
                "eccentricity": 0.0,
                "completeness_product_id": product["product_id"],
            })
    observation = simulate_kepler_dr25_observations(
        synthetic_planets,
        completeness_products=[product],
        seed=20261228,
    )
    observation_path = output / "ev05" / "synthetic_recovery_observation.json"
    _write_json(observation_path, observation)

    ev05 = {
        "status": "live_source_acquired_contour_generated_and_operator_executed",
        "target_id": TARGET_ID,
        "acquired_asset_count": acquisition["asset_count"],
        "acquired_asset_bytes": acquisition["total_asset_bytes"],
        "pinned_nasa_commit": product["software_source"]["commit_sha"],
        "pinned_nasa_source_blob_sha": product["software_source"]["source_blob_sha"],
        "product_manifest_sha256": product_verification["product_manifest_sha256"],
        "contour_sha256": product_verification["contour_sha256"],
        "contour_grid_shape": [len(radii), len(periods)],
        "period_domain_days": [periods[0], periods[-1]],
        "synthetic_period_samples_days": synthetic_periods,
        "synthetic_planet_count": observation["planet_count"],
        "synthetic_detected_candidate_count": observation["detected_candidate_count"],
        "lupus_operator_parent_target_count": lupus_observation["sample_accounting"]["parent_target_count"],
        "lupus_operator_observed_target_count": lupus_observation["sample_accounting"]["observed_target_count"],
        "lupus_operator_not_observed_target_count": lupus_observation["sample_accounting"]["not_observed_target_count"],
        "lupus_operator_detected_target_count": lupus_observation["sample_accounting"]["detected_target_count"],
        "lupus_operator_sha256": lupus_observation["observation_sha256"],
        "lupus_operator_latent_mass_source": "synthetic_lognormal_smoke_test_not_empirical_fit",
        "lupus_operator_observation_path": lupus_observation_path.relative_to(output).as_posix(),
        "product_path": product_path.relative_to(output).as_posix(),
        "observation_path": observation_path.relative_to(output).as_posix(),
    }
    _write_json(output / "ev05" / "verification.json", ev05)

    summary = {
        "schema_version": "1.0",
        "suite": "bounded_live_survey_reference_validation",
        "production_generation": False,
        "full_population_generation": False,
        "output_root": ".",
        "ev04": ev04,
        "ev05": ev05,
        "limitations": [
            "EV-04 validation covers the Lupus 2016 catalog only; it does not fit formation priors.",
            "The Lupus continuum operator uses synthetic latent dust masses with real target membership, distances and RMS values; it is not fitted to reported fluxes or dust masses.",
            "EV-05 Kepler validation covers one target and a bounded synthetic planet set; it is not a multi-target occurrence-rate analysis.",
            "EV-06 calibration and EV-07 scientific convergence/release certification are not performed by this runner.",
            "This runner does not generate full planetary worlds or a production population.",
        ],
    }
    _write_json(output / "ev_live_validation_summary.json", summary)
    bundle_manifest = build_bundle_manifest(
        output,
        source_commit_sha=source_commit_sha,
        working_tree_clean=working_tree_clean,
        completed_at_utc=datetime.now(timezone.utc).isoformat(),
    )
    _write_json(output / "bundle_manifest.json", bundle_manifest)
    bundle_verification = verify_bundle_manifest(output)
    summary["bundle_provenance"] = {
        key: value for key, value in bundle_verification.items()
        if key != "manifest_sha256"
    }
    _write_json(output / "ev_live_validation_summary.json", summary)
    # The final manifest hashes the final summary and every immutable source/result file.
    bundle_manifest = build_bundle_manifest(
        output,
        source_commit_sha=source_commit_sha,
        working_tree_clean=working_tree_clean,
        completed_at_utc=bundle_manifest["completed_at_utc"],
    )
    _write_json(output / "bundle_manifest.json", bundle_manifest)
    verify_bundle_manifest(output)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.output_dir)
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
