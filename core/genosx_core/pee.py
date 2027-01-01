"""Progressive Enrichment Engine: resolve, validate, plan, execute and record."""
from __future__ import annotations
import hashlib
import json
import os
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any, Protocol
from pydantic import BaseModel, ConfigDict, Field
from .executor import CapabilityExecutionError, CapabilityExecutor
from .registry import CapabilityRegistry, PayloadValidationError
from .sar import SQLiteArtifactRegistrar
from .sddg import SQLiteScientificDependencyGraph

def _json_default(value: Any):
    """Serialize supported domain objects deterministically for provenance fingerprints."""
    if is_dataclass(value):
        return asdict(value)
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if hasattr(value, "tolist"):
        return value.tolist()
    if hasattr(value, "__dict__"):
        return vars(value)
    raise TypeError(f"Unsupported provenance input type: {type(value).__name__}")


class EnrichmentPlanningError(ValueError): pass
class EnrichmentBlockedError(RuntimeError): pass
class ArtifactRegistrationError(RuntimeError): pass

class EnrichmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    request_id: str = Field(min_length=1, max_length=128)
    capability_id: str = Field(min_length=1)
    capability_version: str | None = None
    inputs: dict[str, Any]
    context: dict[str, Any] = Field(default_factory=dict)
    dependency_results: dict[str, Any] = Field(default_factory=dict)
    approval: dict[str, Any] | None = None
    expected_commit_sha: str | None = None

class EnrichmentPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    request_id: str
    capability_id: str
    capability_version: str
    owner: str
    required_dependencies: tuple[str, ...]
    input_ports: tuple[str, ...]
    output_ports: tuple[str, ...]
    deterministic: bool
    execution_gate: str
    execution_allowed: bool
    blocked_reason: str | None = None

class ArtifactRegistrar(Protocol):
    def register(self, *, request_id: str, capability_id: str, capability_version: str,
                 outputs: dict[str, Any], provenance: dict[str, Any]) -> dict[str, dict[str, Any]]:
        ...

class InMemoryArtifactRegistrar:
    """Temporary deterministic registrar for isolated tests."""

    registry_name = "in_memory_adapter_not_production_sar"
    def __init__(self):
        self.records: dict[str, dict[str, Any]] = {}

    def register(self, *, request_id, capability_id, capability_version, outputs, provenance):
        registered = {}
        for port_name, payload in sorted(outputs.items()):
            try:
                canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
            except (TypeError, ValueError) as exc:
                raise ArtifactRegistrationError(
                    f"Output port {port_name!r} is not JSON serializable; SAR adapter required for this type."
                ) from exc
            digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            identity = f"{capability_id}@{capability_version}:{port_name}:{digest}"
            artifact_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()
            record = {
                "artifact_id": artifact_id,
                "port": port_name,
                "capability_id": capability_id,
                "capability_version": capability_version,
                "content_sha256": digest,
                "request_id": request_id,
                "provenance": provenance,
                "persistence": "in_memory_only_not_sar",
            }
            self.records[artifact_id] = record
            registered[port_name] = record
        return registered

def _default_sar_database_path() -> Path:
    """Use persistent per-user state outside the immutable GenosX checkout."""
    repository_root = Path(__file__).resolve().parents[2]
    configured = os.environ.get("GENOSX_SAR_PATH")
    if configured:
        candidate = Path(configured).expanduser()
        if not candidate.is_absolute():
            raise ValueError("GENOSX_SAR_PATH must be an absolute path outside the source checkout")
    else:
        state_home = Path(
            os.environ.get("XDG_STATE_HOME") or (Path.home() / ".local" / "state")
        ).expanduser()
        if not state_home.is_absolute():
            raise ValueError("XDG_STATE_HOME must be an absolute path")
        candidate = state_home / "genosx" / "sar.sqlite3"
    resolved = candidate.resolve()
    if resolved == repository_root or repository_root in resolved.parents:
        raise ValueError(
            f"SAR database must be outside the GenosX source checkout: {resolved}"
        )
    return resolved


