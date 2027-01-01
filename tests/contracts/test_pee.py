from pathlib import Path
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from genosx_core import (
    CapabilityExecutionError,
    CapabilityRegistry,
    EnrichmentBlockedError,
    EnrichmentPlanningError,
    InMemoryArtifactRegistrar,
    ProgressiveEnrichmentEngine,
    SQLiteArtifactRegistrar,
)

ROOT = Path(__file__).resolve().parents[2]


def _mock_runtime_integrity_for_approval_unit_test(monkeypatch, executor_module):
    # Signature/HEAD tests isolate approval semantics. Runtime isolation is
    # covered separately by the runtime-integrity tests.
    monkeypatch.setattr(
        executor_module,
        "verify_runtime_code_integrity",
        lambda repo_root=None: {
            "source_manifest_sha256": "f" * 64,
            "loaded_project_packages_bound_to_checkout": True,
            "immutable_runtime_required": True,
            "isolated_python_verified": True,
        },
    )


@pytest.fixture
def engine():
    registry = CapabilityRegistry.load(ROOT / "contracts" / "registry.json")
    registrar = InMemoryArtifactRegistrar()
    return ProgressiveEnrichmentEngine(registry, artifact_registrar=registrar), registrar

def test_pee_plans_without_executing_and_records_ev01_output(engine):
    pee, registrar = engine
    request = {
        "request_id": "pee-ev01-test",
        "capability_id": "module1.ev01.catalogue_sizing",
        "capability_version": "1.0.0",
        "inputs": {"sizing_request": {"canonical_life_enabled_systems": 6}},
        "context": {"root_seed": 17, "configuration_sha256": "a" * 64},
    }
    plan = pee.plan(request)
    assert plan.execution_allowed is True
    assert plan.output_ports == ("sizing_result",)
    assert registrar.records == {}

    result = pee.enrich(request)
    record = result["artifacts"]["sizing_result"]
    assert result["status"] == "completed"
    assert record["content_sha256"]
    assert record["persistence"] == "in_memory_only_not_sar"
    assert record["artifact_id"] in registrar.records

def test_pee_requires_registered_dependency_results(engine):
    pee, _ = engine
    request = {
        "request_id": "pee-missing-dependency",
        "capability_id": "module1.systems.generate",
        "inputs": {
            "generation_request": {"seed": 4, "systems": 1, "formation": {}},
            "module0_snapshot": {},
        },
    }
    with pytest.raises(EnrichmentPlanningError, match="module0.snapshot.load_live"):
        pee.plan(request)

def _ev02_valid_generation_context():
    return {
        "root_seed": 781,
        "system_index": 0,
        "formation_settings": {
            "star": {"mass_solar_min": 1.0, "mass_solar_max": 1.0},
            "disk": {
                "mass_ratio_min": 0.03, "mass_ratio_max": 0.03,
                "characteristic_radius_median_au": 50.0,
                "characteristic_radius_log_sigma": 0.0,
                "characteristic_radius_min_au": 50.0,
                "characteristic_radius_max_au": 50.0,
                "lifetime_median_myr": 3.0, "lifetime_log_sigma": 0.0,
                "lifetime_min_myr": 3.0, "lifetime_max_myr": 3.0,
            },
        },
    }


def _ev02_valid_system_payload():
    from module1_world_engine.system_generation import generate_planetary_system
    context = _ev02_valid_generation_context()
    return generate_planetary_system(
        root_seed=context["root_seed"],
        system_index=context["system_index"],
        settings=context["formation_settings"],
    ).to_dict()


def test_pee_plans_ev02_but_blocks_execution_without_claude_approval(engine):
    pee, _ = engine
    request = {
        "request_id": "pee-ev02-review-gate",
        "capability_id": "module1.ev02.formation_audit",
        "inputs": {"planetary_system": _ev02_valid_system_payload()},
    }
    plan = pee.plan(request)
    assert plan.execution_allowed is False
    assert plan.blocked_reason
    with pytest.raises(EnrichmentBlockedError):
        pee.enrich(request)

