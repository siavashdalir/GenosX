from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from module1_world_engine.calibration import fetch_lupus_2016


def _catalog(root):
    import hashlib
    from pathlib import Path

    source_hashes = {
        name: hashlib.sha256((Path(root) / name).read_bytes()).hexdigest()
        for name in ("table1.dat", "table2.dat", "table3.dat")
    }
    return SimpleNamespace(
        row_counts_match_reference=True,
        detection_counts_match_reference=True,
        row_count_warnings=(),
        detection_count_warnings=(),
        catalog_id="J/ApJ/828/46",
        paper_doi="10.3847/0004-637X/828/1/46",
        parent_sample_count=93,
        observed_target_count=89,
        source_table_row_counts={
            "table1.dat": 93, "table2.dat": 89, "table3.dat": 89,
        },
        detection_counts={
            "continuum_3sigma": 62, "f13co": 36, "c18o": 11,
        },
        source_table_sha256=source_hashes,
        absolute_flux_calibration_fraction=0.10,
        continuum_statistical_error_excludes_calibration=True,
    )


def _mock_download(url, destination, *, timeout):
    name = destination.name
    destination.write_text(f"official-source-fixture:{name}\\n", encoding="utf-8")


def test_lupus_source_redirects_must_remain_https_and_on_the_same_archive_host():
    from urllib.request import Request

    handler = fetch_lupus_2016._HTTPSOnlySameHostRedirectHandler()
    request = Request("https://cdsarc.cds.unistra.fr/source/ReadMe")
    with pytest.raises(fetch_lupus_2016.LupusDatasetIntegrityError, match="redirect changed"):
        handler.redirect_request(
            request, None, 302, "Found", {}, "http://cdsarc.cds.unistra.fr/source/ReadMe"
        )
    with pytest.raises(fetch_lupus_2016.LupusDatasetIntegrityError, match="redirect changed"):
        handler.redirect_request(
            request, None, 302, "Found", {}, "https://attacker.invalid/source/ReadMe"
        )
    assert handler.redirect_request(
        request, None, 302, "Found", {}, "https://cdsarc.cds.unistra.fr/new/ReadMe"
    ).full_url == "https://cdsarc.cds.unistra.fr/new/ReadMe"
    with pytest.raises(fetch_lupus_2016.LupusDatasetIntegrityError, match="HTTPS origin"):
        handler.redirect_request(
            request, None, 302, "Found", {},
            "https://cdsarc.cds.unistra.fr:8443/source/ReadMe",
        )
    with pytest.raises(fetch_lupus_2016.LupusDatasetIntegrityError, match="HTTPS origin"):
        handler.redirect_request(
            request, None, 302, "Found", {},
            "https://user@cdsarc.cds.unistra.fr/source/ReadMe",
        )


def test_lupus_downloader_records_raw_source_hashes_and_is_idempotent(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch_lupus_2016, "_download_file", _mock_download)
    monkeypatch.setattr(fetch_lupus_2016, "load_lupus_2016", lambda root: _catalog(root))
    destination = tmp_path / "lupus-2016"

    first = fetch_lupus_2016.download_lupus_2016_catalog(destination)
    second = fetch_lupus_2016.download_lupus_2016_catalog(destination)

    assert first == second
    assert first["catalog_id"] == "J/ApJ/828/46"
    assert first["retrieval_base_url"] == fetch_lupus_2016.BASE_URL
    assert set(first["source_urls"]) == set(fetch_lupus_2016.SOURCE_FILES)
    assert all(
        url.startswith(first["retrieval_base_url"] + "/")
        for url in first["source_urls"].values()
    )
    assert first["parent_sample_count"] == 93
    assert first["observed_target_count"] == 89
    assert first["detection_counts"] == {
        "continuum_3sigma": 62, "f13co": 36, "c18o": 11,
    }
    assert {row["path"] for row in first["source_files"]} == {
        "ReadMe", "table1.dat", "table2.dat", "table3.dat",
    }
    assert fetch_lupus_2016.verify_lupus_2016_dataset(destination)["status"] == "verified"
    assert json.loads((destination / "source_manifest.json").read_text())["ingestion_policy"][
        "model_prior_fitting_performed"
    ] is False


