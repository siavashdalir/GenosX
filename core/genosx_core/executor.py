"""Generic, contract-first capability invocation protocol."""
from __future__ import annotations
import importlib
import json
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from .registry import CapabilityRegistry

class CapabilityExecutionError(RuntimeError):
    """A registered capability failed during invocation or output validation."""

class ProductionReadinessApproval(BaseModel):
    """Explicit Claude review attestation required by review-gated capabilities."""
    model_config = ConfigDict(extra="forbid", frozen=True)
    reviewer: Literal["claude"]
    decision: Literal["production_ready"]
    reviewed_commit_sha: str = Field(pattern=r"^[0-9a-f]{40}$")
    review_reference: str = Field(min_length=1)
    reviewed_at: str = Field(min_length=1)

class CapabilityExecutor:
    """Execute registered adapters through the stable inputs/context protocol."""
    def __init__(self, registry: CapabilityRegistry):
        self.registry = registry

    def execute(self, capability_id: str, inputs: dict[str, Any], *,
                context: dict[str, Any] | None = None,
                version: str | None = None,
                approval: dict[str, Any] | None = None,
                expected_commit_sha: str | None = None) -> dict[str, Any]:
        row = self.registry.resolve(capability_id, version)
        cap = row[2]
        if cap.execution_gate == "external_production_review":
            if approval is None or expected_commit_sha is None:
                raise CapabilityExecutionError(
                    f"{capability_id} is blocked: Claude production-readiness approval "
                    "and the exact reviewed commit SHA are required."
                )
            try:
                attestation = ProductionReadinessApproval.model_validate(approval)
            except ValidationError as exc:
                raise CapabilityExecutionError(f"Invalid production-readiness approval: {exc}") from exc
            if attestation.reviewed_commit_sha != expected_commit_sha:
                raise CapabilityExecutionError(
                    "Review approval commit does not match the code commit selected for execution."
                )
        self.registry.validate_payload(capability_id, "inputs", inputs, version)
        module_name, attribute = cap.implementation.split(":", 1)
        try:
            module = importlib.import_module(module_name)
            adapter = getattr(module, attribute)
            if not callable(adapter):
                raise TypeError(f"Registered adapter is not callable: {module_name}:{attribute}")
            outputs = adapter(inputs=inputs, context=context or {})
            if not isinstance(outputs, dict):
                raise TypeError("Capability adapters must return an object keyed by output port")
            for port in cap.outputs:
                if port.name in outputs and port.contract.kind == "json_schema":
                    json.dumps(outputs[port.name], allow_nan=False)
            self.registry.validate_payload(capability_id, "outputs", outputs, version)
            return outputs
        except Exception as exc:
            if isinstance(exc, CapabilityExecutionError):
                raise
            raise CapabilityExecutionError(f"{capability_id} execution failed: {exc}") from exc