def test_executor_cannot_bypass_ev02_review_gate(engine):
    pee, _ = engine
    with pytest.raises(CapabilityExecutionError, match="Claude production-readiness approval"):
        pee.executor.execute("module1.ev02.formation_audit", {})

def test_ev02_approval_requires_actual_head_and_rejects_caller_sha_mismatch(engine, monkeypatch):
    import base64
    import json
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from genosx_core import executor as executor_module

    pee, _ = engine
    current_sha = "c" * 40
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    monkeypatch.setattr(executor_module, "load_trusted_approval_public_key", lambda **kwargs: public_key)
    monkeypatch.setattr(executor_module, "get_repository_state", lambda repo_root=None: (current_sha, ""))
    _mock_runtime_integrity_for_approval_unit_test(monkeypatch, executor_module)

    approval = {
        "reviewer": "claude",
        "decision": "production_ready",
        "reviewed_commit_sha": current_sha,
        "review_reference": "https://example.invalid/independent-review",
        "reviewed_at": "2026-12-28T12:00:00Z",
        "signature_algorithm": "ed25519",
    }
    payload = json.dumps(approval, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False, allow_nan=False).encode("utf-8")
    approval["signature"] = base64.b64encode(private_key.sign(payload)).decode()

    request = {
        "request_id": "pee-ev02-wrong-expected-sha",
        "capability_id": "module1.ev02.formation_audit",
        "inputs": {"planetary_system": _ev02_valid_system_payload()},
        "context": {"trusted_generation_context": _ev02_valid_generation_context()},
        "approval": approval,
        "expected_commit_sha": "b" * 40,
    }
    plan = pee.plan(request)
    assert plan.execution_allowed is False
    assert "expected commit SHA" in plan.blocked_reason
    with pytest.raises(EnrichmentBlockedError, match="expected commit SHA"):
        pee.enrich(request)


def test_ev02_signed_approval_is_verified_and_persisted_in_provenance(engine, monkeypatch, tmp_path):
    import base64
    import json
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from genosx_core import executor as executor_module

    base_pee, _ = engine
    sar_key = Ed25519PrivateKey.generate()
    registrar = SQLiteArtifactRegistrar(
        tmp_path / "ev02-test-sar.sqlite3",
        signing_private_key=sar_key,
        trusted_public_key=sar_key.public_key(),
        require_signatures=True,
    )
    # This isolated test simulates a root-provisioned deployment trust anchor;
    # production still requires the registrar to load it from fixed root paths.
    ensure_signing_ready = registrar.ensure_signing_ready
    def ensure_test_signer():
        fingerprint = ensure_signing_ready()
        registrar._deployment_trust_anchor_verified = True
        return fingerprint
    monkeypatch.setattr(registrar, "ensure_signing_ready", ensure_test_signer)
    pee = ProgressiveEnrichmentEngine(base_pee.registry, artifact_registrar=registrar)
    current_sha = "d" * 40
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    monkeypatch.setattr(executor_module, "load_trusted_approval_public_key", lambda **kwargs: public_key)
    monkeypatch.setattr(executor_module, "get_repository_state", lambda repo_root=None: (current_sha, ""))
    _mock_runtime_integrity_for_approval_unit_test(monkeypatch, executor_module)

    approval = {
        "reviewer": "claude",
        "decision": "production_ready",
        "reviewed_commit_sha": current_sha,
        "review_reference": "https://example.invalid/independent-review",
        "reviewed_at": "2026-12-28T12:00:00Z",
        "signature_algorithm": "ed25519",
    }
    payload = json.dumps(approval, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False, allow_nan=False).encode("utf-8")
    approval["signature"] = base64.b64encode(private_key.sign(payload)).decode()
    result = pee.enrich({
        "request_id": "pee-ev02-signed-approval",
        "capability_id": "module1.ev02.formation_audit",
        "inputs": {"planetary_system": _ev02_valid_system_payload()},
        "context": {"trusted_generation_context": _ev02_valid_generation_context()},
        "approval": approval,
        "expected_commit_sha": current_sha,
    })
    review = result["provenance"]["production_review"]
    assert review["signature_verified"] is True
    assert review["working_tree_clean"] is True
    assert review["running_commit_sha"] == current_sha
    assert review["reviewed_commit_sha"] == current_sha
    assert result["outputs"]["audit_result"]["passed"] is True


