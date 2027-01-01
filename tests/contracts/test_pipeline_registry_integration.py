from types import SimpleNamespace

def test_pipeline_bootstraps_and_dispatches_module1_through_registry(tmp_path, monkeypatch):
    from module1_world_engine import pipeline

    (tmp_path / "pyproject.toml").write_text("[project]\nname='test'\n")
    (tmp_path / "contracts").mkdir()
    (tmp_path / "contracts" / "registry.json").write_text("{}")
    calls = []
    snapshot = SimpleNamespace(**{
        f"s0{label.lower()}": SimpleNamespace(schema_version=f"0.{label}.1")
        for label in "ABCDEF"
    })

    class FakeRegistry:
        @classmethod
        def load(cls, path):
            assert path == tmp_path / "contracts" / "registry.json"
            return cls()

    class FakeExecutor:
        def __init__(self, registry):
            pass

        def execute(self, capability_id, inputs, *, context=None, version=None, **kwargs):
            calls.append((capability_id, inputs, context, version))
            assert capability_id == "module0.snapshot.load_live"
            return {"snapshot": snapshot}

    class FakeArtifactRegistrar:
        def __init__(self, database_path, *, require_signatures=False):
            self.database_path = database_path
            self.require_signatures = require_signatures

    class FakePEE:
        def __init__(self, registry, executor=None, artifact_registrar=None):
            pass

        def enrich(self, request):
            assert request["capability_id"] == "module1.systems.generate"
            assert request["inputs"]["module0_snapshot"] is snapshot
            assert request["inputs"]["generation_request"]["seed"] == 17
            assert request["context"]["module0"] is snapshot
            assert "module0.snapshot.load_live" in request["dependency_results"]
            return {
                "outputs": {"generation_manifest": {"status": "completed", "system_count": 1}},
                "artifacts": {"generation_manifest": {"artifact_id": "a" * 64}},
                "provenance": {},
                "artifact_registry": "test",
                "dependency_graph": "test",
                "lineage": {"input_node_id": "input:test", "artifacts": {}},
            }

    monkeypatch.setattr(pipeline, "CapabilityRegistry", FakeRegistry)
    monkeypatch.setattr(pipeline, "CapabilityExecutor", FakeExecutor)
    monkeypatch.setattr(pipeline, "SQLiteArtifactRegistrar", FakeArtifactRegistrar)
    monkeypatch.setattr(pipeline, "ProgressiveEnrichmentEngine", FakePEE)
    monkeypatch.setattr(
        pipeline, "verify_production_readiness_approval",
        lambda approval, expected_commit_sha=None, repo_root=None: {
            "reviewer": "claude", "decision": "production_ready",
            "reviewed_commit_sha": "a" * 40,
            "review_reference": "test-only pipeline fixture",
            "reviewed_at": "2026-12-28T00:00:00Z",
            "signature_algorithm": "ed25519", "signature": "A" * 88,
            "public_key_sha256": "b" * 64,
            "running_commit_sha": "a" * 40,
            "working_tree_clean": True, "signature_verified": True,
        },
    )
    settings = {
        "repository_root": str(tmp_path),
        "module0_data_dir": "data",
        "output_dir": "outputs",
        "seed": 17,
        "systems": 1,
        "formation": {},
        "modules": ["1"],
    }
    config = tmp_path / "generation.json"
    config.write_text("{}")
    result = pipeline.run_pipeline(settings, config_path=config)

    assert [call[0] for call in calls] == ["module0.snapshot.load_live"]
    assert result["module_results"]["1"]["system_count"] == 1
    assert result["enrichment_receipts"]["1"]["artifact_registry"] == "test"
    assert result["executed_modules"] == ["0", "1"]
