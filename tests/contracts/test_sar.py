import hashlib
import json
import sqlite3

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from genosx_core.sar import (
    ArtifactIntegrityError,
    ArtifactNotFoundError,
    SQLiteArtifactRegistrar,
)


ROOT_SIGNING_KEY = Ed25519PrivateKey.from_private_bytes(bytes(range(32)))


def _signed_registrar(database):
    return SQLiteArtifactRegistrar(
        database,
        signing_private_key=ROOT_SIGNING_KEY,
        require_signatures=True,
    )


def test_sar_persists_artifact_and_supports_hash_lookup(tmp_path):
    registrar = _signed_registrar(tmp_path / "sar.sqlite3")
    record = registrar.register(
        request_id="request-1",
        capability_id="module1.test.calculate",
        capability_version="1.0.0",
        outputs={"result": {"value": 12, "unit": "kg"}},
        provenance={"entity_id": "world-1", "root_seed": 41},
    )["result"]

    reopened = _signed_registrar(tmp_path / "sar.sqlite3")
    fetched = reopened.get(record["artifact_id"])
    assert fetched["payload"] == {"value": 12, "unit": "kg"}
    assert fetched["persistence"] == "sqlite_persistent_sar"
    assert fetched["integrity_status"] == "ed25519_signed"
    assert fetched["integrity_signature"]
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
    registrar = _signed_registrar(path)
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


def test_sar_lineage_outbox_is_durable_and_sddg_projection_is_replay_safe(tmp_path):
    from genosx_core.sddg import SQLiteScientificDependencyGraph

    database = tmp_path / "shared.sqlite3"
    registrar = SQLiteArtifactRegistrar(database)
    provenance = {
        "entity_id": "world-outbox",
        "input_sha256": "a" * 64,
        "source_artifact_ids": [],
        "owner": "module1",
        "capability_id": "module1.test.calculate",
        "capability_version": "1.0.0",
    }
    artifacts = registrar.register(
        request_id="outbox-request",
        capability_id="module1.test.calculate",
        capability_version="1.0.0",
        outputs={"result": {"value": 42, "unit": "kg"}},
        provenance=provenance,
    )
    pending = registrar.list_lineage_outbox()
    assert len(pending) == 1
    assert pending[0]["status"] == "pending"
    assert pending[0]["payload"]["schema_version"] == "1.0"
    assert pending[0]["payload"]["artifacts"]["result"]["artifact_id"] == artifacts["result"]["artifact_id"]

    graph = SQLiteScientificDependencyGraph(database)
    # Simulate a crash after the graph projection committed but before the outbox
    # acknowledgement: replay must be idempotent rather than duplicating lineage.
    first_projection = graph.register_enrichment(
        artifacts=artifacts, provenance=provenance, source_artifacts=[]
    )
    replay = graph.reconcile_lineage_outbox(registrar)
    assert replay["attempted"] == 1
    assert len(replay["applied_event_ids"]) == 1
    assert replay["lineage_by_request_id"]["outbox-request"] == first_projection
    assert registrar.list_lineage_outbox() == []
    assert graph.get_node(first_projection["artifacts"]["result"]["node_id"])["artifact_id"] == (
        artifacts["result"]["artifact_id"]
    )

    second_replay = graph.reconcile_lineage_outbox(registrar)
    assert second_replay["attempted"] == 0



def test_sar_outbox_can_target_a_request_beyond_the_global_batch_limit(tmp_path):
    from genosx_core.sddg import SQLiteScientificDependencyGraph

    database = tmp_path / "targeted-outbox.sqlite3"
    registrar = SQLiteArtifactRegistrar(database)
    graph = SQLiteScientificDependencyGraph(database)

    for index in range(105):
        registrar.register(
            request_id=f"backlog-{index:03d}",
            capability_id="module1.test.calculate",
            capability_version="1.0.0",
            outputs={"result": {"value": index}},
            provenance={
                "entity_id": f"world-{index}",
                "input_sha256": f"{index:064x}",
                "capability_id": "module1.test.calculate",
                "capability_version": "1.0.0",
                "source_artifact_ids": [],
                "owner": "module1",
            },
        )
    target = registrar.register(
        request_id="current-request",
        capability_id="module1.test.calculate",
        capability_version="1.0.0",
        outputs={"result": {"value": 999}},
        provenance={
            "entity_id": "world-current",
            "input_sha256": "f" * 64,
            "capability_id": "module1.test.calculate",
            "capability_version": "1.0.0",
            "source_artifact_ids": [],
            "owner": "module1",
        },
    )

    assert len(registrar.list_lineage_outbox(limit=100)) == 100
    assert len(registrar.list_lineage_outbox(limit=100, request_id="current-request")) == 1
    statuses = registrar.lineage_event_statuses("current-request")
    assert len(statuses) == 1
    assert statuses[0]["status"] == "pending"

    batch = graph.reconcile_lineage_outbox(registrar, limit=100)
    assert batch["attempted"] == 100
    assert registrar.lineage_event_statuses("current-request")[0]["status"] == "pending"

    targeted = graph.reconcile_lineage_outbox(
        registrar, request_id="current-request"
    )
    assert targeted["attempted"] == 1
    assert len(targeted["applied_event_ids"]) == 1
    assert registrar.lineage_event_statuses("current-request")[0]["status"] == "applied"
    assert targeted["lineage_by_request_id"]["current-request"]["artifacts"]["result"]["artifact_id"] == (
        target["result"]["artifact_id"]
    )


