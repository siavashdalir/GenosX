import json
import sqlite3

import pytest

from genosx_core.sar import (
    ArtifactIntegrityError,
    ArtifactNotFoundError,
    SQLiteArtifactRegistrar,
)


def test_sar_persists_artifact_and_supports_hash_lookup(tmp_path):
    registrar = SQLiteArtifactRegistrar(tmp_path / "sar.sqlite3")
    record = registrar.register(
        request_id="request-1",
        capability_id="module1.test.calculate",
        capability_version="1.0.0",
        outputs={"result": {"value": 12, "unit": "kg"}},
        provenance={"entity_id": "world-1", "root_seed": 41},
    )["result"]

    reopened = SQLiteArtifactRegistrar(tmp_path / "sar.sqlite3")
    fetched = reopened.get(record["artifact_id"])
    assert fetched["payload"] == {"value": 12, "unit": "kg"}
    assert fetched["persistence"] == "sqlite_persistent_sar"
    assert reopened.verify(record["artifact_id"])
    assert [item["artifact_id"] for item in reopened.get_by_content_hash(record["content_sha256"])] == [
        record["artifact_id"]
    ]


def test_sar_identical_latest_content_is_idempotent(tmp_path):
    registrar = SQLiteArtifactRegistrar(tmp_path / "sar.sqlite3")
    kwargs = {
        "capability_id": "module1.test.calculate",
        "capability_version": "1.0.0",
        "outputs": {"result": {"value": 12}},
        "provenance": {"entity_id": "world-1"},
    }
    first = registrar.register(request_id="request-1", **kwargs)["result"]
    repeated = registrar.register(request_id="request-2", **kwargs)["result"]
    assert repeated["artifact_id"] == first["artifact_id"]
    assert repeated["revision"] == 1


def test_sar_changed_content_appends_revision_without_overwriting(tmp_path):
    registrar = SQLiteArtifactRegistrar(tmp_path / "sar.sqlite3")
    common = {
        "capability_id": "module1.test.calculate",
        "capability_version": "1.0.0",
        "provenance": {"entity_id": "world-1"},
    }
    first = registrar.register(
        request_id="request-1", outputs={"result": {"value": 12}}, **common
    )["result"]
    second = registrar.register(
        request_id="request-2", outputs={"result": {"value": 13}}, **common
    )["result"]

    assert first["artifact_id"] != second["artifact_id"]
    assert second["revision"] == 2
    assert registrar.get(first["artifact_id"])["payload"] == {"value": 12}
    assert registrar.get(second["artifact_id"])["payload"] == {"value": 13}


def test_sar_rejects_unknown_ids_and_non_json_payloads(tmp_path):
    registrar = SQLiteArtifactRegistrar(tmp_path / "sar.sqlite3")
    with pytest.raises(ArtifactNotFoundError):
        registrar.get("missing")
    with pytest.raises(ValueError, match="JSON-compatible"):
        registrar.register(
            request_id="bad",
            capability_id="module1.test.calculate",
            capability_version="1.0.0",
            outputs={"result": {"not_json": object()}},
            provenance={},
        )


def test_sar_detects_payload_tampering(tmp_path):
    path = tmp_path / "sar.sqlite3"
    registrar = SQLiteArtifactRegistrar(path)
    record = registrar.register(
        request_id="request-1",
        capability_id="module1.test.calculate",
        capability_version="1.0.0",
        outputs={"result": {"value": 12}},
        provenance={},
    )["result"]
    with sqlite3.connect(path) as db:
        db.execute(
            "UPDATE artifacts SET payload_json=? WHERE artifact_id=?",
            (json.dumps({"value": 99}), record["artifact_id"]),
        )
    with pytest.raises(ArtifactIntegrityError, match="content hash mismatch"):
        registrar.verify(record["artifact_id"])
