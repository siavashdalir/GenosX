"""Generic, contract-first capability invocation with authenticated production gates."""
from __future__ import annotations

import base64
import hashlib
import importlib
import json
import os
import re
import subprocess
import stat
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .registry import CapabilityRegistry


class CapabilityExecutionError(RuntimeError):
    """A registered capability failed during invocation or output validation."""


DEFAULT_EV02_APPROVAL_PUBLIC_KEY_FILE = Path("/etc/genosx/ev02-approval.pub")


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
    """Read HEAD and worktree state from the checkout containing this code.

    A caller-supplied path is only an assertion: it must resolve to the source
    checkout containing this module. Git repository redirection environment
    variables are removed so the caller cannot point Git at another repository.
    """
    runtime_repository = Path(__file__).resolve().parents[2]
    if repo_root is not None:
        requested_repository = Path(repo_root).expanduser().resolve()
        if requested_repository != runtime_repository:
            raise CapabilityExecutionError(
                "Requested repository root does not match the checkout containing the executing GenosX code."
            )
    repository = runtime_repository
    git_executable = Path("/usr/bin/git")
    if not git_executable.is_file() or not os.access(git_executable, os.X_OK):
        raise CapabilityExecutionError("Trusted Git executable /usr/bin/git is unavailable.")
    git_env = {
        key: value for key, value in os.environ.items()
        if not key.startswith("GIT_")
    }
    git_env["GIT_CONFIG_NOSYSTEM"] = "1"
    git_env["GIT_CONFIG_GLOBAL"] = os.devnull
    try:
        top = subprocess.run(
            [str(git_executable), "rev-parse", "--show-toplevel"], cwd=repository,
            env=git_env, text=True, capture_output=True, check=False,
        )
        if top.returncode != 0:
            raise CapabilityExecutionError("Cannot determine the running GenosX repository root.")
        actual_repository = Path(top.stdout.strip()).resolve()
        if actual_repository != runtime_repository:
            raise CapabilityExecutionError(
                "Git repository root differs from the checkout containing the executing GenosX code."
            )
        head = subprocess.run(
            [str(git_executable), "rev-parse", "HEAD"], cwd=actual_repository,
            env=git_env, text=True, capture_output=True, check=False,
        )
        if head.returncode != 0 or not re.fullmatch(r"[0-9a-f]{40}", head.stdout.strip()):
            raise CapabilityExecutionError("Cannot determine the running GenosX commit SHA.")
        status = subprocess.run(
            [
                str(git_executable), "-c", "core.fsmonitor=false",
                "-c", "core.untrackedCache=false",
                "-c", f"core.excludesFile={os.devnull}",
                "status", "--porcelain=v1", "--untracked-files=all",
            ],
            cwd=actual_repository, env=git_env,
            text=True, capture_output=True, check=False,
        )
        if status.returncode != 0:
            raise CapabilityExecutionError("Cannot verify that the GenosX working tree is clean.")
        return head.stdout.strip(), status.stdout
    except OSError as exc:
        raise CapabilityExecutionError(f"Cannot inspect the running GenosX checkout: {exc}") from exc