def test_sar_terminal_outbox_status_cannot_be_overwritten_by_late_delivery(tmp_path):
    registrar = SQLiteArtifactRegistrar(tmp_path / "terminal-outbox.sqlite3")
    registrar.register(
        request_id="terminal-request",
        capability_id="module1.test.calculate",
        capability_version="1.0.0",
        outputs={"result": {"value": 1}},
        provenance={"input_sha256": "a" * 64},
    )
    event = registrar.list_lineage_outbox()[0]
    registrar.mark_lineage_event_failed(event["event_id"], "permanent issue", retryable=False)
    registrar.mark_lineage_event_applied(event["event_id"])
    status = registrar.lineage_event_statuses("terminal-request")[0]
    assert status["status"] == "permanent_failure"
    assert status["last_error"] == "permanent issue"



def test_sar_permanent_failure_requires_operator_requeue_and_retains_audit(tmp_path):
    from genosx_core.sddg import SQLiteScientificDependencyGraph

    database = tmp_path / "manual-requeue.sqlite3"
    registrar = SQLiteArtifactRegistrar(database)
    graph = SQLiteScientificDependencyGraph(database)
    registrar.register(
        request_id="manual-recovery",
        capability_id="module1.test.calculate",
        capability_version="1.0.0",
        outputs={"result": {"value": 17}},
        provenance={
            "entity_id": "world-recovery",
            "input_sha256": "b" * 64,
            "source_artifact_ids": [],
            "owner": "module1",
            "capability_id": "module1.test.calculate",
            "capability_version": "1.0.0",
        },
    )
    event = registrar.list_lineage_outbox()[0]

    # Pending events are not eligible for operator recovery.
    with pytest.raises(ValueError, match="only permanent_failure"):
        registrar.requeue_lineage_event(event["event_id"], "not yet permanent")

    registrar.mark_lineage_event_failed(
        event["event_id"], "unsupported schema version", retryable=False
    )
    with pytest.raises(ValueError, match="non-empty requeue reason"):
        registrar.requeue_lineage_event(event["event_id"], "   ")

    requeued = registrar.requeue_lineage_event(
        event["event_id"], "Corrected the event schema contract after review."
    )
    assert requeued["status"] == "retryable"
    history = registrar.lineage_event_requeue_history(event["event_id"])
    assert len(history) == 1
    assert history[0]["reason"] == "Corrected the event schema contract after review."
    assert history[0]["previous_error"] == "unsupported schema version"

    report = graph.reconcile_lineage_outbox(registrar, request_id="manual-recovery")
    assert report["attempted"] == 1
    assert report["applied_event_ids"] == [event["event_id"]]
    status = registrar.lineage_event_statuses("manual-recovery")[0]
    assert status["status"] == "applied"

    with pytest.raises(ValueError, match="only permanent_failure"):
        registrar.requeue_lineage_event(event["event_id"], "Do not retry an applied event.")


def test_sar_requeue_audit_survives_registrar_reopen(tmp_path):
    database = tmp_path / "requeue-audit-persistence.sqlite3"
    registrar = SQLiteArtifactRegistrar(database)
    registrar.register(
        request_id="audit-persistence",
        capability_id="module1.test.calculate",
        capability_version="1.0.0",
        outputs={"result": {"value": 4}},
        provenance={"input_sha256": "c" * 64},
    )
    event = registrar.list_lineage_outbox()[0]
    registrar.mark_lineage_event_failed(event["event_id"], "permanent schema issue", retryable=False)
    registrar.requeue_lineage_event(event["event_id"], "Reviewed and corrected the source schema.")

    reopened = SQLiteArtifactRegistrar(database)
    history = reopened.lineage_event_requeue_history(event["event_id"])
    assert history[0]["reason"] == "Reviewed and corrected the source schema."
    assert history[0]["previous_error"] == "permanent schema issue"

    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        with sqlite3.connect(database) as db:
            db.execute(
                "UPDATE sar_lineage_outbox_requeue_audit SET reason=? WHERE event_id=?",
                ("tampered reason", event["event_id"]),
            )
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        with sqlite3.connect(database) as db:
            db.execute(
                "DELETE FROM sar_lineage_outbox_requeue_audit WHERE event_id=?",
                (event["event_id"],),
            )