def test_ev02_approval_rejects_dirty_tree_and_forged_signature(engine, monkeypatch):
    import base64
    import json
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from genosx_core import executor as executor_module

    pee, _ = engine
    current_sha = "e" * 40
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    monkeypatch.setattr(executor_module, "load_trusted_approval_public_key", lambda **kwargs: public_key)
    monkeypatch.setattr(executor_module, "get_repository_state", lambda repo_root=None: (current_sha, " M core/file.py"))
    _mock_runtime_integrity_for_approval_unit_test(monkeypatch, executor_module)

    approval = {
        "reviewer": "claude",
        "decision": "production_ready",
        "reviewed_commit_sha": current_sha,
        "review_reference": "https://example.invalid/independent-review",
        "reviewed_at": "2026-12-28T12:00:00Z",
        "signature_algorithm": "ed25519",
    }
    payload = json.dumps(approval, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False, allow_nan=False).encode("utf-8")
    approval["signature"] = base64.b64encode(private_key.sign(payload)).decode()
    with pytest.raises(CapabilityExecutionError, match="working tree is dirty"):
        pee.executor.validate_production_approval(approval, current_sha)

    monkeypatch.setattr(executor_module, "get_repository_state", lambda repo_root=None: (current_sha, ""))
    _mock_runtime_integrity_for_approval_unit_test(monkeypatch, executor_module)
    approval["review_reference"] = "https://example.invalid/changed-after-signing"
    with pytest.raises(CapabilityExecutionError, match="signature is invalid"):
        pee.executor.validate_production_approval(approval, current_sha)


def test_pee_uses_persistent_sar_by_default(engine, tmp_path, monkeypatch):
    pee, _ = engine
    database = tmp_path / "default-sar.sqlite3"
    monkeypatch.setenv("GENOSX_SAR_PATH", str(database))

    configured = ProgressiveEnrichmentEngine(pee.registry)

    assert isinstance(configured.artifact_registrar, SQLiteArtifactRegistrar)
    assert configured.dependency_graph.registry_name == "sqlite_sddg"
    assert database.is_file()


def test_pee_persists_a_small_ev01_result_through_sar(engine, tmp_path, monkeypatch):
    pee, _ = engine
    database = tmp_path / "ev01-sar.sqlite3"
    monkeypatch.setenv("GENOSX_SAR_PATH", str(database))
    registrar = SQLiteArtifactRegistrar(
        database,
        signing_private_key=Ed25519PrivateKey.from_private_bytes(bytes(range(32))),
        require_signatures=True,
    )
    persistent_pee = ProgressiveEnrichmentEngine(
        pee.registry, artifact_registrar=registrar
    )

    result = persistent_pee.enrich({
        "request_id": "pee-ev01-persistent-sar",
        "capability_id": "module1.ev01.catalogue_sizing",
        "capability_version": "1.0.0",
        "inputs": {"sizing_request": {"canonical_life_enabled_systems": 6}},
        "context": {"root_seed": 17, "configuration_sha256": "a" * 64},
    })

    assert result["artifact_registry"] == "sqlite_persistent_sar"
    assert result["dependency_graph"] == "sqlite_sddg"
    receipt = result["artifacts"]["sizing_result"]
    stored = persistent_pee.artifact_registrar.get(receipt["artifact_id"])
    assert stored["payload"] == result["outputs"]["sizing_result"]
    assert persistent_pee.artifact_registrar.verify(receipt["artifact_id"])
    lineage = result["lineage"]["artifacts"]["sizing_result"]
    assert persistent_pee.dependency_graph.get_node(lineage["node_id"])["artifact_id"] == receipt["artifact_id"]
    assert persistent_pee.dependency_graph.upstream(lineage["node_id"])[0]["node_id"] == result["lineage"]["input_node_id"]
    assert persistent_pee.artifact_registrar.list_lineage_outbox() == []



