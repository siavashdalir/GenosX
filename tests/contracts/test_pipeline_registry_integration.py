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

        def execute(self, capability_id, inputs, *, context=None, version=None):
            calls.append((capability_id, inputs, context, version))
            if capability_id == "module0.snapshot.load_live":
                return {"snapshot": snapshot}
            if capability_id == "module1.systems.generate":
                assert inputs["module0_snapshot"] is snapshot
                assert inputs["generation_request"]["seed"] == 17
                assert context["module0"] is snapshot
                return {"generation_manifest": {"status": "completed", "system_count": 1}}
            raise AssertionError(f"unexpected capability: {capability_id}")

    monkeypatch.setattr(pipeline, "CapabilityRegistry", FakeRegistry)
    monkeypatch.setattr(pipeline, "CapabilityExecutor", FakeExecutor)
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

    assert [call[0] for call in calls] == [
        "module0.snapshot.load_live",
        "module1.systems.generate",
    ]
    assert calls[1][3] == "1.0.0"
    assert result["module_results"]["1"]["system_count"] == 1
    assert result["executed_modules"] == ["0", "1"]
