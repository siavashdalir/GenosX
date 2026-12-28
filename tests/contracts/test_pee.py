from pathlib import Path
import pytest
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

def test_pee_plans_ev02_but_blocks_execution_without_claude_approval(engine):
    pee, _ = engine
    request = {
        "request_id": "pee-ev02-review-gate",
        "capability_id": "module1.ev02.formation_audit",
        "inputs": {"planetary_system": {
            "system_id": "system_0001", "seed": 1, "star": {},
            "disk": {"solid_mass_earth": 1.0}, "planets": [],
            "formation_events": [], "formation_model": "test",
        }},
    }
    plan = pee.plan(request)
    assert plan.execution_allowed is False
    assert "Claude" in plan.blocked_reason
    with pytest.raises(EnrichmentBlockedError):
        pee.enrich(request)

def test_executor_cannot_bypass_ev02_review_gate(engine):
    pee, _ = engine
    with pytest.raises(CapabilityExecutionError, match="Claude production-readiness approval"):
        pee.executor.execute("module1.ev02.formation_audit", {})

def test_ev02_approval_must_match_exact_reviewed_commit(engine):
    pee, _ = engine
    request = {
        "request_id": "pee-ev02-wrong-commit",
        "capability_id": "module1.ev02.formation_audit",
        "inputs": {"planetary_system": {
            "system_id": "system_0001", "seed": 1, "star": {},
            "disk": {"solid_mass_earth": 1.0}, "planets": [],
            "formation_events": [], "formation_model": "test",
        }},
        "approval": {
            "reviewer": "claude",
            "decision": "production_ready",
            "reviewed_commit_sha": "a" * 40,
            "review_reference": "Claude review",
            "reviewed_at": "2026-12-27T12:00:00Z",
        },
        "expected_commit_sha": "b" * 40,
    }
    plan = pee.plan(request)
    assert plan.execution_allowed is False
    with pytest.raises(EnrichmentBlockedError, match="different code commit"):
        pee.enrich(request)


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
    persistent_pee = ProgressiveEnrichmentEngine(pee.registry)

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
