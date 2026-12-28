"""Persistent Scientific Artifact Registry (SAR).

The first runtime adapter stores JSON-compatible artifact payloads in SQLite.
Artifacts are append-only revisions; published payloads are never overwritten.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class ArtifactNotFoundError(KeyError):
    """A requested artifact identity does not exist."""


class ArtifactIntegrityError(RuntimeError):
    """Stored artifact bytes do not match their registered content hash."""


def _canonical_json(value: Any) -> str:
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"SAR currently accepts JSON-compatible values only: {exc}") from exc


class SQLiteArtifactRegistrar:
    """SQLite-backed, immutable artifact revision store implementing ArtifactRegistrar."""

    registry_name = "sqlite_persistent_sar"

    def __init__(self, database_path: str | Path):
        raw_path = str(database_path)
        if raw_path == ":memory:":
            raise ValueError("SQLiteArtifactRegistrar requires a persistent filesystem path")
        self.database_path = str(Path(raw_path).expanduser())
        Path(self.database_path).resolve().parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self):
        connection = sqlite3.connect(self.database_path, timeout=30.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 30000")
        return connection

    def _initialize(self):
        with closing(self._connect()) as db, db:
            db.execute("PRAGMA journal_mode = WAL")
            db.execute("""
                CREATE TABLE IF NOT EXISTS sar_metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
            """)
            db.execute(
                "INSERT OR IGNORE INTO sar_metadata(key, value) VALUES (?, ?)",
                ("schema_version", "1"),
            )
            schema_version = db.execute(
                "SELECT value FROM sar_metadata WHERE key=?", ("schema_version",)
            ).fetchone()["value"]
            if schema_version != "1":
                raise RuntimeError(f"Unsupported SAR database schema version: {schema_version}")
            db.execute("""
                CREATE TABLE IF NOT EXISTS artifacts (
                    artifact_id TEXT PRIMARY KEY,
                    logical_key TEXT NOT NULL,
                    revision INTEGER NOT NULL CHECK (revision > 0),
                    port TEXT NOT NULL,
                    capability_id TEXT NOT NULL,
                    capability_version TEXT NOT NULL,
                    content_sha256 TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    provenance_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE(logical_key, revision)
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_artifacts_content_hash ON artifacts(content_sha256)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_artifacts_logical_key ON artifacts(logical_key, revision)")
            db.execute("""
                CREATE TABLE IF NOT EXISTS sar_lineage_outbox (
                    event_id TEXT PRIMARY KEY,
                    request_id TEXT NOT NULL,
                    event_json TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('pending','retryable','applied','permanent_failure')),
                    attempts INTEGER NOT NULL DEFAULT 0,
                    last_error TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_sar_outbox_status ON sar_lineage_outbox(status, created_at)")
            db.execute("""
                CREATE TABLE IF NOT EXISTS sar_lineage_outbox_requeue_audit (
                    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL REFERENCES sar_lineage_outbox(event_id),
                    reason TEXT NOT NULL,
                    previous_error TEXT,
                    requeued_at TEXT NOT NULL
                )
            """)
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_sar_outbox_requeue_event "
                "ON sar_lineage_outbox_requeue_audit(event_id, audit_id)"
            )
            db.execute("""
                CREATE TRIGGER IF NOT EXISTS trg_sar_requeue_audit_no_update
                BEFORE UPDATE ON sar_lineage_outbox_requeue_audit
                BEGIN
                    SELECT RAISE(ABORT, 'SAR lineage requeue audit is append-only');
                END
            """)
            db.execute("""
                CREATE TRIGGER IF NOT EXISTS trg_sar_requeue_audit_no_delete
                BEFORE DELETE ON sar_lineage_outbox_requeue_audit
                BEGIN
                    SELECT RAISE(ABORT, 'SAR lineage requeue audit is append-only');
                END
            """)

    @staticmethod
    def _row_to_record(row: sqlite3.Row, *, include_payload: bool = False) -> dict[str, Any]:
        record = {
            "artifact_id": row["artifact_id"],
            "logical_key": row["logical_key"],
            "revision": row["revision"],
            "port": row["port"],
            "capability_id": row["capability_id"],
            "capability_version": row["capability_version"],
            "content_sha256": row["content_sha256"],
            "provenance": json.loads(row["provenance_json"]),
            "created_at": row["created_at"],
            "persistence": "sqlite_persistent_sar",
        }
        if include_payload:
            record["payload"] = json.loads(row["payload_json"])
        return record

    def register(self, *, request_id: str, capability_id: str, capability_version: str,
                 outputs: dict[str, Any], provenance: dict[str, Any]) -> dict[str, dict[str, Any]]:
        """Register every output atomically, creating a revision only when content changes."""
        registered: dict[str, dict[str, Any]] = {}
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            for port_name, payload in sorted(outputs.items()):
                payload_json = _canonical_json(payload)
                content_hash = hashlib.sha256(payload_json.encode("utf-8")).hexdigest()
                identity = {
                    "entity_id": provenance.get("entity_id") or provenance.get("world_id") or "global",
                    "capability_id": capability_id,
                    "capability_version": capability_version,
                    "port": port_name,
                }
                logical_key = hashlib.sha256(_canonical_json(identity).encode("utf-8")).hexdigest()
                latest = db.execute(
                    "SELECT * FROM artifacts WHERE logical_key=? ORDER BY revision DESC LIMIT 1",
                    (logical_key,),
                ).fetchone()
                if latest is not None and latest["content_sha256"] == content_hash:
                    registered[port_name] = self._row_to_record(latest)
                    continue
                revision = 1 if latest is None else latest["revision"] + 1
                artifact_id = hashlib.sha256(
                    f"{logical_key}:{revision}:{content_hash}".encode("utf-8")
                ).hexdigest()
                record_provenance = dict(provenance)
                record_provenance["request_id"] = request_id
                created_at = datetime.now(timezone.utc).isoformat()
                db.execute(
                    """INSERT INTO artifacts
                    (artifact_id, logical_key, revision, port, capability_id,
                     capability_version, content_sha256, payload_json, provenance_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (artifact_id, logical_key, revision, port_name, capability_id,
                     capability_version, content_hash, payload_json,
                     _canonical_json(record_provenance), created_at),
                )
                row = db.execute("SELECT * FROM artifacts WHERE artifact_id=?", (artifact_id,)).fetchone()
                registered[port_name] = self._row_to_record(row)
            if provenance.get("input_sha256"):
                event_payload = {
                    "schema_version": "1.0",
                    "request_id": request_id,
                    "capability_id": capability_id,
                    "capability_version": capability_version,
                    "provenance": dict(provenance),
                    "artifacts": registered,
                }
                event_json = _canonical_json(event_payload)
                event_id = hashlib.sha256(event_json.encode("utf-8")).hexdigest()
                now = datetime.now(timezone.utc).isoformat()
                db.execute(
                    """INSERT OR IGNORE INTO sar_lineage_outbox
                    (event_id, request_id, event_json, status, attempts, created_at, updated_at)
                    VALUES (?, ?, ?, 'pending', 0, ?, ?)""",
                    (event_id, request_id, event_json, now, now),
                )
        return registered

    def list_lineage_outbox(
        self, *, limit: int = 100, request_id: str | None = None
    ) -> list[dict[str, Any]]:
        """Return pending/retryable events, optionally prioritizing one exact request."""
        if limit < 1:
            raise ValueError("outbox limit must be positive")
        with closing(self._connect()) as db, db:
            if request_id is None:
                rows = db.execute(
                    """SELECT event_id, request_id, event_json, status, attempts, last_error,
                              created_at, updated_at
                       FROM sar_lineage_outbox
                       WHERE status IN ('pending', 'retryable')
                       ORDER BY created_at, event_id LIMIT ?""",
                    (limit,),
                ).fetchall()
            else:
                rows = db.execute(
                    """SELECT event_id, request_id, event_json, status, attempts, last_error,
                              created_at, updated_at
                       FROM sar_lineage_outbox
                       WHERE request_id=? AND status IN ('pending', 'retryable')
                       ORDER BY created_at, event_id LIMIT ?""",
                    (request_id, limit),
                ).fetchall()
        return [{
            "event_id": row["event_id"],
            "request_id": row["request_id"],
            "payload": json.loads(row["event_json"]),
            "status": row["status"],
            "attempts": row["attempts"],
            "last_error": row["last_error"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        } for row in rows]

    def lineage_event_statuses(self, request_id: str) -> list[dict[str, Any]]:
        """Return every durable outbox event state for one PEE request."""
        with closing(self._connect()) as db, db:
            rows = db.execute(
                """SELECT event_id, status, attempts, last_error
                   FROM sar_lineage_outbox WHERE request_id=?
                   ORDER BY created_at, event_id""",
                (request_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def audit_lineage_outbox(self) -> dict[str, Any]:
        """Read-only audit of artifact revisions that carry an input fingerprint.

        The audit scope is intentionally limited to artifacts with a persisted
        provenance.input_sha256. Artifacts outside that scope are counted but are
        not assumed to require PEE/SDDG outbox lineage.
        """
        with closing(self._connect()) as db, db:
            artifact_rows = db.execute(
                """SELECT artifact_id, provenance_json
                   FROM artifacts ORDER BY artifact_id"""
            ).fetchall()
            event_rows = db.execute(
                """SELECT event_id, request_id, status
                   FROM sar_lineage_outbox ORDER BY event_id"""
            ).fetchall()

        candidate_artifact_ids: list[str] = []
        missing_request_id_artifact_ids: list[str] = []
        request_to_artifacts: dict[str, list[str]] = {}
        for row in artifact_rows:
            provenance = json.loads(row["provenance_json"])
            if not provenance.get("input_sha256"):
                continue
            artifact_id = row["artifact_id"]
            candidate_artifact_ids.append(artifact_id)
            request_id = provenance.get("request_id")
            if not isinstance(request_id, str) or not request_id.strip():
                missing_request_id_artifact_ids.append(artifact_id)
                continue
            request_to_artifacts.setdefault(request_id, []).append(artifact_id)

        events_by_request: dict[str, list[dict[str, str]]] = {}
        status_counts = {
            "pending": 0,
            "retryable": 0,
            "applied": 0,
            "permanent_failure": 0,
        }
        for row in event_rows:
            status = row["status"]
            status_counts[status] = status_counts.get(status, 0) + 1
            events_by_request.setdefault(row["request_id"], []).append({
                "event_id": row["event_id"],
                "status": status,
            })

        missing_request_ids = sorted(
            request_id for request_id in request_to_artifacts
            if request_id not in events_by_request
        )
        missing_artifact_ids = sorted(
            missing_request_id_artifact_ids
            + [
                artifact_id
                for request_id in missing_request_ids
                for artifact_id in request_to_artifacts[request_id]
            ]
        )
        return {
            "audit_scope": "artifact revisions whose persisted provenance has input_sha256",
            "artifact_revision_count": len(artifact_rows),
            "candidate_artifact_revision_count": len(candidate_artifact_ids),
            "excluded_without_input_fingerprint_count": (
                len(artifact_rows) - len(candidate_artifact_ids)
            ),
            "candidate_request_count": len(request_to_artifacts),
            "outbox_event_count": len(event_rows),
            "outbox_event_status_counts": status_counts,
            "missing_request_ids": missing_request_ids,
            "missing_request_id_artifact_ids": sorted(missing_request_id_artifact_ids),
            "missing_artifact_ids": missing_artifact_ids,
            "complete_within_scope": not missing_artifact_ids,
        }

    def requeue_lineage_event(self, event_id: str, reason: str) -> dict[str, Any]:
        """Manually requeue a permanent failure, recording operator intent atomically.

        The caller must first correct the underlying failure. Only events currently
        in permanent_failure may be requeued; there is no automatic retry path.
        """
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("a non-empty requeue reason is required")
        cleaned_reason = reason.strip()
        if len(cleaned_reason) > 2000:
            raise ValueError("requeue reason must not exceed 2000 characters")

        now = datetime.now(timezone.utc).isoformat()
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT status, last_error FROM sar_lineage_outbox WHERE event_id=?",
                (event_id,),
            ).fetchone()
            if row is None:
                raise ArtifactNotFoundError(event_id)
            if row["status"] != "permanent_failure":
                raise ValueError(
                    "only permanent_failure lineage events can be manually re-queued; "
                    f"current status is {row['status']!r}"
                )
            db.execute(
                """INSERT INTO sar_lineage_outbox_requeue_audit
                   (event_id, reason, previous_error, requeued_at)
                   VALUES (?, ?, ?, ?)""",
                (event_id, cleaned_reason, row["last_error"], now),
            )
            db.execute(
                """UPDATE sar_lineage_outbox
                   SET status='retryable', updated_at=?
                   WHERE event_id=? AND status='permanent_failure'""",
                (now, event_id),
            )
            updated = db.execute(
                """SELECT event_id, request_id, status, attempts, last_error, updated_at
                   FROM sar_lineage_outbox WHERE event_id=?""",
                (event_id,),
            ).fetchone()
        return dict(updated)

    def lineage_event_requeue_history(self, event_id: str) -> list[dict[str, Any]]:
        """Return operator requeue reasons and previous errors for one event."""
        with closing(self._connect()) as db, db:
            exists = db.execute(
                "SELECT 1 FROM sar_lineage_outbox WHERE event_id=?", (event_id,)
            ).fetchone()
            if exists is None:
                raise ArtifactNotFoundError(event_id)
            rows = db.execute(
                """SELECT reason, previous_error, requeued_at
                   FROM sar_lineage_outbox_requeue_audit
                   WHERE event_id=? ORDER BY audit_id""",
                (event_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def mark_lineage_event_applied(self, event_id: str) -> None:
        with closing(self._connect()) as db, db:
            db.execute(
                """UPDATE sar_lineage_outbox
                   SET status='applied', attempts=attempts+1, last_error=NULL, updated_at=?
                   WHERE event_id=? AND status IN ('pending', 'retryable')""",
                (datetime.now(timezone.utc).isoformat(), event_id),
            )

    def mark_lineage_event_failed(self, event_id: str, error: str, *, retryable: bool = True) -> None:
        status = "retryable" if retryable else "permanent_failure"
        with closing(self._connect()) as db, db:
            db.execute(
                """UPDATE sar_lineage_outbox
                   SET status=?, attempts=attempts+1, last_error=?, updated_at=?
                   WHERE event_id=? AND status IN ('pending', 'retryable')""",
                (status, str(error)[:2000], datetime.now(timezone.utc).isoformat(), event_id),
            )

    def get(self, artifact_id: str) -> dict[str, Any]:
        with closing(self._connect()) as db, db:
            row = db.execute("SELECT * FROM artifacts WHERE artifact_id=?", (artifact_id,)).fetchone()
        if row is None:
            raise ArtifactNotFoundError(artifact_id)
        return self._row_to_record(row, include_payload=True)

    def get_by_content_hash(self, content_sha256: str) -> list[dict[str, Any]]:
        with closing(self._connect()) as db, db:
            rows = db.execute(
                "SELECT * FROM artifacts WHERE content_sha256=? ORDER BY logical_key, revision",
                (content_sha256,),
            ).fetchall()
        return [self._row_to_record(row) for row in rows]

    def list_revisions(self, logical_key: str) -> list[dict[str, Any]]:
        with closing(self._connect()) as db, db:
            rows = db.execute(
                "SELECT * FROM artifacts WHERE logical_key=? ORDER BY revision",
                (logical_key,),
            ).fetchall()
        return [self._row_to_record(row) for row in rows]

    def verify(self, artifact_id: str) -> bool:
        record = self.get(artifact_id)
        actual = hashlib.sha256(_canonical_json(record["payload"]).encode("utf-8")).hexdigest()
        if actual != record["content_sha256"]:
            raise ArtifactIntegrityError(
                f"Artifact {artifact_id} content hash mismatch: expected "
                f"{record['content_sha256']}, got {actual}"
            )
        return True
