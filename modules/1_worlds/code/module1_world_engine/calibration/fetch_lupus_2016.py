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
from datetime import datetime, timezone
from pathlib import Path
import shutil
import tempfile
from typing import Any
from urllib.request import Request, HTTPRedirectHandler, build_opener
from urllib.parse import urlsplit

from .lupus_2016 import (
    _REFERENCE_DETECTION_COUNTS,
    _REFERENCE_TABLE_ROW_COUNTS,
    load_lupus_2016,
)

CATALOG_ID = "J/ApJ/828/46"
PAPER_DOI = "10.3847/0004-637X/828/1/46"
# CDS moved its archive files below /ftp/cats/. The previous /ftp/ path
# returned 404, while the legacy VizieR mirror hostnames redirect or loop.
# Use the current canonical CDS archive endpoint until a separately verified
# raw-file mirror is available; never treat the HTML ReadMe view as raw data.
BASE_URL = "https://cdsarc.cds.unistra.fr/ftp/cats/J/ApJ/828/46"
MIRROR_BASE_URLS = (BASE_URL,)
SOURCE_FILES = ("ReadMe", "table1.dat", "table2.dat", "table3.dat")
DEFAULT_DATA_DIRECTORY = (
    Path.home() / ".local" / "share" / "genosx" / "reference-data" / "lupus_2016"
)
USER_AGENT = "GenosX scientific-data importer/1.0 (CDS VizieR catalog J/ApJ/828/46)"


class LupusDatasetIntegrityError(RuntimeError):
    """The downloaded Lupus dataset does not match its published source contract."""


