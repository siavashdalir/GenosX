from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import pytest


_REPOSITORY = Path(__file__).resolve().parents[3]
_SCRIPT_PATH = _REPOSITORY / "scripts" / "run_ev04_ev05_live_validation.py"
_SPEC = importlib.util.spec_from_file_location("genosx_ev_live_validation", _SCRIPT_PATH)
assert _SPEC is not None and _SPEC.loader is not None
live = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = live
_SPEC.loader.exec_module(live)


def _manifest(tmp_path: Path, monkeypatch) -> tuple[Path, dict]:
    root = tmp_path / "evidence"
    (root / "ev04").mkdir(parents=True)
    (root / "ev05").mkdir()
    (root / "ev04" / "source.dat").write_bytes(b"immutable source bytes")
    (root / "ev05" / "operator.json").write_text('{"status":"synthetic"}\n')

    monkeypatch.setattr(
        live,
        "_runtime_versions",
        lambda: {
            "python": "3.12.0",
            "numpy": "2.0.0",
            "scipy": "1.14.0",
            "astropy": "7.0.0",
            "h5py": "3.12.0",
        },
    )
    manifest = live.build_bundle_manifest(
        root,
        source_commit_sha="a" * 40,
        working_tree_clean=True,
        completed_at_utc="2027-01-01T12:00:00+00:00",
    )
    (root / "bundle_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return root, manifest


def _rehash(manifest: dict) -> None:
    unsigned = {key: value for key, value in manifest.items() if key != "manifest_sha256"}
    manifest["manifest_sha256"] = hashlib.sha256(
        json.dumps(
            unsigned, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode("utf-8")
    ).hexdigest()


def test_live_validation_bundle_manifest_binds_all_files_and_source_revision(tmp_path, monkeypatch):
    root, manifest = _manifest(tmp_path, monkeypatch)

    assert manifest["source_commit_sha"] == "a" * 40
    assert manifest["working_tree_clean"] is True
    assert manifest["production_generation"] is False
    assert manifest["full_population_generation"] is False
    assert manifest["file_count"] == 2
    assert {row["path"] for row in manifest["files"]} == {
        "ev04/source.dat",
        "ev05/operator.json",
    }

    verified = live.verify_bundle_manifest(root)
    assert verified["status"] == "verified"
    assert verified["source_commit_sha"] == "a" * 40
    assert verified["file_count"] == 2


def test_live_validation_bundle_detects_source_or_result_tampering(tmp_path, monkeypatch):
    root, _ = _manifest(tmp_path, monkeypatch)
    (root / "ev04" / "source.dat").write_bytes(b"Immutable source bytes")

    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        live.verify_bundle_manifest(root)


def test_live_validation_bundle_detects_unmanifested_extra_files(tmp_path, monkeypatch):
    root, _ = _manifest(tmp_path, monkeypatch)
    (root / "unexpected.txt").write_text("not in the manifest")

    with pytest.raises(ValueError, match="file set changed"):
        live.verify_bundle_manifest(root)


def test_live_validation_bundle_detects_missing_files(tmp_path, monkeypatch):
    root, _ = _manifest(tmp_path, monkeypatch)
    (root / "ev04" / "source.dat").unlink()

    with pytest.raises(FileNotFoundError):
        live.verify_bundle_manifest(root)


def test_live_validation_bundle_rejects_path_traversal_even_with_valid_manifest_hash(
    tmp_path, monkeypatch,
):
    root, manifest = _manifest(tmp_path, monkeypatch)
    manifest["files"][0]["path"] = "../outside.dat"
    _rehash(manifest)
    (root / "bundle_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="unsafe EV live-validation bundle path"):
        live.verify_bundle_manifest(root)


def test_live_validation_bundle_rejects_symlinked_evidence(tmp_path, monkeypatch):
    root = tmp_path / "evidence"
    root.mkdir()
    target = tmp_path / "outside.dat"
    target.write_text("external")
    (root / "evidence-link.dat").symlink_to(target)

    monkeypatch.setattr(
        live,
        "_runtime_versions",
        lambda: {
            "python": "3.12.0", "numpy": "2.0.0", "scipy": "1.14.0",
            "astropy": "7.0.0", "h5py": "3.12.0",
        },
    )
    with pytest.raises(ValueError, match="symlinks are not permitted"):
        live.build_bundle_manifest(
            root,
            source_commit_sha="b" * 40,
            working_tree_clean=True,
            completed_at_utc="2027-01-01T12:00:00+00:00",
        )


def test_live_validation_bundle_rejects_non_exact_source_revision(tmp_path, monkeypatch):
    root = tmp_path / "evidence"
    root.mkdir()
    monkeypatch.setattr(
        live,
        "_runtime_versions",
        lambda: {
            "python": "3.12.0", "numpy": "2.0.0", "scipy": "1.14.0",
            "astropy": "7.0.0", "h5py": "3.12.0",
        },
    )
    with pytest.raises(ValueError, match="full lowercase Git SHA"):
        live.build_bundle_manifest(
            root,
            source_commit_sha="not-a-commit",
            working_tree_clean=True,
            completed_at_utc="2027-01-01T12:00:00+00:00",
        )