def load_trusted_approval_public_key(*, repo_root: str | Path | None = None) -> bytes:
    """Load the one deployment-pinned Ed25519 key from its fixed root-owned path.

    The key file and all parent directories must be root-owned and not writable
    by group or other users. The path is fixed in DEFAULT_EV02_APPROVAL_PUBLIC_KEY_FILE;
    neither request data nor process environment can select a different trust root.
    """
    # This trust root is pinned in code and provisioned by the system administrator.
    # Neither request data nor the caller's process environment can select a key.
    path = DEFAULT_EV02_APPROVAL_PUBLIC_KEY_FILE
    if not path.is_absolute():
        raise CapabilityExecutionError("Trusted EV-02 approval key path must be absolute.")
    repository = (
        Path(repo_root).resolve()
        if repo_root is not None else Path(__file__).resolve().parents[2]
    )
    try:
        resolved_path = path.resolve(strict=True)
    except OSError as exc:
        raise CapabilityExecutionError(
            f"Cannot resolve deployment-trusted EV-02 approval key path: {exc}"
        ) from exc
    if resolved_path == repository or repository in resolved_path.parents:
        raise CapabilityExecutionError(
            "Trusted EV-02 approval key must be stored outside the GenosX repository."
        )
    for directory in resolved_path.parents:
        try:
            directory_metadata = directory.stat()
        except OSError as exc:
            raise CapabilityExecutionError(
                f"Cannot verify trusted EV-02 approval key directory {directory}: {exc}"
            ) from exc
        if not stat.S_ISDIR(directory_metadata.st_mode):
            raise CapabilityExecutionError(
                f"Trusted EV-02 approval key parent {directory} is not a directory."
            )
        if directory_metadata.st_uid != 0:
            raise CapabilityExecutionError(
                f"Trusted EV-02 approval key parent {directory} must be owned by root."
            )
        if directory_metadata.st_mode & 0o022:
            raise CapabilityExecutionError(
                f"Trusted EV-02 approval key parent {directory} must not be group/world writable."
            )
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(resolved_path, flags)
        with os.fdopen(descriptor, "rb") as stream:
            metadata = os.fstat(stream.fileno())
            if not stat.S_ISREG(metadata.st_mode):
                raise CapabilityExecutionError(
                    "Trusted EV-02 approval key must be a regular file."
                )
            if metadata.st_uid != 0:
                raise CapabilityExecutionError(
                    "Trusted EV-02 approval key file must be owned by root."
                )
            if metadata.st_mode & 0o022:
                raise CapabilityExecutionError(
                    "Trusted EV-02 approval key file must not be group/world writable."
                )
            encoded = stream.read(4097)
            if len(encoded) > 4096:
                raise CapabilityExecutionError(
                    "Trusted EV-02 approval key file is unexpectedly large."
                )
    except CapabilityExecutionError:
        raise
    except OSError as exc:
        raise CapabilityExecutionError(
            f"Cannot read deployment-trusted EV-02 approval key file: {exc}"
        ) from exc
    try:
        key_bytes = base64.b64decode(encoded.strip(), validate=True)
        if len(key_bytes) != 32:
            raise ValueError("key must decode to exactly 32 bytes")
    except (ValueError, TypeError) as exc:
        raise CapabilityExecutionError(
            f"Trusted EV-02 approval key file contains invalid base64 key data: {exc}"
        ) from exc
    return key_bytes


def verify_production_readiness_approval(
    approval: ProductionReadinessApproval | dict[str, Any] | None,
    expected_commit_sha: str | None = None,
    *,
    repo_root: str | Path | None = None,
) -> dict[str, Any]:
    """Verify a signed review, clean checkout and actual HEAD against a root-owned trust anchor.

    The public key comes from a root-owned, non-group/world-writable file outside
    the repository (default /etc/genosx/ev02-approval.pub). Only the private key
    holder can produce an approval signature; application callers cannot replace
    the trust anchor through request data or an environment-supplied key value.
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

    running_sha, worktree_changes = get_repository_state(repo_root)
    if worktree_changes:
        raise CapabilityExecutionError(
            "Production execution is blocked because the running GenosX working tree is dirty."
        )
    if attestation.reviewed_commit_sha != running_sha:
        raise CapabilityExecutionError(
            "Review approval commit does not match the actual running GenosX HEAD."
        )

    public_key_bytes = load_trusted_approval_public_key(repo_root=repo_root)
    try:
        public_key = Ed25519PublicKey.from_public_bytes(public_key_bytes)
    except ValueError as exc:
        raise CapabilityExecutionError(
            "Trusted EV-02 approval public key is invalid."
        ) from exc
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
