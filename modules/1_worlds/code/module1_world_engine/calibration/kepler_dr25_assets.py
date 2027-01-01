"""Selective source acquisition for target-specific Kepler Q1-Q17 DR25 contours.

This module parses, but never executes, the NASA Exoplanet Archive PDM bulk
script. It downloads only the two target FITS files for one KIC, plus the
three shared KeplerPORTs data products and the pinned upstream source file.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlsplit
from typing import Any

from .kepler_dr25 import (
    KEPLERPORTS_COMMIT,
    KEPLERPORTS_REPOSITORY,
    KEPLERPORTS_SCRIPT_BLOB_SHA,
)

PDM_WGET_SCRIPT_URL = (
    "https://exoplanetarchive.ipac.caltech.edu/bulk_data_download/wget_PDM.bat"
)
ARCHIVE_HOST = "exoplanetarchive.ipac.caltech.edu"
RAW_GITHUB_BASE = (
    "https://raw.githubusercontent.com/nasa/KeplerPORTs/"
    + KEPLERPORTS_COMMIT
)
PDM_SCRIPT_MAX_BYTES = 128 * 1024 * 1024
DEFAULT_ASSET_MAX_BYTES = 64 * 1024 * 1024
SHARED_ASSETS = {
    "detection_efficiency_hdf5": {
        "filename": "detectEffData_alpha12_02272017.h5",
        "git_blob_sha": "7e1a42d11ee5e3f443deb147acba1bfb11885d70",
    },
    "detection_efficiency_base_ascii": {
        "filename": "detectEffData_alpha_base_02272017.txt",
        "git_blob_sha": "df0936267c18186593fb42dcda18a0dfc1fa9b22",
    },
    "detection_efficiency_cdpp_slopes_ascii": {
        "filename": "detectEffData_alpha12_SlopeLongShort_02272017.txt",
        "git_blob_sha": "189ca52cebdfc97f63bafc14cf661b97c46798a2",
    },
}


class KeplerDR25AcquisitionError(RuntimeError):
    """Raised when a complete, source-verifiable DR25 target bundle cannot be acquired."""


def _same_https_origin(original_url: str, candidate_url: str) -> bool:
    """Return whether two URLs stay on the same credential-free HTTPS origin.

    The acquisition policy intentionally permits only the default HTTPS port.
    Comparing hostnames alone would allow redirects to alternate ports or
    credential-bearing URLs on the same host.
    """
    try:
        original = urlsplit(original_url)
        candidate = urlsplit(candidate_url)
        return (
            original.scheme == "https"
            and candidate.scheme == "https"
            and bool(original.hostname)
            and original.hostname.casefold() == candidate.hostname.casefold()
            and original.port in (None, 443)
            and candidate.port in (None, 443)
            and original.username is None
            and original.password is None
            and candidate.username is None
            and candidate.password is None
        )
    except ValueError:
        return False


class _HTTPSOnlySameHostRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Reject transport downgrades, origin changes and credential URLs."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _same_https_origin(req.full_url, newurl):
            raise KeplerDR25AcquisitionError(
                f"Kepler DR25 source redirect changed or used an unsafe HTTPS origin: {newurl}"
            )
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _git_blob_sha(payload: bytes) -> str:
    return hashlib.sha1(
        b"blob " + str(len(payload)).encode("ascii") + b"\0" + payload
    ).hexdigest()


def _download_to_file(
    url: str,
    destination: Path,
    *,
    timeout_seconds: float,
    max_bytes: int,
) -> dict[str, Any]:
    requested = urlsplit(url)
    allowed_hosts = {ARCHIVE_HOST, "raw.githubusercontent.com"}
    if (
        requested.hostname not in allowed_hosts
        or not _same_https_origin(url, url)
    ):
        raise KeplerDR25AcquisitionError(
            f"Kepler DR25 source URL must use credential-free HTTPS on an approved "
            f"host and default port: {url}"
        )
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "GenosX-KeplerDR25/1.0"},
    )
    digest = hashlib.sha256()
    byte_count = 0
    opener = urllib.request.build_opener(_HTTPSOnlySameHostRedirectHandler())
    with opener.open(request, timeout=timeout_seconds) as response:
        status = getattr(response, "status", 200)
        if status != 200:
            raise KeplerDR25AcquisitionError(
                f"HTTP {status} while retrieving {url}"
            )
        final_url = response.geturl()
        final = urlsplit(final_url)
        if not _same_https_origin(url, final_url):
            raise KeplerDR25AcquisitionError(
                f"Kepler DR25 source download changed or used an unsafe HTTPS origin: {final_url}"
            )
        content_length = response.headers.get("Content-Length")
        if content_length and int(content_length) > max_bytes:
            raise KeplerDR25AcquisitionError(
                f"Source object exceeds the configured {max_bytes}-byte limit: {url}"
            )
        with destination.open("wb") as output:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                byte_count += len(chunk)
                if byte_count > max_bytes:
                    raise KeplerDR25AcquisitionError(
                        f"Source object exceeded the configured {max_bytes}-byte limit: {url}"
                    )
                digest.update(chunk)
                output.write(chunk)
    if byte_count == 0:
        raise KeplerDR25AcquisitionError(f"Source object was empty: {url}")
    return {
        "requested_url": url,
        "final_url": final_url,
        "size_bytes": byte_count,
        "sha256": digest.hexdigest(),
    }


def _select_target_pdm_urls(script: str, target_id: str) -> dict[str, str]:
    """Select exactly the two target URLs from the official bulk script."""
    if not isinstance(target_id, str) or not re.fullmatch(r"[0-9]{1,9}", target_id):
        raise ValueError("target_id must be a numeric KIC identifier string")
    prefix = f"kplr{int(target_id):09d}"
    wanted = {
        f"{prefix}_dr25_window.fits",
        f"{prefix}_dr25_onesigdepth.fits",
    }
    matches: dict[str, list[str]] = {name: [] for name in wanted}
    for token in re.findall(r"https?://[^\s\"'<>]+", script):
        candidate = token.rstrip("),;]")
        parsed = urlsplit(candidate)
        if parsed.hostname != ARCHIVE_HOST or parsed.scheme != "https":
            continue
        filename = unquote(Path(parsed.path).name)
        if filename in matches:
            matches[filename].append(candidate)
    selected: dict[str, str] = {}
    for filename, urls in matches.items():
        if len(urls) != 1:
            raise KeplerDR25AcquisitionError(
                f"Official PDM wget script must contain exactly one URL for {filename}; "
                f"found {len(urls)}"
            )
        selected[filename] = urls[0]
    origins = {urlsplit(url).netloc for url in selected.values()}
    if origins != {ARCHIVE_HOST}:
        raise KeplerDR25AcquisitionError(
            "Target PDM file URLs do not resolve to the expected NASA Exoplanet Archive host"
        )
    return selected


def download_kepler_dr25_source_assets(
    *,
    target_id: str,
    destination_directory: str | Path,
    timeout_seconds: float = 60.0,
    max_bulk_script_bytes: int = PDM_SCRIPT_MAX_BYTES,
) -> dict[str, Any]:
    """Download only the requested KIC's DR25 assets and the pinned shared model.

    The bulk wget script is retrieved as plain text and parsed. It is never
    executed. Only the two URLs matching the selected KIC are requested.
    Existing destinations are never overwritten; publication is atomic.
    """
    if not isinstance(target_id, str) or not re.fullmatch(r"[0-9]{1,9}", target_id):
        raise ValueError("target_id must be a numeric KIC identifier string")
    if (
        isinstance(timeout_seconds, bool)
        or not isinstance(timeout_seconds, (int, float))
        or not 0 < float(timeout_seconds) <= 300
    ):
        raise ValueError("timeout_seconds must be in (0, 300]")
    if (
        isinstance(max_bulk_script_bytes, bool)
        or not isinstance(max_bulk_script_bytes, int)
        or not 1024 <= max_bulk_script_bytes <= PDM_SCRIPT_MAX_BYTES
    ):
        raise ValueError(
            f"max_bulk_script_bytes must be between 1024 and {PDM_SCRIPT_MAX_BYTES}"
        )

    destination = Path(destination_directory).expanduser()
    if not destination.is_absolute():
        raise ValueError("destination_directory must be an absolute path")
    destination = destination.resolve()
    repository = Path(__file__).resolve().parents[5]
    if destination == repository or destination.is_relative_to(repository):
        raise ValueError("Kepler DR25 acquisition must be stored outside the GenosX checkout")
    if destination.exists():
        raise FileExistsError(
            f"Kepler DR25 source destination already exists; refusing to overwrite: {destination}"
        )
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".kepler_dr25-", dir=destination.parent))
    try:
        script_path = stage / "wget_PDM.bat"
        script_metadata = _download_to_file(
            PDM_WGET_SCRIPT_URL,
            script_path,
            timeout_seconds=float(timeout_seconds),
            max_bytes=max_bulk_script_bytes,
        )
        script_bytes = script_path.read_bytes()
        try:
            script_text = script_bytes.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise KeplerDR25AcquisitionError(
                "Official PDM download script is not valid UTF-8 text"
            ) from exc
        target_urls = _select_target_pdm_urls(script_text, target_id)

        requested = [
            (
                "window_function_fits",
                f"kplr{int(target_id):09d}_dr25_window.fits",
                target_urls[f"kplr{int(target_id):09d}_dr25_window.fits"],
                DEFAULT_ASSET_MAX_BYTES,
                None,
            ),
            (
                "one_sigma_depth_fits",
                f"kplr{int(target_id):09d}_dr25_onesigdepth.fits",
                target_urls[f"kplr{int(target_id):09d}_dr25_onesigdepth.fits"],
                DEFAULT_ASSET_MAX_BYTES,
                None,
            ),
            *[
                (
                    role,
                    details["filename"],
                    f"{RAW_GITHUB_BASE}/{details['filename']}",
                    DEFAULT_ASSET_MAX_BYTES,
                    details["git_blob_sha"],
                )
                for role, details in SHARED_ASSETS.items()
            ],
            (
                "pinned_keplerports_source",
                "KeplerPORTs.py",
                f"{RAW_GITHUB_BASE}/KeplerPORTs.py",
                DEFAULT_ASSET_MAX_BYTES,
                KEPLERPORTS_SCRIPT_BLOB_SHA,
            ),
        ]
        asset_records = []
        for role, filename, url, max_bytes, expected_git_blob in requested:
            path = stage / filename
            download = _download_to_file(
                url,
                path,
                timeout_seconds=float(timeout_seconds),
                max_bytes=max_bytes,
            )
            payload = path.read_bytes()
            actual_git_blob = _git_blob_sha(payload)
            if expected_git_blob is not None and actual_git_blob != expected_git_blob:
                raise KeplerDR25AcquisitionError(
                    f"Pinned NASA Git blob mismatch for {filename}: {actual_git_blob}"
                )
            asset_records.append({
                "role": role,
                "path": filename,
                **download,
                "git_blob_sha": actual_git_blob,
                "pinned_git_blob_sha": expected_git_blob,
            })

        script_record = {
            "requested_url": PDM_WGET_SCRIPT_URL,
            **script_metadata,
            "executed": False,
            "target_urls_selected": target_urls,
        }
        manifest = {
            "schema_version": "1.0",
            "data_release": "Q1-Q17 DR25",
            "target_id": target_id,
            "retrieved_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "retrieval_script": script_record,
            "pinned_software_source": {
                "repository": KEPLERPORTS_REPOSITORY,
                "commit_sha": KEPLERPORTS_COMMIT,
                "source_path": "KeplerPORTs.py",
                "source_git_blob_sha": KEPLERPORTS_SCRIPT_BLOB_SHA,
            },
            "assets": asset_records,
            "scope": "one target KIC plus three shared model assets and pinned KeplerPORTs.py; no bulk-script execution",
        }
        (stage / "source_manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        stage.rename(destination)
        return {
            "status": "verified_source_assets_acquired",
            "target_id": target_id,
            "data_root": str(destination),
            "manifest_path": str(destination / "source_manifest.json"),
            "asset_count": len(asset_records),
            "total_asset_bytes": sum(item["size_bytes"] for item in asset_records),
            "bulk_script_executed": False,
            "source_manifest": manifest,
        }
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise
