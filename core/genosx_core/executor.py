"""Generic, contract-first capability invocation protocol."""
from __future__ import annotations
import importlib
import json
from typing import Any
from .registry import CapabilityRegistry

class CapabilityExecutionError(RuntimeError):
    """A registered capability failed during invocation or output validation."""

class CapabilityExecutor:
    """Execute explicitly registered adapters using one stable call signature.

    Every adapter implements execute(inputs: dict, context: dict) -> dict.
    Discovery and validation are registry responsibilities; execution is an
    explicit operation and is the only point where implementation code imports.
    """
    def __init__(self, registry: CapabilityRegistry):
        self.registry = registry

    def execute(self, capability_id: str, inputs: dict[str, Any], *,
                context: dict[str, Any] | None = None,
                version: str | None = None) -> dict[str, Any]:
        row = self.registry.resolve(capability_id, version)
        self.registry.validate_payload(capability_id, "inputs", inputs, version)
        module_name, attribute = row[2].implementation.split(":", 1)
        try:
            module = importlib.import_module(module_name)
            adapter = getattr(module, attribute)
            if not callable(adapter):
                raise TypeError(f"Registered adapter is not callable: {module_name}:{attribute}")
            outputs = adapter(inputs=inputs, context=context or {})
            if not isinstance(outputs, dict):
                raise TypeError("Capability adapters must return an object keyed by output port")
            for port in row[2].outputs:
                if port.name in outputs and port.contract.kind == "json_schema":
                    json.dumps(outputs[port.name], allow_nan=False)
            self.registry.validate_payload(capability_id, "outputs", outputs, version)
            return outputs
        except Exception as exc:
            if isinstance(exc, CapabilityExecutionError):
                raise
            raise CapabilityExecutionError(f"{capability_id} execution failed: {exc}") from exc