def test_pee_targets_its_lineage_event_when_global_outbox_batch_is_full(tmp_path, monkeypatch):
    registry = CapabilityRegistry.load(ROOT / "contracts" / "registry.json")
    database = tmp_path / "pee-backlog.sqlite3"
    monkeypatch.setenv("GENOSX_SAR_PATH", str(database))
    persistent_pee = ProgressiveEnrichmentEngine(registry)

    for index in range(105):
        persistent_pee.artifact_registrar.register(
            request_id=f"backlog-{index:03d}",
            capability_id="module1.test.calculate",
            capability_version="1.0.0",
            outputs={"result": {"value": index}},
            provenance={
                "entity_id": f"backlog-world-{index}",
                "input_sha256": f"{index:064x}",
                "source_artifact_ids": [],
                "owner": "module1",
                "capability_id": "module1.test.calculate",
                "capability_version": "1.0.0",
            },
        )

    result = persistent_pee.enrich({
        "request_id": "pee-current-behind-backlog",
        "capability_id": "module1.ev01.catalogue_sizing",
        "capability_version": "1.0.0",
        "inputs": {"sizing_request": {"canonical_life_enabled_systems": 6}},
        "context": {"root_seed": 19},
    })

    statuses = persistent_pee.artifact_registrar.lineage_event_statuses(
        "pee-current-behind-backlog"
    )
    assert statuses
    assert all(item["status"] == "applied" for item in statuses)
    assert result["status"] == "completed"
    assert result["lineage"]["artifacts"]["sizing_result"]["artifact_id"] == (
        result["artifacts"]["sizing_result"]["artifact_id"]
    )


def test_ev02_gate_blocks_full_world_generation_capability_without_approval(engine):
    pee, _ = engine
    request = {
        "request_id": "pee-system-production-gate",
        "capability_id": "module1.systems.generate",
        "capability_version": "1.0.0",
        "inputs": {
            "generation_request": {"seed": 7, "systems": 1, "formation": {}},
            "module0_snapshot": {},
        },
        "dependency_results": {
            "module0.snapshot.load_live": {"snapshot": {}},
        },
    }
    plan = pee.plan(request)
    assert plan.execution_allowed is False
    assert "production-readiness approval" in plan.blocked_reason
    with pytest.raises(EnrichmentBlockedError):
        pee.enrich(request)


def test_single_system_generation_capability_is_also_blocked_without_approval(engine):
    pee, _ = engine
    request = {
        "request_id": "pee-single-system-production-gate",
        "capability_id": "module1.system.generate_single",
        "capability_version": "1.0.0",
        "inputs": {
            "request": {"root_seed": 12, "system_index": 0, "settings": {}},
        },
    }
    plan = pee.plan(request)
    assert plan.execution_allowed is False
    assert plan.blocked_reason
    with pytest.raises(EnrichmentBlockedError):
        pee.enrich(request)