def test_lupus_downloader_rejects_source_table_tampering(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch_lupus_2016, "_download_file", _mock_download)
    monkeypatch.setattr(fetch_lupus_2016, "load_lupus_2016", lambda root: _catalog(root))
    destination = tmp_path / "lupus-2016"
    fetch_lupus_2016.download_lupus_2016_catalog(destination)
    target = destination / "table2.dat"
    original = target.read_bytes()
    target.write_bytes(bytes([original[0] ^ 1]) + original[1:])

    with pytest.raises(fetch_lupus_2016.LupusDatasetIntegrityError, match="SHA-256 mismatch"):
        fetch_lupus_2016.verify_lupus_2016_dataset(destination)


def test_lupus_downloader_never_overwrites_an_unmanaged_directory(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch_lupus_2016, "_download_file", _mock_download)
    monkeypatch.setattr(fetch_lupus_2016, "load_lupus_2016", lambda root: _catalog(root))
    destination = tmp_path / "existing"
    destination.mkdir()
    (destination / "operator.txt").write_text("preserve", encoding="utf-8")

    with pytest.raises(FileNotFoundError, match="source manifest"):
        fetch_lupus_2016.download_lupus_2016_catalog(destination)
    assert (destination / "operator.txt").read_text(encoding="utf-8") == "preserve"


def test_lupus_downloader_rejects_storage_inside_repository(tmp_path, monkeypatch):
    repository = tmp_path / "checkout"
    repository.mkdir()
    monkeypatch.setattr(fetch_lupus_2016, "_repository_root", lambda: repository)

    with pytest.raises(ValueError, match="outside the GenosX source checkout"):
        fetch_lupus_2016.download_lupus_2016_catalog(repository / "datasets")


def test_lupus_downloader_falls_back_to_one_documented_mirror_for_all_files(tmp_path, monkeypatch):
    calls = []
    primary, mirror = (
        "https://primary.invalid/J/ApJ/828/46",
        "https://mirror.invalid/J/ApJ/828/46",
    )
    monkeypatch.setattr(
        fetch_lupus_2016, "MIRROR_BASE_URLS", (primary, mirror)
    )

    def fail_primary_then_write_mirror(url, destination, *, timeout):
        calls.append(url)
        if url.startswith(primary):
            raise RuntimeError("simulated primary archive outage")
        destination.write_text(
            f"mirror-source-fixture:{destination.name}\\n",
            encoding="utf-8",
        )

    monkeypatch.setattr(fetch_lupus_2016, "_download_file", fail_primary_then_write_mirror)
    monkeypatch.setattr(fetch_lupus_2016, "load_lupus_2016", lambda root: _catalog(root))
    destination = tmp_path / "lupus-mirror"

    manifest = fetch_lupus_2016.download_lupus_2016_catalog(destination)

    assert manifest["retrieval_base_url"] == mirror
    assert manifest["retrieval_mirror_policy"]["selected_base_url"] == mirror
    assert manifest["retrieval_mirror_policy"]["all_source_files_from_one_archive"] is True
    assert set(manifest["source_urls"].values()) == {
        f"{mirror}/{name}" for name in fetch_lupus_2016.SOURCE_FILES
    }
    assert calls == [
        f"{primary}/ReadMe",
        *[f"{mirror}/{name}" for name in fetch_lupus_2016.SOURCE_FILES],
    ]
    assert fetch_lupus_2016.verify_lupus_2016_dataset(destination)["status"] == "verified"


