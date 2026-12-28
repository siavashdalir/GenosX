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


def test_lupus_downloader_records_raw_source_hashes_and_is_idempotent(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch_lupus_2016, "_download_file", _mock_download)
    monkeypatch.setattr(fetch_lupus_2016, "load_lupus_2016", lambda root: _catalog(root))
    destination = tmp_path / "lupus-2016"

    first = fetch_lupus_2016.download_lupus_2016_catalog(destination)
    second = fetch_lupus_2016.download_lupus_2016_catalog(destination)

    assert first == second
    assert first["catalog_id"] == "J/ApJ/828/46"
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
    (destination / "table2.dat").write_text("changed\\n", encoding="utf-8")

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