def test_trusted_approval_key_requires_root_owned_non_writable_file(tmp_path, monkeypatch):
    import base64
    import os
    import stat
    from types import SimpleNamespace
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from genosx_core import executor as executor_module

    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes_raw()
    key_file = tmp_path / "ev02-approval.pub"
    key_file.write_text(base64.b64encode(public_key).decode("ascii"), encoding="ascii")
    key_file.chmod(0o644)
    monkeypatch.setattr(executor_module, "DEFAULT_EV02_APPROVAL_PUBLIC_KEY_FILE", key_file)
    # A caller-supplied raw-key value must be ignored.
    monkeypatch.setenv(
        "GENOSX_EV02_APPROVAL_PUBLIC_KEY",
        base64.b64encode(Ed25519PrivateKey.generate().public_key().public_bytes_raw()).decode("ascii"),
    )
    # Caller environment values cannot select or replace the deployment trust root.
    monkeypatch.setenv(
        "GENOSX_EV02_APPROVAL_PUBLIC_KEY_FILE",
        str(tmp_path / "attacker-controlled-key.pub"),
    )
    real_fstat = os.fstat
    def fake_stat_result(mode, uid):
        return os.stat_result((mode, 123, 1, 1, uid, 0, 44, 0, 0, 0))
    monkeypatch.setattr(
        executor_module.os,
        "fstat",
        lambda fd: fake_stat_result(stat.S_IFREG | 0o644, 0),
    )
    monkeypatch.setattr(
        executor_module.Path,
        "stat",
        lambda self, *args, **kwargs: fake_stat_result(stat.S_IFDIR | 0o755, 0),
    )
    assert executor_module.load_trusted_approval_public_key() == public_key

    monkeypatch.setattr(
        executor_module.os,
        "fstat",
        lambda fd: fake_stat_result(stat.S_IFREG | 0o664, 0),
    )
    with pytest.raises(CapabilityExecutionError, match="not be group/world writable"):
        executor_module.load_trusted_approval_public_key()

    monkeypatch.setattr(
        executor_module.os,
        "fstat",
        lambda fd: fake_stat_result(stat.S_IFREG | 0o644, os.geteuid() + 1),
    )
    with pytest.raises(CapabilityExecutionError, match="owned by root"):
        executor_module.load_trusted_approval_public_key()

    monkeypatch.setattr(
        executor_module.Path,
        "stat",
        lambda self, *args, **kwargs: fake_stat_result(stat.S_IFDIR | 0o777, 0),
    )
    with pytest.raises(CapabilityExecutionError, match="parent .* group/world writable"):
        executor_module.load_trusted_approval_public_key()

    repository = tmp_path / "repo"
    repository.mkdir()
    repository_key = repository / "ev02-approval.pub"
    repository_key.write_text(
        base64.b64encode(public_key).decode("ascii"), encoding="ascii"
    )
    monkeypatch.setattr(executor_module, "DEFAULT_EV02_APPROVAL_PUBLIC_KEY_FILE", repository_key)
    monkeypatch.setattr(
        executor_module.Path,
        "stat",
        lambda self, *args, **kwargs: SimpleNamespace(
            st_mode=stat.S_IFDIR | 0o755, st_uid=0
        ),
    )
    with pytest.raises(CapabilityExecutionError, match="outside the GenosX repository"):
        executor_module.load_trusted_approval_public_key(repo_root=repository)
    monkeypatch.setattr(executor_module.os, "fstat", real_fstat)


def test_repository_identity_comes_from_executing_checkout_not_caller_or_git_env(tmp_path, monkeypatch):
    import subprocess
    from pathlib import Path
    from genosx_core import executor as executor_module

    repository = Path(__file__).resolve().parents[2]
    actual_head = subprocess.run(
        ["/usr/bin/git", "rev-parse", "HEAD"],
        cwd=repository, text=True, capture_output=True, check=True,
    ).stdout.strip()

    alternate = tmp_path / "alternate-repository"
    alternate.mkdir()
    subprocess.run(["/usr/bin/git", "init", str(alternate)], text=True,
                   capture_output=True, check=True)
    subprocess.run(["/usr/bin/git", "-C", str(alternate), "config", "user.name", "Test"],
                   text=True, capture_output=True, check=True)
    subprocess.run(["/usr/bin/git", "-C", str(alternate), "config", "user.email", "test@example.invalid"],
                   text=True, capture_output=True, check=True)
    subprocess.run(["/usr/bin/git", "-C", str(alternate), "commit", "--allow-empty", "-m", "unreviewed"],
                   text=True, capture_output=True, check=True)
    alternate_head = subprocess.run(
        ["/usr/bin/git", "-C", str(alternate), "rev-parse", "HEAD"],
        text=True, capture_output=True, check=True,
    ).stdout.strip()
    assert alternate_head != actual_head

    monkeypatch.setenv("GIT_DIR", str(alternate / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(alternate))
    observed_head, changes = executor_module.get_repository_state()
    assert observed_head == actual_head
    assert changes == ""

    with pytest.raises(CapabilityExecutionError, match="does not match the checkout"):
        executor_module.get_repository_state(alternate)