class ProgressiveEnrichmentEngine:
    """Generic PEE orchestration; scientific semantics stay in module adapters."""
    def __init__(self, registry: CapabilityRegistry, executor: CapabilityExecutor | None = None,
                 artifact_registrar: ArtifactRegistrar | None = None,
                 dependency_graph: SQLiteScientificDependencyGraph | None = None):
        self.registry = registry
        self.executor = executor or CapabilityExecutor(registry)
        self.artifact_registrar = artifact_registrar or SQLiteArtifactRegistrar(
            _default_sar_database_path()
        )
        self.dependency_graph = dependency_graph
        if self.dependency_graph is None and hasattr(self.artifact_registrar, "database_path"):
            self.dependency_graph = SQLiteScientificDependencyGraph(
                self.artifact_registrar.database_path
            )

    @staticmethod
    def _request(value: EnrichmentRequest | dict[str, Any]) -> EnrichmentRequest:
        return value if isinstance(value, EnrichmentRequest) else EnrichmentRequest.model_validate(value)

    def resolve(self, request: EnrichmentRequest | dict[str, Any]):
        req = self._request(request)
        return self.registry.resolve(req.capability_id, req.capability_version)

    def validate(self, request: EnrichmentRequest | dict[str, Any]) -> EnrichmentRequest:
        req = self._request(request)
        self.registry.validate_payload(req.capability_id, "inputs", req.inputs, req.capability_version)
        return req

    def plan(self, request: EnrichmentRequest | dict[str, Any]) -> EnrichmentPlan:
        req = self.validate(request)
        row = self.registry.resolve(req.capability_id, req.capability_version)
        module_id, module_version, cap, _ = row
        required = tuple(sorted(dep.target for dep in cap.dependencies if dep.required))
        missing = [dep for dep in required if dep not in req.dependency_results]
        if missing:
            raise EnrichmentPlanningError(
                f"{req.capability_id} is missing required dependency results: {', '.join(missing)}"
            )
        allowed, reason = True, None
        if cap.execution_gate == "external_production_review":
            try:
                self.executor.validate_production_approval(
                    req.approval, req.expected_commit_sha
                )
            except CapabilityExecutionError as exc:
                allowed, reason = False, str(exc)
        return EnrichmentPlan(
            request_id=req.request_id,
            capability_id=cap.capability_id,
            capability_version=cap.version,
            owner=module_id,
            required_dependencies=required,
            input_ports=tuple(port.name for port in cap.inputs),
            output_ports=tuple(port.name for port in cap.outputs),
            deterministic=cap.deterministic,
            execution_gate=cap.execution_gate,
            execution_allowed=allowed,
            blocked_reason=reason,
        )

    def enrich(self, request: EnrichmentRequest | dict[str, Any]) -> dict[str, Any]:
        req = self._request(request)
        plan = self.plan(req)
        if not plan.execution_allowed:
            raise EnrichmentBlockedError(plan.blocked_reason or "Capability execution is blocked.")
        if plan.execution_gate == "external_production_review":
            signer_ready = getattr(self.artifact_registrar, "ensure_signing_ready", None)
            if not callable(signer_ready):
                raise EnrichmentBlockedError(
                    "Production capability requires a persistent SAR registrar with an external Ed25519 signer."
                )
            try:
                signer_ready()
                if not getattr(self.artifact_registrar, "deployment_trust_anchor_verified", False):
                    raise RuntimeError(
                        "SAR signer was not loaded from the root-provisioned private key and external public trust anchor."
                    )
                if not hasattr(self.artifact_registrar, "require_signatures"):
                    raise RuntimeError(
                        "Production SAR registrar does not expose mandatory signature enforcement."
                    )
                self.artifact_registrar.require_signatures = True
            except Exception as exc:
                raise EnrichmentBlockedError(
                    f"Production capability is blocked because the SAR signer is unavailable: {exc}"
                ) from exc
        execution_context = dict(req.context)
        # Build provenance before execution so the production adapter can sign
        # the manifest before returning a successful system-generation result.
        _, _, capability, _ = self.registry.resolve(req.capability_id, plan.capability_version)
        input_json = json.dumps(req.inputs, sort_keys=True, separators=(",", ":"), allow_nan=False, default=_json_default)
        provenance = {
            "request_id": req.request_id,
            "entity_id": req.context.get("entity_id") or req.context.get("world_id"),
            "world_id": req.context.get("world_id"),
            "code_revision": req.context.get("code_revision"),
            "source_artifact_ids": sorted(req.context.get("source_artifact_ids", [])),
            "formula_model_versions": req.context.get("formula_model_versions", {}),
            "input_sha256": hashlib.sha256(input_json.encode("utf-8")).hexdigest(),
            "output_contracts": {
                port.name: {"kind": port.contract.kind, "ref": port.contract.ref}
                for port in capability.outputs
            },
            "capability_id": plan.capability_id,
            "capability_version": plan.capability_version,
            "owner": plan.owner,
            "root_seed": req.context.get("root_seed"),
            "configuration_sha256": req.context.get("configuration_sha256"),
            "dependency_results": sorted(req.dependency_results),
            "deterministic": plan.deterministic,
        }
        if plan.execution_gate == "external_production_review":
            provenance["production_review"] = self.executor.validate_production_approval(
                req.approval, req.expected_commit_sha
            )
        execution_context["_pee_artifact_registrar"] = self.artifact_registrar
        execution_context["_pee_request_id"] = req.request_id
        execution_context["_pee_capability_id"] = plan.capability_id
        execution_context["_pee_capability_version"] = plan.capability_version
        execution_context["_pee_artifact_provenance"] = provenance
        outputs = self.executor.execute(
            req.capability_id,
            req.inputs,
            context=execution_context,
            version=plan.capability_version,
            approval=req.approval,
            expected_commit_sha=req.expected_commit_sha,
        )
        artifacts = self.artifact_registrar.register(
            request_id=req.request_id,
            capability_id=plan.capability_id,
            capability_version=plan.capability_version,
            outputs=outputs,
            provenance=provenance,
        )
        lineage = None
        if self.dependency_graph is not None:
            reconciliation = None
            if (
                hasattr(self.artifact_registrar, "list_lineage_outbox")
                and hasattr(self.dependency_graph, "reconcile_lineage_outbox")
            ):
                reconciliation = self.dependency_graph.reconcile_lineage_outbox(
                    self.artifact_registrar
                )
                if req.request_id in (
                    reconciliation["retryable_request_ids"]
                    + reconciliation["permanent_failure_request_ids"]
                ):
                    raise ArtifactRegistrationError(
                        "SAR artifact revisions were stored, but SDDG lineage reconciliation failed; "
                        "the durable outbox retains the event for audit/recovery."
                    )
                lineage = reconciliation["lineage_by_request_id"].get(req.request_id)

                if hasattr(self.artifact_registrar, "lineage_event_statuses"):
                    statuses = self.artifact_registrar.lineage_event_statuses(req.request_id)
                    if not statuses:
                        raise ArtifactRegistrationError(
                            "SAR artifact revisions were stored, but no durable lineage-outbox "
                            "event exists for the current request."
                        )
                    if any(item["status"] != "applied" for item in statuses):
                        targeted = self.dependency_graph.reconcile_lineage_outbox(
                            self.artifact_registrar, request_id=req.request_id
                        )
                        if req.request_id in (
                            targeted["retryable_request_ids"]
                            + targeted["permanent_failure_request_ids"]
                        ):
                            raise ArtifactRegistrationError(
                                "SAR artifact revisions were stored, but the current request's "
                                "targeted SDDG reconciliation failed; the outbox retains the event."
                            )
                        statuses = self.artifact_registrar.lineage_event_statuses(req.request_id)
                        if any(item["status"] != "applied" for item in statuses):
                            raise ArtifactRegistrationError(
                                "SAR artifact revisions were stored, but the current request's "
                                "lineage event remains unapplied; PEE completion is blocked."
                            )
                        lineage = targeted["lineage_by_request_id"].get(req.request_id) or lineage

            if lineage is None:
                source_artifacts = []
                for artifact_id in provenance["source_artifact_ids"]:
                    if not hasattr(self.artifact_registrar, "get"):
                        raise ArtifactRegistrationError(
                            "Source artifact lineage requires an artifact registrar with get()."
                        )
                    source_artifacts.append(self.artifact_registrar.get(artifact_id))
                lineage = self.dependency_graph.register_enrichment(
                    artifacts=artifacts, provenance=provenance, source_artifacts=source_artifacts
                )
        return {
            "request_id": req.request_id,
            "status": "completed",
            "capability_id": plan.capability_id,
            "capability_version": plan.capability_version,
            "outputs": outputs,
            "artifacts": artifacts,
            "provenance": provenance,
            "artifact_registry": getattr(self.artifact_registrar, "registry_name", type(self.artifact_registrar).__name__),
            "dependency_graph": getattr(self.dependency_graph, "registry_name", None),
            "lineage": lineage,
        }
