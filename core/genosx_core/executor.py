"""Generic, contract-first capability invocation with authenticated production gates."""
from __future__ import annotations

import base64
import hashlib
import importlib
import json
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .registry import CapabilityRegistry


class CapabilityExecutionError(RuntimeError):
    """A registered capability failed during invocation or output validation."""


class ProductionReadinessApproval(BaseModel):
    """Cryptographically signed independent review approval for one exact revision."""
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    reviewer: Literal["claude"]
    decision: Literal["production_ready"]
    reviewed_commit_sha: str = Field(pattern=r"^[0-9a-f]{40}$")
    review_reference: str = Field(min_length=1, max_length=2048)
    reviewed_at: str = Field(min_length=1, max_length=64)
    signature_algorithm: Literal["ed25519"]
    signature: str = Field(min_length=80, max_length=128)


def canonical_approval_payload(approval: ProductionReadinessApproval | dict[str, Any]) -> bytes:
    """Return the exact canonical bytes that the trusted reviewer must sign."""
    attestation = (
        approval if isinstance(approval, ProductionReadinessApproval)
        else ProductionReadinessApproval.model_validate(approval)
    )
    payload = {
        "reviewer": attestation.reviewer,
        "decision": attestation.decision,
        "reviewed_commit_sha": attestation.reviewed_commit_sha,
        "review_reference": attestation.review_reference,
        "reviewed_at": attestation.reviewed_at,
        "signature_algorithm": attestation.signature_algorithm,
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def get_repository_state(repo_root: str | Path | None = None) -> tuple[str, str]:
    """Read the actual checked-out HEAD and tracked/untracked worktree changes."""
    root = Path(repo_root).resolve() if repo_root is not None else Path(__file__).resolve().parents[2]
    try:
        top = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"], cwd=root,
            text=True, capture_output=True, check=False,
        )
        if top.returncode != 0:
            raise CapabilityExecutionError("Cannot determine the running GenosX repository root.")
        repository = Path(top.stdout.strip()).resolve()
        head = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=repository,
            text=True, capture_output=True, check=False,
        )
        if head.returncode != 0 or not re.fullmatch(r"[0-9a-f]{40}", head.stdout.strip()):
            raise CapabilityExecutionError("Cannot determine the running GenosX commit SHA.")
        status = subprocess.run(
            ["git", "status", "--porcelain=v1", "--untracked-files=all"], cwd=repository,
            text=True, capture_output=True, check=False,
        )
        if status.returncode != 0:
            raise CapabilityExecutionError("Cannot verify that the GenosX working tree is clean.")
        return head.stdout.strip(), status.stdout
    except OSError as exc:
        raise CapabilityExecutionError(f"Cannot inspect the running GenosX checkout: {exc}") from exc


