"""Runtime Scientific Data Dependency Graph (SDDG)."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


NODE_TYPES = {
    "source_observation", "generated_primary_input", "assumption", "formula_model",
    "derived_datum", "spatial_field", "time_series", "event_history",
    "constraint", "validation_result", "artifact_revision", "consumer_requirement",
}
EDGE_TYPES = {
    "computational_input", "mathematical_dependency", "physical_chemical_influence",
    "constraint", "conditional_influence", "temporal_state_transition",
    "validation_dependency", "provenance_reference",
}


class GraphError(RuntimeError):
    """Base error for invalid graph operations."""


class MissingGraphNodeError(GraphError):
    """An edge or query references a node that is not registered."""


class GraphConflictError(GraphError):
    """An immutable node or edge identity was reused with different content."""


def _canonical(value: Any) -> str:
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"SDDG metadata must be JSON-compatible: {exc}") from exc


class SQLiteScientificDependencyGraph:
    """Persistent typed directed graph stored alongside SAR in the same SQLite database."""

    registry_name = "sqlite_sddg"

    def __init__(self, database_path: str | Path):
        self.database_path = str(Path(database_path).expanduser())
        Path(self.database_path).resolve().parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self):
        db = sqlite3.connect(self.database_path, timeout=30.0)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA busy_timeout=30000")
        return db

    def _initialize(self):
        with closing(self._connect()) as db, db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS sddg_metadata (
                key TEXT PRIMARY KEY, value TEXT NOT NULL
            )""")
            db.execute(
                "INSERT OR IGNORE INTO sddg_metadata(key,value) VALUES('schema_version','1')"
            )
            version = db.execute(
                "SELECT value FROM sddg_metadata WHERE key='schema_version'"
            ).fetchone()["value"]
            if version != "1":
                raise RuntimeError(f"Unsupported SDDG schema version: {version}")
            db.execute("""CREATE TABLE IF NOT EXISTS sddg_nodes (
                node_id TEXT PRIMARY KEY,
                node_type TEXT NOT NULL,
                owner_module TEXT,
                artifact_id TEXT,
                entity_id TEXT,
                schema_version TEXT,
                metadata_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS sddg_edges (
                edge_id TEXT PRIMARY KEY,
                source_node_id TEXT NOT NULL REFERENCES sddg_nodes(node_id),
                target_node_id TEXT NOT NULL REFERENCES sddg_nodes(node_id),
                relationship_type TEXT NOT NULL,
                relationship_id TEXT,
                relationship_version TEXT,
                conditions_json TEXT NOT NULL,
                spatial_scope_json TEXT NOT NULL,
                temporal_scope_json TEXT NOT NULL,
                metadata_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_sddg_edges_source ON sddg_edges(source_node_id)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_sddg_edges_target ON sddg_edges(target_node_id)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_sddg_nodes_artifact ON sddg_nodes(artifact_id)")

    @staticmethod
    def _node_record(row):
        return {
            "node_id": row["node_id"], "node_type": row["node_type"],
            "owner_module": row["owner_module"], "artifact_id": row["artifact_id"],
            "entity_id": row["entity_id"], "schema_version": row["schema_version"],
            "metadata": json.loads(row["metadata_json"]), "created_at": row["created_at"],
        }

    @staticmethod
    def _edge_record(row):
        return {
            "edge_id": row["edge_id"], "source_node_id": row["source_node_id"],
            "target_node_id": row["target_node_id"],
            "relationship_type": row["relationship_type"],
            "relationship_id": row["relationship_id"],
            "relationship_version": row["relationship_version"],
            "conditions": json.loads(row["conditions_json"]),
            "spatial_scope": json.loads(row["spatial_scope_json"]),
            "temporal_scope": json.loads(row["temporal_scope_json"]),
            "metadata": json.loads(row["metadata_json"]), "created_at": row["created_at"],
        }

    def add_node(self, *, node_id: str, node_type: str, owner_module: str | None = None,
                 artifact_id: str | None = None, entity_id: str | None = None,
                 schema_version: str | None = None, metadata: dict[str, Any] | None = None):
        if not node_id or node_type not in NODE_TYPES:
            raise GraphError(f"Invalid node identity or type: {node_id!r}, {node_type!r}")
        metadata_json = _canonical(metadata or {})
        created_at = datetime.now(timezone.utc).isoformat()
        with closing(self._connect()) as db, db:
            row = db.execute("SELECT * FROM sddg_nodes WHERE node_id=?", (node_id,)).fetchone()
            if row is not None:
                current = self._node_record(row)
                expected = {
                    "node_id": node_id, "node_type": node_type, "owner_module": owner_module,
                    "artifact_id": artifact_id, "entity_id": entity_id,
                    "schema_version": schema_version, "metadata": json.loads(metadata_json),
                }
                if any(current[key] != value for key, value in expected.items()):
                    raise GraphConflictError(f"Node {node_id} already exists with different immutable content")
                return current
            db.execute(
                """INSERT INTO sddg_nodes
                (node_id,node_type,owner_module,artifact_id,entity_id,schema_version,metadata_json,created_at)
                VALUES(?,?,?,?,?,?,?,?)""",
                (node_id,node_type,owner_module,artifact_id,entity_id,schema_version,metadata_json,created_at),
            )
            return self._node_record(db.execute(
                "SELECT * FROM sddg_nodes WHERE node_id=?", (node_id,)
            ).fetchone())

    def add_edge(self, *, source_node_id: str, target_node_id: str,
                 relationship_type: str, relationship_id: str | None = None,
                 relationship_version: str | None = None,
                 conditions: dict[str, Any] | None = None,
                 spatial_scope: dict[str, Any] | None = None,
                 temporal_scope: dict[str, Any] | None = None,
                 metadata: dict[str, Any] | None = None):
        if relationship_type not in EDGE_TYPES:
            raise GraphError(f"Unsupported SDDG relationship type: {relationship_type}")
        conditions_json = _canonical(conditions or {})
        spatial_json = _canonical(spatial_scope or {})
        temporal_json = _canonical(temporal_scope or {})
        metadata_json = _canonical(metadata or {})
        identity = {
            "source": source_node_id, "target": target_node_id,
            "type": relationship_type, "relationship_id": relationship_id,
            "relationship_version": relationship_version, "conditions": json.loads(conditions_json),
            "spatial_scope": json.loads(spatial_json), "temporal_scope": json.loads(temporal_json),
            "metadata": json.loads(metadata_json),
        }
        edge_id = hashlib.sha256(_canonical(identity).encode()).hexdigest()
        created_at = datetime.now(timezone.utc).isoformat()
        with closing(self._connect()) as db, db:
            for node_id in (source_node_id, target_node_id):
                if db.execute("SELECT 1 FROM sddg_nodes WHERE node_id=?", (node_id,)).fetchone() is None:
                    raise MissingGraphNodeError(f"Cannot create edge; node is missing: {node_id}")
            db.execute(
                """INSERT OR IGNORE INTO sddg_edges
                (edge_id,source_node_id,target_node_id,relationship_type,relationship_id,
                 relationship_version,conditions_json,spatial_scope_json,temporal_scope_json,
                 metadata_json,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (edge_id,source_node_id,target_node_id,relationship_type,relationship_id,
                 relationship_version,conditions_json,spatial_json,temporal_json,metadata_json,created_at),
            )
            row = db.execute("SELECT * FROM sddg_edges WHERE edge_id=?", (edge_id,)).fetchone()
            return self._edge_record(row)

    def get_node(self, node_id: str):
        with closing(self._connect()) as db, db:
            row = db.execute("SELECT * FROM sddg_nodes WHERE node_id=?", (node_id,)).fetchone()
        if row is None:
            raise MissingGraphNodeError(node_id)
        return self._node_record(row)

    def edges_for(self, node_id: str, direction: str = "both"):
        if direction not in {"upstream", "downstream", "both"}:
            raise ValueError("direction must be upstream, downstream or both")
        self.get_node(node_id)
        clause = (
            "source_node_id=?" if direction == "downstream" else
            "target_node_id=?" if direction == "upstream" else
            "(source_node_id=? OR target_node_id=?)"
        )
        args = (node_id,) if direction != "both" else (node_id, node_id)
        with closing(self._connect()) as db, db:
            rows = db.execute(
                f"SELECT * FROM sddg_edges WHERE {clause} ORDER BY edge_id", args
            ).fetchall()
        return [self._edge_record(row) for row in rows]

    def _traverse(self, node_id: str, direction: str):
        self.get_node(node_id)
        visited, frontier = set(), [node_id]
        while frontier:
            current = frontier.pop(0)
            for edge in self.edges_for(current, direction):
                adjacent = edge["target_node_id"] if direction == "downstream" else edge["source_node_id"]
                if adjacent != node_id and adjacent not in visited:
                    visited.add(adjacent)
                    frontier.append(adjacent)
        return [self.get_node(item) for item in sorted(visited)]

    def direct_dependencies(self, node_id: str):
        """Return immediate upstream nodes consumed by this node."""
        edges = self.edges_for(node_id, "upstream")
        return [self.get_node(edge["source_node_id"]) for edge in edges]

    def direct_dependents(self, node_id: str):
        """Return immediate downstream nodes produced from this node."""
        edges = self.edges_for(node_id, "downstream")
        return [self.get_node(edge["target_node_id"]) for edge in edges]

    def upstream(self, node_id: str):
        return self._traverse(node_id, "upstream")

    def downstream(self, node_id: str):
        return self._traverse(node_id, "downstream")

    def impact_query(self, changed_node_id: str):
        """Return all transitively affected downstream nodes without mutating artifacts."""
        return self.downstream(changed_node_id)

    def list_nodes(self, *, node_type: str | None = None, entity_id: str | None = None):
        """List registered nodes, optionally filtered by type and entity."""
        clauses, args = [], []
        if node_type is not None:
            if node_type not in NODE_TYPES:
                raise GraphError(f"Unsupported SDDG node type: {node_type}")
            clauses.append("node_type=?")
            args.append(node_type)
        if entity_id is not None:
            clauses.append("entity_id=?")
            args.append(entity_id)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with closing(self._connect()) as db, db:
            rows = db.execute(
                "SELECT * FROM sddg_nodes" + where + " ORDER BY node_id", args
            ).fetchall()
        return [self._node_record(row) for row in rows]

    def strongly_connected_components(self):
        """Return multi-node cycles and self-loops; feedback groups remain explicit."""
        with closing(self._connect()) as db, db:
            nodes = [row["node_id"] for row in db.execute("SELECT node_id FROM sddg_nodes")]
            edges = db.execute("SELECT source_node_id,target_node_id FROM sddg_edges").fetchall()
        adjacency = {node: [] for node in nodes}
        for edge in edges:
            adjacency[edge["source_node_id"]].append(edge["target_node_id"])
        index, stack, on_stack, indices, lowlinks, components = 0, [], set(), {}, {}, []

        def visit(node):
            nonlocal index
            indices[node] = lowlinks[node] = index
            index += 1
            stack.append(node)
            on_stack.add(node)
            for neighbor in adjacency[node]:
                if neighbor not in indices:
                    visit(neighbor)
                    lowlinks[node] = min(lowlinks[node], lowlinks[neighbor])
                elif neighbor in on_stack:
                    lowlinks[node] = min(lowlinks[node], indices[neighbor])
            if lowlinks[node] == indices[node]:
                component = []
                while True:
                    member = stack.pop()
                    on_stack.remove(member)
                    component.append(member)
                    if member == node:
                        break
                if len(component) > 1 or node in adjacency[node]:
                    components.append(sorted(component))

        for node in sorted(nodes):
            if node not in indices:
                visit(node)
        return components

    def register_enrichment(self, *, artifacts: dict[str, dict[str, Any]],
                            provenance: dict[str, Any],
                            source_artifacts: list[dict[str, Any]] | None = None):
        """Record the concrete input-fingerprint and artifact lineage for one PEE result."""
        capability_id = provenance["capability_id"]
        capability_version = provenance["capability_version"]
        input_hash = provenance["input_sha256"]
        input_identity = {
            "input_sha256": input_hash, "capability_id": capability_id,
            "capability_version": capability_version,
            "configuration_sha256": provenance.get("configuration_sha256"),
            "root_seed": provenance.get("root_seed"),
        }
        input_node_id = "input:" + hashlib.sha256(_canonical(input_identity).encode()).hexdigest()
        self.add_node(
            node_id=input_node_id, node_type="generated_primary_input",
            entity_id=provenance.get("entity_id") or provenance.get("world_id"),
            metadata=input_identity,
        )
        source_nodes = []
        for source in source_artifacts or []:
            artifact_id = source["artifact_id"]
            node_id = f"artifact:{artifact_id}"
            self.add_node(
                node_id=node_id, node_type="artifact_revision", artifact_id=artifact_id,
                owner_module=source.get("provenance", {}).get("owner"),
                entity_id=source.get("provenance", {}).get("entity_id") or source.get("provenance", {}).get("world_id"),
                metadata={
                    **{key: source.get(key) for key in (
                        "logical_key", "revision", "content_sha256", "capability_id",
                        "capability_version", "port",
                    )},
                    "schema_ref": source.get("provenance", {}).get("output_contracts", {}).get(source.get("port"), {}).get("ref"),
                },
            )
            source_nodes.append(node_id)
        receipts = {}
        for port, receipt in sorted(artifacts.items()):
            artifact_id = receipt["artifact_id"]
            output_node_id = f"artifact:{artifact_id}"
            self.add_node(
                node_id=output_node_id, node_type="artifact_revision",
                owner_module=provenance.get("owner"), artifact_id=artifact_id,
                entity_id=provenance.get("entity_id") or provenance.get("world_id"),
                metadata={
                    **{key: receipt.get(key) for key in (
                        "logical_key", "revision", "content_sha256", "capability_id",
                        "capability_version", "port",
                    )},
                    "schema_ref": provenance.get("output_contracts", {}).get(port, {}).get("ref"),
                },
            )
            self.add_edge(
                source_node_id=input_node_id, target_node_id=output_node_id,
                relationship_type="computational_input",
                relationship_id=capability_id, relationship_version=capability_version,
                metadata={
                    "input_sha256": input_hash,
                    "dependency_capabilities": provenance.get("dependency_results", []),
                    "deterministic": provenance.get("deterministic", True),
                },
            )
            for source_node in source_nodes:
                self.add_edge(
                    source_node_id=source_node, target_node_id=output_node_id,
                    relationship_type="computational_input",
                    relationship_id=capability_id, relationship_version=capability_version,
                )
            receipts[port] = {"node_id": output_node_id, "artifact_id": artifact_id}
        return {"input_node_id": input_node_id, "artifacts": receipts}

    def reconcile_lineage_outbox(
        self, artifact_registrar, *, limit: int = 100, request_id: str | None = None
    ) -> dict[str, Any]:
        """Idempotently project durable SAR lineage events into SDDG.

        Delivery is at-least-once. Graph writes are immutable/idempotent, so a crash
        after projection but before acknowledgement is safe to replay.
        """
        if not all(hasattr(artifact_registrar, name) for name in (
            "list_lineage_outbox", "get", "mark_lineage_event_applied",
            "mark_lineage_event_failed",
        )):
            raise TypeError("Artifact registrar does not implement the SAR lineage outbox protocol")

        report: dict[str, Any] = {
            "attempted": 0,
            "applied_event_ids": [],
            "retryable_event_ids": [],
            "permanent_failure_event_ids": [],
            "retryable_request_ids": [],
            "permanent_failure_request_ids": [],
            "lineage_by_request_id": {},
        }
        if request_id is None:
            events = artifact_registrar.list_lineage_outbox(limit=limit)
        else:
            events = artifact_registrar.list_lineage_outbox(
                limit=limit, request_id=request_id
            )
        for event in events:
            event_id = event["event_id"]
            payload = event["payload"]
            provenance = payload["provenance"]
            report["attempted"] += 1
            try:
                if payload.get("schema_version") != "1.0":
                    raise GraphError(
                        f"Unsupported SAR lineage outbox schema version: {payload.get('schema_version')!r}"
                    )
                source_artifacts = [
                    artifact_registrar.get(artifact_id)
                    for artifact_id in provenance.get("source_artifact_ids", [])
                ]
                lineage = self.register_enrichment(
                    artifacts=payload["artifacts"],
                    provenance=provenance,
                    source_artifacts=source_artifacts,
                )
                artifact_registrar.mark_lineage_event_applied(event_id)
                report["applied_event_ids"].append(event_id)
                report["lineage_by_request_id"][event["request_id"]] = lineage
            except GraphError as exc:
                artifact_registrar.mark_lineage_event_failed(
                    event_id, str(exc), retryable=False
                )
                report["permanent_failure_event_ids"].append(event_id)
                report["permanent_failure_request_ids"].append(event["request_id"])
            except Exception as exc:
                artifact_registrar.mark_lineage_event_failed(
                    event_id, str(exc), retryable=True
                )
                report["retryable_event_ids"].append(event_id)
                report["retryable_request_ids"].append(event["request_id"])
        return report