class _HTTPSOnlySameHostRedirectHandler(HTTPRedirectHandler):
    """Reject transport downgrades and cross-host redirects for source archives."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        original = urlsplit(req.full_url)
        redirected = urlsplit(newurl)
        if (
            redirected.scheme != "https"
            or redirected.hostname != original.hostname
            or redirected.port not in (None, 443)
            or original.port not in (None, 443)
            or redirected.username is not None
            or redirected.password is not None
        ):
            raise LupusDatasetIntegrityError(
                f"CDS source redirect changed HTTPS origin or archive host: {newurl}"
            )
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _repository_root() -> Path:
    return Path(__file__).resolve().parents[5]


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
    parsed_url = urlsplit(url)
    if parsed_url.scheme != "https" or parsed_url.hostname is None:
        raise LupusDatasetIntegrityError(f"CDS source URL must use HTTPS: {url}")
    request = Request(url, headers={"User-Agent": USER_AGENT})
    try:
        opener = build_opener(_HTTPSOnlySameHostRedirectHandler())
        with opener.open(request, timeout=timeout) as response:
            status = getattr(response, "status", 200)
            final_url = urlsplit(response.geturl())
            if (
                final_url.scheme != "https"
                or final_url.hostname != parsed_url.hostname
                or final_url.port not in (None, 443)
                or parsed_url.port not in (None, 443)
                or final_url.username is not None
                or final_url.password is not None
            ):
                raise LupusDatasetIntegrityError(
                    f"CDS source download changed HTTPS origin or archive host: {response.geturl()}"
                )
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
    if manifest_path.is_symlink():
        raise LupusDatasetIntegrityError("Lupus source manifest must not be a symlink.")
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Missing Lupus source manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("catalog_id") != CATALOG_ID or manifest.get("paper_doi") != PAPER_DOI:
        raise LupusDatasetIntegrityError("Lupus source manifest identifies a different catalog.")
    source_urls = manifest.get("source_urls")
    if not isinstance(source_urls, dict) or set(source_urls) != set(SOURCE_FILES):
        raise LupusDatasetIntegrityError(
            "Lupus source manifest must record the exact retrieval URL for every raw file."
        )
    selected_base_url = manifest.get("retrieval_base_url")
    mirror_policy = manifest.get("retrieval_mirror_policy")
    if selected_base_url not in MIRROR_BASE_URLS:
        raise LupusDatasetIntegrityError(
            "Lupus source manifest records an unapproved retrieval archive."
        )
    if (
        not isinstance(mirror_policy, dict)
        or mirror_policy.get("selected_base_url") != selected_base_url
        or mirror_policy.get("all_source_files_from_one_archive") is not True
    ):
        raise LupusDatasetIntegrityError(
            "Lupus source manifest has inconsistent single-archive mirror provenance."
        )
    expected_source_urls = {
        name: f"{selected_base_url.rstrip('/')}/{name}" for name in SOURCE_FILES
    }
    if source_urls != expected_source_urls:
        raise LupusDatasetIntegrityError(
            "Lupus source manifest must retrieve every raw file from the same "
            "approved archive with its exact catalog-relative path."
        )

    file_rows = manifest.get("source_files")
    if (
        not isinstance(file_rows, list)
        or len(file_rows) != len(SOURCE_FILES)
        or any(not isinstance(row, dict) for row in file_rows)
    ):
        raise LupusDatasetIntegrityError(
            "Lupus source manifest must contain exactly one metadata record per raw file."
        )
    recorded = {row.get("path"): row for row in file_rows}
    if len(recorded) != len(SOURCE_FILES) or set(recorded) != set(SOURCE_FILES):
        raise LupusDatasetIntegrityError(
            f"Lupus source manifest must contain exactly {SOURCE_FILES}, without duplicates."
        )
    for name in SOURCE_FILES:
        path = root / name
        if path.is_symlink():
            raise LupusDatasetIntegrityError(f"Lupus source file must not be a symlink: {name}")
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

    # The manifest is itself an auditable record, not a trusted source of
    # derived catalog statistics. Recompute and compare every summary field.
    expected_summaries = {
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
    }
    for field, expected in expected_summaries.items():
        if manifest.get(field) != expected:
            raise LupusDatasetIntegrityError(
                f"Lupus source manifest summary does not match the verified catalog: {field}."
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
        source_urls: dict[str, str] | None = None
        catalog = None
        mirror_failures: list[str] = []
        selected_base_url: str | None = None

        # Retry the complete immutable bundle against each mirror. This avoids
        # accidentally combining a ReadMe from one archive with tables from a
        # different replica and falls back on parsing/count failures as well as
        # transport errors.
        for base_url in MIRROR_BASE_URLS:
            for name in SOURCE_FILES:
                (stage / name).unlink(missing_ok=True)
            candidate_urls: dict[str, str] = {}
            try:
                for name in SOURCE_FILES:
                    url = f"{base_url.rstrip('/')}/{name}"
                    _download_file(url, stage / name, timeout=float(timeout_seconds))
                    candidate_urls[name] = url

                candidate_catalog = load_lupus_2016(stage)
                if not candidate_catalog.row_counts_match_reference:
                    raise LupusDatasetIntegrityError(
                        "table row counts differ from the CDS ReadMe: "
                        + "; ".join(candidate_catalog.row_count_warnings)
                    )
                if not candidate_catalog.detection_counts_match_reference:
                    raise LupusDatasetIntegrityError(
                        "detection totals differ from the published values: "
                        + "; ".join(candidate_catalog.detection_count_warnings)
                    )
            except Exception as exc:
                mirror_failures.append(f"{base_url}: {type(exc).__name__}: {exc}")
                continue

            source_urls = candidate_urls
            catalog = candidate_catalog
            selected_base_url = base_url
            break

        if catalog is None or source_urls is None or selected_base_url is None:
            raise LupusDatasetIntegrityError(
                "No official Lupus VizieR archive or documented mirror supplied a "
                "complete, parseable catalog matching the published row/detection "
                "totals. Attempts: " + " | ".join(mirror_failures)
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
            "retrieval_base_url": selected_base_url,
            "retrieval_mirror_policy": {
                "attempted_base_urls_in_order": list(MIRROR_BASE_URLS),
                "selected_base_url": selected_base_url,
                "all_source_files_from_one_archive": True,
            },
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