def test_lupus_downloader_rejects_catalog_without_verified_mirror_source_urls(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch_lupus_2016, "_download_file", _mock_download)
    monkeypatch.setattr(fetch_lupus_2016, "load_lupus_2016", lambda root: _catalog(root))
    destination = tmp_path / "lupus-2016"
    manifest = fetch_lupus_2016.download_lupus_2016_catalog(destination)
    manifest["source_urls"]["table1.dat"] = "https://unapproved.invalid/table1.dat"
    (destination / "source_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )

    with pytest.raises(fetch_lupus_2016.LupusDatasetIntegrityError, match="same approved archive"):
        fetch_lupus_2016.verify_lupus_2016_dataset(destination)


def test_lupus_downloader_reports_all_mirror_failures_without_publishing_partial_data(tmp_path, monkeypatch):
    mirrors = (
        "https://primary.invalid/J/ApJ/828/46",
        "https://cfa.invalid/J/ApJ/828/46",
        "https://idia.invalid/J/ApJ/828/46",
    )
    monkeypatch.setattr(fetch_lupus_2016, "MIRROR_BASE_URLS", mirrors)
    calls = []

    def reject(url, destination, *, timeout):
        calls.append(url)
        raise RuntimeError("offline fixture")

    monkeypatch.setattr(fetch_lupus_2016, "_download_file", reject)
    destination = tmp_path / "unavailable-lupus"

    with pytest.raises(fetch_lupus_2016.LupusDatasetIntegrityError, match="No official Lupus"):
        fetch_lupus_2016.download_lupus_2016_catalog(destination)

    assert len(calls) == len(mirrors)
    assert all(base in str(calls[index]) for index, base in enumerate(mirrors))
    assert not destination.exists()
    assert list(tmp_path.glob(".lupus_2016-*")) == []



def test_lupus_verifier_rejects_unapproved_source_archive_url(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch_lupus_2016, "_download_file", _mock_download)
    monkeypatch.setattr(fetch_lupus_2016, "load_lupus_2016", lambda root: _catalog(root))
    destination = tmp_path / "lupus-unapproved-archive"
    manifest = fetch_lupus_2016.download_lupus_2016_catalog(destination)
    manifest["retrieval_base_url"] = "https://unapproved.invalid/J/ApJ/828/46"
    manifest["retrieval_mirror_policy"]["selected_base_url"] = manifest["retrieval_base_url"]
    manifest["source_urls"]["table1.dat"] = (
        manifest["retrieval_base_url"] + "/table1.dat"
    )
    (destination / "source_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )

    with pytest.raises(
        fetch_lupus_2016.LupusDatasetIntegrityError,
        match="unapproved retrieval archive",
    ):
        fetch_lupus_2016.verify_lupus_2016_dataset(destination)

def test_lupus_verifier_rejects_tampered_derived_manifest_summaries(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch_lupus_2016, "_download_file", _mock_download)
    monkeypatch.setattr(fetch_lupus_2016, "load_lupus_2016", lambda root: _catalog(root))
    destination = tmp_path / "lupus-summary-tampering"
    manifest = fetch_lupus_2016.download_lupus_2016_catalog(destination)
    manifest["detection_counts"]["f13co"] = 999
    (destination / "source_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )

    with pytest.raises(
        fetch_lupus_2016.LupusDatasetIntegrityError,
        match="summary does not match",
    ):
        fetch_lupus_2016.verify_lupus_2016_dataset(destination)


def test_lupus_verifier_rejects_duplicate_source_file_manifest_rows(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch_lupus_2016, "_download_file", _mock_download)
    monkeypatch.setattr(fetch_lupus_2016, "load_lupus_2016", lambda root: _catalog(root))
    destination = tmp_path / "lupus-duplicate-manifest-row"
    manifest = fetch_lupus_2016.download_lupus_2016_catalog(destination)
    manifest["source_files"].append(dict(manifest["source_files"][0]))
    (destination / "source_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )

    with pytest.raises(
        fetch_lupus_2016.LupusDatasetIntegrityError,
        match="exactly one metadata record",
    ):
        fetch_lupus_2016.verify_lupus_2016_dataset(destination)


def test_lupus_verifier_rejects_symlinked_source_files_and_manifest(tmp_path, monkeypatch):
    from pathlib import Path

    monkeypatch.setattr(fetch_lupus_2016, "_download_file", _mock_download)
    monkeypatch.setattr(fetch_lupus_2016, "load_lupus_2016", lambda root: _catalog(root))
    destination = tmp_path / "lupus-symlink-source"
    fetch_lupus_2016.download_lupus_2016_catalog(destination)

    external = tmp_path / "external-table.dat"
    external.write_bytes((destination / "table1.dat").read_bytes())
    (destination / "table1.dat").unlink()
    (destination / "table1.dat").symlink_to(external)
    with pytest.raises(fetch_lupus_2016.LupusDatasetIntegrityError, match="must not be a symlink"):
        fetch_lupus_2016.verify_lupus_2016_dataset(destination)

    (destination / "table1.dat").unlink()
    (destination / "table1.dat").write_bytes(external.read_bytes())
    manifest = destination / "source_manifest.json"
    external_manifest = tmp_path / "external-manifest.json"
    external_manifest.write_bytes(manifest.read_bytes())
    manifest.unlink()
    manifest.symlink_to(external_manifest)
    with pytest.raises(fetch_lupus_2016.LupusDatasetIntegrityError, match="manifest must not be a symlink"):
        fetch_lupus_2016.verify_lupus_2016_dataset(destination)