def test_sar_lineage_audit_detects_fingerprinted_artifacts_without_outbox_events(tmp_path):
    database = tmp_path / "legacy-lineage-audit.sqlite3"
    registrar = SQLiteArtifactRegistrar(database)
    missing = registrar.register(
        request_id="legacy-request",
        capability_id="module1.test.calculate",
        capability_version="1.0.0",
        outputs={"result": {"value": 1}},
        provenance={"entity_id": "world-legacy", "input_sha256": "d" * 64},
    )["result"]
    registrar.register(
        request_id="untracked-request",
        capability_id="module1.test.calculate",
        capability_version="1.0.0",
        outputs={"result": {"value": 2}},
        provenance={"entity_id": "world-untracked"},
    )
    event = registrar.list_lineage_outbox(request_id="legacy-request")[0]
    with sqlite3.connect(database) as db:
        db.execute(
            "DELETE FROM sar_lineage_outbox WHERE event_id=?",
            (event["event_id"],),
        )

    report = registrar.audit_lineage_outbox()
    assert report["artifact_revision_count"] == 2
    assert report["candidate_artifact_revision_count"] == 1
    assert report["excluded_without_input_fingerprint_count"] == 1
    assert report["candidate_request_count"] == 1
    assert report["missing_request_ids"] == ["legacy-request"]
    assert report["missing_artifact_ids"] == [missing["artifact_id"]]
    assert report["complete_within_scope"] is False


def test_sar_lineage_audit_counts_outbox_statuses_and_is_read_only(tmp_path):
    database = tmp_path / "complete-lineage-audit.sqlite3"
    registrar = SQLiteArtifactRegistrar(database)
    registrar.register(
        request_id="pending-audit",
        capability_id="module1.test.calculate",
        capability_version="1.0.0",
        outputs={"result": {"value": 3}},
        provenance={"input_sha256": "e" * 64},
    )
    registrar.register(
        request_id="applied-audit",
        capability_id="module1.test.calculate",
        capability_version="1.0.0",
        outputs={"result": {"value": 4}},
        provenance={"input_sha256": "f" * 64},
    )
    event = registrar.list_lineage_outbox(request_id="applied-audit")[0]
    registrar.mark_lineage_event_applied(event["event_id"])

    before = registrar.list_lineage_outbox(limit=100)
    report = registrar.audit_lineage_outbox()
    after = registrar.list_lineage_outbox(limit=100)

    assert report["complete_within_scope"] is True
    assert report["candidate_artifact_revision_count"] == 2
    assert report["outbox_event_count"] == 2
    assert report["outbox_event_status_counts"]["pending"] == 1
    assert report["outbox_event_status_counts"]["applied"] == 1
    assert before == after


def test_sar_signature_detects_coordinated_payload_and_hash_tampering(tmp_path):
    database = tmp_path / "coordinated-tamper.sqlite3"
    registrar = _signed_registrar(database)
    record = registrar.register(
        request_id="signed-tamper",
        capability_id="module1.test.calculate",
        capability_version="1.0.0",
        outputs={"result": {"value": 12}},
        provenance={"entity_id": "world-signed"},
    )["result"]
    forged_payload = json.dumps(
        {"value": 99}, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    forged_hash = hashlib.sha256(forged_payload.encode("utf-8")).hexdigest()
    with sqlite3.connect(database) as db:
        db.execute(
            "UPDATE artifacts SET payload_json=?, content_sha256=? WHERE artifact_id=?",
            (forged_payload, forged_hash, record["artifact_id"]),
        )
    # The old scheme compared only two co-editable columns. The signed row binds
    # payload, digest, artifact identity, capability/version, provenance and time.
    with pytest.raises(ArtifactIntegrityError, match="Ed25519 signature verification failed"):
        registrar.verify(record["artifact_id"])
    with pytest.raises(ArtifactIntegrityError, match="Ed25519 signature verification failed"):
        registrar.get(record["artifact_id"])


def test_sar_rejects_hash_only_records_as_unanchored(tmp_path):
    database = tmp_path / "unsigned-legacy.sqlite3"
    registrar = SQLiteArtifactRegistrar(database)
    record = registrar.register(
        request_id="unsigned-legacy",
        capability_id="module1.test.calculate",
        capability_version="1.0.0",
        outputs={"result": {"value": 7}},
        provenance={},
    )["result"]
    assert record["integrity_status"] == "content_hash_only_unanchored"
    with pytest.raises(ArtifactIntegrityError, match="no external Ed25519 signature anchor"):
        registrar.verify(record["artifact_id"])


def test_sar_signed_revision_is_appended_when_latest_legacy_revision_is_unsigned(tmp_path):
    database = tmp_path / "legacy-upgrade.sqlite3"
    unsigned = SQLiteArtifactRegistrar(database)
    first = unsigned.register(
        request_id="legacy-first",
        capability_id="module1.test.calculate",
        capability_version="1.0.0",
        outputs={"result": {"value": 21}},
        provenance={"entity_id": "legacy-entity"},
    )["result"]
    signed = _signed_registrar(database)
    second = signed.register(
        request_id="signed-upgrade",
        capability_id="module1.test.calculate",
        capability_version="1.0.0",
        outputs={"result": {"value": 21}},
        provenance={"entity_id": "legacy-entity"},
    )["result"]
    assert second["revision"] == first["revision"] + 1
    assert second["artifact_id"] != first["artifact_id"]
    assert signed.verify(second["artifact_id"])
    with pytest.raises(ArtifactIntegrityError, match="no external Ed25519 signature anchor"):
        unsigned.verify(first["artifact_id"])