def verify_production_readiness_approval(
    approval: ProductionReadinessApproval | dict[str, Any] | None,
    expected_commit_sha: str | None = None,
    *,
    repo_root: str | Path | None = None,
) -> dict[str, Any]:
    """Verify reviewer signature, clean checkout and approval against the actual HEAD.

    GENOSX_EV02_APPROVAL_PUBLIC_KEY must be an out-of-band, deployment-protected
    base64 encoding of the raw 32-byte Ed25519 public key. The corresponding
    private key must never be available to the application or its caller.
    """
    if approval is None:
        raise CapabilityExecutionError(
            "Claude production-readiness approval is required for this capability."
        )
    try:
        attestation = (
            approval if isinstance(approval, ProductionReadinessApproval)
            else ProductionReadinessApproval.model_validate(approval)
        )
        reviewed_at = datetime.fromisoformat(attestation.reviewed_at.replace("Z", "+00:00"))
        if reviewed_at.tzinfo is None:
            raise ValueError("reviewed_at must include a timezone")
        signature = base64.b64decode(attestation.signature, validate=True)
        if len(signature) != 64:
            raise ValueError("Ed25519 signature must be 64 bytes")
    except (ValidationError, ValueError, TypeError) as exc:
        raise CapabilityExecutionError(f"Invalid production-readiness approval: {exc}") from exc

    public_key_value = os.environ.get("GENOSX_EV02_APPROVAL_PUBLIC_KEY", "")
    try:
        public_key_bytes = base64.b64decode(public_key_value, validate=True)
        if len(public_key_bytes) != 32:
            raise ValueError("trusted Ed25519 public key must decode to exactly 32 bytes")
        public_key = Ed25519PublicKey.from_public_bytes(public_key_bytes)
    except (ValueError, TypeError) as exc:
        raise CapabilityExecutionError(
            "Trusted EV-02 approval public key is not configured correctly in the protected runtime environment."
        ) from exc

    running_sha, worktree_changes = get_repository_state(repo_root)
    if worktree_changes:
        raise CapabilityExecutionError(
            "Production execution is blocked because the running GenosX working tree is dirty."
        )
    if attestation.reviewed_commit_sha != running_sha:
        raise CapabilityExecutionError(
            "Review approval commit does not match the actual running GenosX HEAD."
        )
    if expected_commit_sha is not None:
        if not re.fullmatch(r"[0-9a-f]{40}", expected_commit_sha):
            raise CapabilityExecutionError("expected_commit_sha must be a full 40-character commit SHA.")
        if expected_commit_sha != running_sha:
            raise CapabilityExecutionError(
                "Caller-supplied expected commit SHA does not match the actual running GenosX HEAD."
            )
    try:
        public_key.verify(signature, canonical_approval_payload(attestation))
    except InvalidSignature as exc:
        raise CapabilityExecutionError(
            "Production-readiness approval signature is invalid or has been altered."
        ) from exc

    return {
        "reviewer": attestation.reviewer,
        "decision": attestation.decision,
        "reviewed_commit_sha": attestation.reviewed_commit_sha,
        "review_reference": attestation.review_reference,
        "reviewed_at": attestation.reviewed_at,
        "signature_algorithm": attestation.signature_algorithm,
        "signature": attestation.signature,
        "public_key_sha256": hashlib.sha256(public_key_bytes).hexdigest(),
        "running_commit_sha": running_sha,
        "working_tree_clean": True,
        "signature_verified": True,
    }


class CapabilityExecutor:
    """Execute registered adapters through the stable inputs/context protocol."""
    def __init__(self, registry: CapabilityRegistry):
        self.registry = registry

    def validate_production_approval(
        self, approval: dict[str, Any] | None, expected_commit_sha: str | None = None
    ) -> dict[str, Any]:
        return verify_production_readiness_approval(approval, expected_commit_sha)

    def execute(self, capability_id: str, inputs: dict[str, Any], *,
                context: dict[str, Any] | None = None,
                version: str | None = None,
                approval: dict[str, Any] | None = None,
                expected_commit_sha: str | None = None) -> dict[str, Any]:
        row = self.registry.resolve(capability_id, version)
        cap = row[2]
        execution_context = dict(context or {})
        production_review = None
        if cap.execution_gate == "external_production_review":
            try:
                production_review = self.validate_production_approval(
                    approval, expected_commit_sha
                )
            except CapabilityExecutionError:
                raise
            execution_context["production_approval"] = (
                approval.model_dump(mode="json") if isinstance(approval, ProductionReadinessApproval)
                else dict(approval or {})
            )
            execution_context["production_review"] = production_review

        self.registry.validate_payload(capability_id, "inputs", inputs, version)
        module_name, attribute = cap.implementation.split(":", 1)
        try:
            module = importlib.import_module(module_name)
            adapter = getattr(module, attribute)
            if not callable(adapter):
                raise TypeError(f"Registered adapter is not callable: {module_name}:{attribute}")
            outputs = adapter(inputs=inputs, context=execution_context)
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
