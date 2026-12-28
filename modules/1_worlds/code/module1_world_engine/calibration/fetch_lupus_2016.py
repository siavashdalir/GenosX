"""Explicit, provenance-preserving acquisition of the Lupus 2016 CDS tables.

The downloader is opt-in. It stores immutable source files outside the Git
checkout, validates the catalog row/detection totals, and records retrieval
URLs, UTC time, byte counts and SHA-256 digests. It does not fit formation
priors or convert dust/gas measurements into disk masses.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import shutil
import tempfile
from typing import Any
from urllib.request import Request, urlopen

from .lupus_2016 import (
    _REFERENCE_DETECTION_COUNTS,
    _REFERENCE_TABLE_ROW_COUNTS,
    load_lupus_2016,
)

CATALOG_ID = "J/ApJ/828/46"
PAPER_DOI = "10.3847/0004-637X/828/1/46"
BASE_URL = "https://cdsarc.cds.unistra.fr/ftp/J/ApJ/828/46"
SOURCE_FILES = ("ReadMe", "table1.dat", "table2.dat", "table3.dat")
DEFAULT_DATA_DIRECTORY = (
    Path.home() / ".local" / "share" / "genosx" / "reference-data" / "lupus_2016"
)
USER_AGENT = "GenosX scientific-data importer/1.0 (CDS VizieR catalog J/ApJ/828/46)"


class LupusDatasetIntegrityError(RuntimeError):
    """The downloaded Lupus dataset does not match its published source contract."""


def _repository_root() -> Path:
    return Path(__file__).resolve().parents[4]


def _resolve_destination(destination: str | Path | None) -> Path:
    root = Path(destination).expanduser() if destination is not None else DEFAULT_DATA_DIRECTORY
    if not root.is_absolute():
        root = Path.cwd() / root
    root = root.resolve()
    repository = _repository_root()
    if root == repository or repository in root.parents:
        raise ValueError(
            "Lupus reference data must be stored outside the GenosX source checkout."
        )
    return root


def _download_file(url: str, destination: Path, *, timeout: float) -> None:
    request = Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urlopen(request, timeout=timeout) as response:
            status = getattr(response, "status", 200)
            if status != 200:
                raise LupusDatasetIntegrityError(
                    f"CDS returned HTTP status {status} for {url}"
                )
            payload = response.read(20 * 1024 * 1024 + 1)
    except Exception as exc:
        raise RuntimeError(f"Unable to download CDS source {url}: {exc}") from exc
    if not payload or len(payload) > 20 * 1024 * 1024:
        raise LupusDatasetIntegrityError(
            f"CDS source {url} is empty or exceeds the 20 MiB per-file safety limit."
        )
    destination.write_bytes(payload)


def _file_metadata(path: Path) -> dict[str, Any]:
    payload = path.read_bytes()
    return {
        "path": path.name,
        "size_bytes": len(payload),
        "sha256": hashlib.sha256(payload).hexdigest(),
    }


def verify_lupus_2016_dataset(directory: str | Path) -> dict[str, Any]:
    """Verify source-file hashes and the published Lupus catalog invariants."""
    root = Path(directory).expanduser().resolve()
    manifest_path = root / "source_manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Missing Lupus source manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("catalog_id") != CATALOG_ID or manifest.get("paper_doi") != PAPER_DOI:
        raise LupusDatasetIntegrityError("Lupus source manifest identifies a different catalog.")
    file_rows = manifest.get("source_files")
    if not isinstance(file_rows, list):
        raise LupusDatasetIntegrityError("Lupus source manifest has no source_files list.")
    recorded = {row.get("path"): row for row in file_rows if isinstance(row, dict)}
    if set(recorded) != set(SOURCE_FILES):
        raise LupusDatasetIntegrityError(
            f"Lupus source manifest must contain exactly {SOURCE_FILES}."
        )
    for name in SOURCE_FILES:
        path = root / name
        if not path.is_file():
            raise LupusDatasetIntegrityError(f"Lupus source file is missing: {name}")
        actual = _file_metadata(path)
        expected = recorded[name]
        if actual["size_bytes"] != expected.get("size_bytes"):
            raise LupusDatasetIntegrityError(f"Lupus source byte-size mismatch: {name}")
        if actual["sha256"] != expected.get("sha256"):
            raise LupusDatasetIntegrityError(f"Lupus source SHA-256 mismatch: {name}")

    catalog = load_lupus_2016(root)
    if not catalog.row_counts_match_reference:
        raise LupusDatasetIntegrityError(
            "Lupus table row counts differ from the CDS ReadMe: "
            + "; ".join(catalog.row_count_warnings)
        )
    if not catalog.detection_counts_match_reference:
        raise LupusDatasetIntegrityError(
            "Lupus detection totals differ from the published reference: "
            + "; ".join(catalog.detection_count_warnings)
        )
    return {
        "status": "verified",
        "catalog_id": CATALOG_ID,
        "paper_doi": PAPER_DOI,
        "parent_sample_count": catalog.parent_sample_count,
        "observed_target_count": catalog.observed_target_count,
        "source_table_row_counts": dict(catalog.source_table_row_counts),
        "detection_counts": dict(catalog.detection_counts),
        "source_table_sha256": dict(catalog.source_table_sha256),
    }


def download_lupus_2016_catalog(
    destination: str | Path | None = None,
    *,
    timeout_seconds: float = 30.0,
) -> dict[str, Any]:
    """Download and verify the original CDS ReadMe and three fixed-width tables.

    Existing datasets are never overwritten. The function can be rerun against
    an existing verified directory and returns the existing source manifest.
    """
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)):
        raise ValueError("timeout_seconds must be a finite positive number")
    if not 0.0 < float(timeout_seconds) <= 300.0:
        raise ValueError("timeout_seconds must be in (0, 300]")
    root = _resolve_destination(destination)
    if root.exists():
        verify_lupus_2016_dataset(root)
        return json.loads((root / "source_manifest.json").read_text(encoding="utf-8"))

    root.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".lupus_2016-", dir=root.parent))
    try:
        source_urls = {}
        for name in SOURCE_FILES:
            url = f"{BASE_URL}/{name}"
            _download_file(url, stage / name, timeout=float(timeout_seconds))
            source_urls[name] = url

        catalog = load_lupus_2016(stage)
        if not catalog.row_counts_match_reference:
            raise LupusDatasetIntegrityError(
                "Downloaded table row counts do not match the CDS ReadMe: "
                + "; ".join(catalog.row_count_warnings)
            )
        if not catalog.detection_counts_match_reference:
            raise LupusDatasetIntegrityError(
                "Downloaded detection totals do not match the published values: "
                + "; ".join(catalog.detection_count_warnings)
            )
        manifest = {
            "manifest_schema_version": "1.0",
            "catalog_id": CATALOG_ID,
            "paper_doi": PAPER_DOI,
            "citation": (
                "Ansdell et al. (2016), ApJ 828, 46, "
                "doi:10.3847/0004-637X/828/1/46"
            ),
            "publisher_archive": "CDS/VizieR",
            "retrieval_base_url": BASE_URL,
            "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
            "parent_sample_count": catalog.parent_sample_count,
            "observed_target_count": catalog.observed_target_count,
            "expected_table_row_counts": dict(_REFERENCE_TABLE_ROW_COUNTS),
            "source_table_row_counts": dict(catalog.source_table_row_counts),
            "expected_detection_counts": dict(_REFERENCE_DETECTION_COUNTS),
            "detection_counts": dict(catalog.detection_counts),
            "absolute_flux_calibration_fraction": catalog.absolute_flux_calibration_fraction,
            "continuum_statistical_error_excludes_calibration": (
                catalog.continuum_statistical_error_excludes_calibration
            ),
            "source_urls": source_urls,
            "source_files": [_file_metadata(stage / name) for name in SOURCE_FILES],
            "ingestion_policy": {
                "raw_tables_preserved_without_rewriting": True,
                "limit_flags_preserved": True,
                "signed_continuum_fluxes_preserved": True,
                "unobserved_parent_sample_targets_are_not_nondetections": True,
                "dust_and_gas_masses_are_not_treated_as_direct_disk_masses": True,
                "model_prior_fitting_performed": False,
            },
        }
        manifest_path = stage / "source_manifest.json"
        manifest_path.write_text(
            json.dumps(manifest, indent=2, sort_keys=True, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        # Verify the files and manifest before exposing the completed directory.
        verify_lupus_2016_dataset(stage)
        try:
            stage.rename(root)
        except FileExistsError:
            verify_lupus_2016_dataset(root)
            return json.loads((root / "source_manifest.json").read_text(encoding="utf-8"))
        return manifest
    finally:
        if stage.exists():
            shutil.rmtree(stage, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_DATA_DIRECTORY)
    parser.add_argument("--timeout", type=float, default=30.0)
    args = parser.parse_args(argv)
    manifest = download_lupus_2016_catalog(args.output, timeout_seconds=args.timeout)
    print(json.dumps(manifest, indent=2, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
