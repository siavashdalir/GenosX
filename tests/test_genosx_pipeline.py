import json

from module1_world_engine.pipeline import ordered_modules as _ordered_modules


def test_pipeline_orders_numeric_and_suffixed_module_ids():
    assert _ordered_modules(["7", "3b", "1", "3a", "12", "2"]) == [
        "1", "2", "3a", "3b", "7", "12"
    ]


def test_pipeline_rejects_duplicate_module_ids():
    try:
        _ordered_modules(["1", "1"])
    except ValueError as exc:
        assert "duplicate" in str(exc).lower()
    else:
        raise AssertionError("duplicate module IDs must fail")


def test_pipeline_manifest_status_propagates_module_failures():
    from module1_world_engine.pipeline import pipeline_result_status

    assert pipeline_result_status({"1": {"status": "completed"}}) == "completed"
    assert pipeline_result_status({"1": {"status": "completed_with_errors"}}) == "completed_with_errors"
    assert pipeline_result_status({"1": {"status": "failed"}}) == "completed_with_errors"
    assert pipeline_result_status({"1": {"status": "completed"}, "2": {"status": "failed"}}) == "completed_with_errors"
    assert pipeline_result_status({"1": {"result": "legacy-no-status"}}) == "completed"


def test_population_preview_is_population_only_and_writes_deterministic_records(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from module1_world_engine import pipeline

    calls = []
    class _Planet:
        def to_dict(self):
            return {"planet_id": "system_0001_planet_01", "mass_earth": 1.2}

    class _System:
        system_id = "system_0001"
        seed = 123
        star = {"mass_solar": 1.0}
        disk = {"solid_mass_earth": 10.0}
        planets = (_Planet(),)

    def fake_population(*, count, root_seed, settings):
        calls.append((count, root_seed, settings))
        return [_System()]

    monkeypatch.setattr(pipeline, "generate_system_population", fake_population)
    output = tmp_path / "preview" / "population.json"
    settings = {"seed": 123, "systems": 1, "canonical_mode": True, "formation": {"test": True}}
    result = pipeline.run_population_preview(settings, output_path=output)

    assert result["preview_type"] == "system_population_only"
    assert result["production_generation"] is False
    assert "canonical_mapping_status" not in result
    assert result["generated_system_count"] == 1
    assert result["systems"][0]["planets"][0]["planet_id"] == "system_0001_planet_01"
    assert "environment_handoff" not in result["systems"][0]
    assert output.is_file()
    assert json.loads(output.read_text()) == result
    assert calls == [(1, 123, {"test": True})]


def test_population_preview_rejects_invalid_counts_before_generator(tmp_path, monkeypatch):
    from module1_world_engine import pipeline

    calls = []
    monkeypatch.setattr(
        pipeline, "generate_system_population",
        lambda **kwargs: calls.append(kwargs),
    )
    for count in (True, 0, -1, 1.5, "2"):
        try:
            pipeline.run_population_preview(
                {"seed": 1, "systems": count, "formation": {}},
                output_path=tmp_path / "preview.json",
            )
        except ValueError as exc:
            assert "systems" in str(exc).lower()
        else:
            raise AssertionError(f"invalid preview count accepted: {count!r}")
    assert calls == []



def test_default_generation_profile_is_independent_and_declares_world_biases():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    config = json.loads((root / "fixtures" / "generation" / "default.json").read_text())
    assert config["canonical_mode"] is False
    assert "canonical_system_map" not in config
    assert config["world_generation_biases"]["earth_analogue"]["enabled"] is True
    assert config["world_generation_biases"]["earth_analogue"]["required"] is True
    assert config["world_generation_biases"]["earth_analogue"]["max_target_attempts"] == 128
    assert config["world_generation_biases"]["earth_analogue"]["target_system_index"] == 0
    assert config["world_generation_biases"]["earth_analogue"]["environment_limits"]["surface_water_coverage_fraction"] == [0.45, 0.85]
    assert config["world_generation_biases"]["earth_analogue"]["environment_limits"]["global_surface_mean_temperature_K"] == [250, 315]
    assert config["world_generation_biases"]["final_iteration_landscapes"]["scope"] == "latest_generated_world_state_only"
    assert config["world_generation_biases"]["final_iteration_landscapes"]["max_attempts"] == 8


def test_generate_cli_returns_nonzero_for_partial_pipeline_result(tmp_path, monkeypatch):
    from module1_world_engine import pipeline

    config = tmp_path / "settings.json"
    config.write_text('{"seed": 1, "systems": 1, "formation": {}}', encoding="utf-8")
    monkeypatch.setattr(
        pipeline, "run_pipeline",
        lambda settings, config_path: {"status": "completed_with_errors"},
    )
    assert pipeline.main(["generate", "--config", str(config)]) == 1


def test_population_preview_enforces_bounded_test_profile(tmp_path):
    import pytest
    from module1_world_engine.pipeline import MAX_BOUNDED_PREVIEW_SYSTEMS, run_population_preview

    with pytest.raises(ValueError, match="bounded population preview"):
        run_population_preview(
            {"seed": 1, "systems": MAX_BOUNDED_PREVIEW_SYSTEMS + 1, "formation": {}},
            output_path=tmp_path / "too-large.json",
        )


def test_generate_pipeline_blocks_before_creating_outputs_without_approval(tmp_path, monkeypatch):
    from pathlib import Path
    import json
    from genosx_core.executor import CapabilityExecutionError
    from module1_world_engine import pipeline

    repository_root = Path(__file__).resolve().parents[1]
    config = tmp_path / "generation.json"
    output = tmp_path / "blocked-output"
    config.write_text(json.dumps({
        "repository_root": str(repository_root),
        "output_dir": str(output),
        "modules": ["1"],
        "seed": 7,
        "systems": 1,
        "formation": {},
    }), encoding="utf-8")

    def reject(*args, **kwargs):
        raise CapabilityExecutionError("test: approval absent")

    monkeypatch.setattr(pipeline, "verify_production_readiness_approval", reject)
    try:
        pipeline.run_pipeline(json.loads(config.read_text()), config_path=config)
    except CapabilityExecutionError as exc:
        assert "approval absent" in str(exc)
    else:
        raise AssertionError("production pipeline accepted missing approval")
    assert not output.exists()


def test_default_pipeline_outputs_resolve_outside_checkout(tmp_path, monkeypatch):
    from module1_world_engine.pipeline import (
        resolve_external_output_root, resolve_external_sar_path,
    )

    repository = tmp_path / "checkout"
    repository.mkdir()
    state_home = tmp_path / "state"
    monkeypatch.setenv("XDG_STATE_HOME", str(state_home))
    output = resolve_external_output_root(repository, "outputs")
    sar = resolve_external_sar_path(repository)
    assert output == (state_home / "genosx" / "outputs").resolve()
    assert sar == (state_home / "genosx" / "sar.sqlite3").resolve()
    assert repository not in output.parents
    assert repository not in sar.parents


def test_pipeline_rejects_output_and_sar_paths_inside_checkout(tmp_path, monkeypatch):
    import pytest
    from module1_world_engine.pipeline import (
        resolve_external_output_root, resolve_external_sar_path,
    )

    repository = tmp_path / "checkout"
    repository.mkdir()
    with pytest.raises(ValueError, match="outside the GenosX source checkout"):
        resolve_external_output_root(repository, repository / "outputs")
    monkeypatch.setenv("GENOSX_SAR_PATH", str(repository / ".genosx" / "sar.sqlite3"))
    with pytest.raises(ValueError, match="outside the GenosX source checkout"):
        resolve_external_sar_path(repository)


def test_pipeline_rejects_runtime_configured_module_executor(tmp_path):
    import pytest
    from pathlib import Path
    from module1_world_engine.pipeline import run_pipeline

    repository_root = Path(__file__).resolve().parents[1]
    config = tmp_path / "unsafe-modules.json"
    settings = {
        "repository_root": str(repository_root),
        "modules": ["2"],
        "module_executors": {"2": "os:system"},
    }
    config.write_text(json.dumps(settings), encoding="utf-8")
    with pytest.raises(ValueError, match="Runtime-configured module_executors are forbidden"):
        run_pipeline(settings, config_path=config)


def test_pipeline_rejects_unregistered_module_without_dynamic_executor(tmp_path):
    import pytest
    from pathlib import Path
    from module1_world_engine.pipeline import run_pipeline

    repository_root = Path(__file__).resolve().parents[1]
    config = tmp_path / "unregistered-module.json"
    settings = {"repository_root": str(repository_root), "modules": ["2"]}
    config.write_text(json.dumps(settings), encoding="utf-8")
    with pytest.raises(ValueError, match="not registered as approved static executors"):
        run_pipeline(settings, config_path=config)


def test_population_preview_rejects_output_inside_repository_before_generation(tmp_path, monkeypatch):
    import pytest
    from pathlib import Path
    from module1_world_engine import pipeline

    repository = Path(__file__).resolve().parents[1]
    output = repository / "outputs" / "forbidden-preview.json"
    called = []
    monkeypatch.setattr(
        pipeline, "generate_system_population",
        lambda **kwargs: called.append(kwargs),
    )
    with pytest.raises(ValueError, match="outside the GenosX source checkout"):
        pipeline.run_population_preview(
            {"seed": 1, "systems": 1, "formation": {}},
            output_path=output,
        )
    assert called == []
    assert not output.exists()
