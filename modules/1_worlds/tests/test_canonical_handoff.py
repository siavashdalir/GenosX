from __future__ import annotations

import json
import hashlib
from types import SimpleNamespace

import pytest
import jsonschema
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from genosx_core.sar import SQLiteArtifactRegistrar
from module1_world_engine import life_enabled_handoff, system_runner


class _TestDeploymentSAR(SQLiteArtifactRegistrar):
    @property
    def deployment_trust_anchor_verified(self):
        # Explicit test-only trust root; production uses /etc/genosx keys.
        return True


@pytest.fixture(autouse=True)
def allow_test_runner_without_production_approval(monkeypatch, tmp_path):
    """These tests exercise runner behavior behind a controlled test trust root."""
    test_review = {
        "reviewer": "claude", "decision": "production_ready",
        "reviewed_commit_sha": "a" * 40,
        "review_reference": "test-only runner fixture",
        "reviewed_at": "2026-12-28T00:00:00Z",
        "signature_algorithm": "ed25519", "signature": "A" * 88,
        "public_key_sha256": "b" * 64,
        "running_commit_sha": "a" * 40,
        "working_tree_clean": True, "signature_verified": True,
    }
    monkeypatch.setattr(
        system_runner,
        "verify_production_readiness_approval",
        lambda approval, expected_commit_sha=None: dict(test_review),
    )
    registrar = _TestDeploymentSAR(
        tmp_path.parent / f"{tmp_path.name}-test-runner-sar.sqlite3",
        signing_private_key=Ed25519PrivateKey.from_private_bytes(bytes(range(32))),
        require_signatures=True,
    )
    original_generate_systems = system_runner.generate_systems

    def run_with_test_sar(*args, **kwargs):
        kwargs.setdefault("artifact_registrar", registrar)
        kwargs.setdefault("artifact_request_id", "test-system-runner-request")
        kwargs.setdefault("artifact_capability_id", "module1.systems.generate")
        kwargs.setdefault("artifact_capability_version", "1.0.0")
        kwargs.setdefault("artifact_provenance", {
            "request_id": "test-system-runner-request",
            "capability_id": "module1.systems.generate",
            "capability_version": "1.0.0",
            "owner": "module1",
            "input_sha256": "c" * 64,
            "production_review": dict(test_review),
        })
        return original_generate_systems(*args, **kwargs)

    monkeypatch.setattr(system_runner, "generate_systems", run_with_test_sar)


def _canonical_map():
    return {
        "boron_nitrogen": {"system_id": "system_0001", "planet_id": "planet_alpha"},
        "cryogenic_silane": {"system_id": "system_0002", "planet_id": "planet_beta"},
        "earth_prime": {"system_id": "system_0003", "planet_id": "planet_gamma"},
        "nyx_sterile": {"system_id": "system_0004", "planet_id": "planet_delta"},
        "siloxane_dense": {"system_id": "system_0005", "planet_id": "planet_epsilon"},
        "sulfur_chain": {"system_id": "system_0006", "planet_id": "planet_zeta"},
    }


def _manifest(viability="VIABLE_LIFE"):
    return {
        "canonical_system_map": _canonical_map(),
        "systems": [{
            "system_id": "system_0001",
            "status": "completed",
            "planets": [{
                "planet_id": "planet_alpha", "status": "completed",
                "world_viability": viability, "final_iteration_landscape_status": "passed",
                "output": "system_0001/planet_alpha",
                "planetary_history_archive": "system_0001/planet_alpha/planetary_evolution.json",
                "environment_handoff": "system_0001/planet_alpha/module1_environment_handoff.json",
            }],
        }],
    }


def test_canonical_handoff_requires_explicit_exact_mapping():
    with pytest.raises(ValueError, match="exactly the six canonical world IDs"):
        life_enabled_handoff.build_life_enabled_handoff(
            {"systems": []}, required_world_ids=["boron_nitrogen"]
        )
    with pytest.raises(ValueError, match="non-canonical IDs"):
        life_enabled_handoff.build_life_enabled_handoff(
            _manifest(), required_world_ids=["boron_nitrogen", "unknown_world"]
        )


def test_canonical_handoff_rejects_sterile_or_incomplete_worlds():
    with pytest.raises(ValueError, match="not environmentally eligible"):
        life_enabled_handoff.build_life_enabled_handoff(
            _manifest("STERILE_WORLD"), required_world_ids=["boron_nitrogen"]
        )
    broken = _manifest()
    broken["systems"][0]["status"] = "completed_with_errors"
    with pytest.raises(ValueError, match="missing or incomplete"):
        life_enabled_handoff.build_life_enabled_handoff(
            broken, required_world_ids=["boron_nitrogen"]
        )


def test_canonical_handoff_uses_relative_references_and_never_asserts_life():
    result = life_enabled_handoff.build_life_enabled_handoff(
        _manifest(), required_world_ids=["boron_nitrogen"]
    )
    planet = result["systems"][0]["planets"][0]
    assert result["canonical_world_registry_count"] == 6
    assert result["selected_world_count"] == 1
    assert planet["canonical_world_id"] == "boron_nitrogen"
    assert result["handoff_type"] == "canonical_environment_eligible_worlds"
    assert planet["life_presence"] == "NOT_ASSERTED"
    assert planet["environment_handoff"].endswith("module1_environment_handoff.json")
    assert not planet["output"].startswith("/")
    broken = _manifest()
    broken["systems"][0]["planets"][0]["output"] = "/tmp/absolute"
    with pytest.raises(ValueError, match="safe path"):
        life_enabled_handoff.build_life_enabled_handoff(
            broken, required_world_ids=["boron_nitrogen"]
        )


class _FakeSystem:
    system_id = "system_0001"
    planets = ()
    def to_dict(self):
        return {"system_id": self.system_id, "planets": []}


def _snapshot():
    return SimpleNamespace(**{
        f"s0{letter}": SimpleNamespace(schema_version=f"0{letter.upper()}.1.0")
        for letter in "abcdef"
    })


def test_system_runner_blocks_world_generation_when_formation_audit_is_incomplete(tmp_path, monkeypatch):
    monkeypatch.setattr(system_runner, "generate_system_population", lambda **kwargs: [_FakeSystem()])
    monkeypatch.setattr(system_runner, "audit_system", lambda system, **kwargs: {
        "system_id": system.system_id, "embryo_mass_ledger_complete": False,
        "production_eligible": False, "resolution_cap_reported": True,
    })
    called = []
    monkeypatch.setattr(system_runner, "generate_world", lambda *a, **k: called.append(True))
    result = system_runner.generate_systems(
        {"seed": 5, "systems": 1, "formation": {}}, tmp_path,
        module0_data_dir=tmp_path, snapshot=_snapshot(),
    )
    assert called == []
    assert result["status"] == "completed_with_errors"
    assert result["systems"][0]["status"] == "failed_formation_audit"
    assert result["systems"][0]["formation_audit"]["resolution_cap_reported"] is True
    assert result["artifact_integrity"]["scheme"] == "ed25519_signed_sar_generation_manifest"
    listed = result["systems"][0]["artifact_files"]
    assert any(item["path"].endswith("/system.json") for item in listed)
    for item in listed:
        target = tmp_path / item["path"]
        assert target.is_file()
        assert target.stat().st_size == item["size_bytes"]
        assert hashlib.sha256(target.read_bytes()).hexdigest() == item["sha256"]
    schema_path = Path(__file__).resolve().parents[1] / "schemas" / "generation_manifest.schema.json"
    jsonschema.validate(
        result, json.loads(schema_path.read_text(encoding="utf-8"))
    )


class _FakePlanet:
    planet_id = "planet_001"


class _OnePlanetSystem(_FakeSystem):
    planets = (_FakePlanet(),)
    def to_dict(self):
        return {"system_id": self.system_id, "planets": [{"planet_id": "planet_001"}]}


def test_system_runner_records_planet_failure_without_false_completed_status(tmp_path, monkeypatch):
    monkeypatch.setattr(system_runner, "generate_system_population", lambda **kwargs: [_OnePlanetSystem()])
    monkeypatch.setattr(system_runner, "audit_system", lambda system, **kwargs: {
        "system_id": system.system_id, "embryo_mass_ledger_complete": True,
        "production_eligible": True, "resolution_cap_reported": False,
    })
    monkeypatch.setattr(system_runner, "build_planet_config", lambda **kwargs: {})
    monkeypatch.setattr(system_runner, "generate_world", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("synthetic failure")))
    result = system_runner.generate_systems(
        {"seed": 5, "systems": 1, "formation": {}}, tmp_path,
        module0_data_dir=tmp_path, snapshot=_snapshot(),
    )
    assert result["status"] == "completed_with_errors"
    assert result["failed_planet_count"] == 1
    assert result["systems"][0]["planets"][0]["status"] == "failed"
    on_disk = json.loads((tmp_path / "generation_manifest.json").read_text())
    assert on_disk["status"] == "completed_with_errors"


def test_system_runner_records_planet_config_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(system_runner, "generate_system_population", lambda **kwargs: [_OnePlanetSystem()])
    monkeypatch.setattr(system_runner, "audit_system", lambda system, **kwargs: {
        "system_id": system.system_id, "embryo_mass_ledger_complete": True,
        "production_eligible": True, "resolution_cap_reported": False,
    })
    monkeypatch.setattr(system_runner, "build_planet_config", lambda **kwargs: (_ for _ in ()).throw(ValueError("bad config")))
    result = system_runner.generate_systems(
        {"seed": 5, "systems": 1, "formation": {}}, tmp_path,
        module0_data_dir=tmp_path, snapshot=_snapshot(),
    )
    assert result["status"] == "completed_with_errors"
    planet = result["systems"][0]["planets"][0]
    assert planet["status"] == "failed"
    assert planet["error_type"] == "ValueError"
    assert planet["error"] == "bad config"


def test_system_runner_records_audit_exception_and_blocks_world_generation(tmp_path, monkeypatch):
    monkeypatch.setattr(system_runner, "generate_system_population", lambda **kwargs: [_OnePlanetSystem()])
    monkeypatch.setattr(system_runner, "audit_system", lambda system, **kwargs: (_ for _ in ()).throw(ValueError("bad ledger")))
    called = []
    monkeypatch.setattr(system_runner, "generate_world", lambda *a, **k: called.append(True))
    result = system_runner.generate_systems(
        {"seed": 5, "systems": 1, "formation": {}}, tmp_path,
        module0_data_dir=tmp_path, snapshot=_snapshot(),
    )
    assert called == []
    assert result["systems"][0]["status"] == "failed_formation_audit"
    assert result["systems"][0]["formation_audit"]["error"] == "bad ledger"



def test_canonical_handoff_rejects_incomplete_or_duplicate_six_world_mapping():
    incomplete = _manifest()
    incomplete["canonical_system_map"].pop("nyx_sterile")
    with pytest.raises(ValueError, match="exactly the six canonical world IDs"):
        life_enabled_handoff.build_life_enabled_handoff(
            incomplete, required_world_ids=["boron_nitrogen"]
        )
    duplicate = _manifest()
    duplicate["canonical_system_map"]["nyx_sterile"] = {
        "system_id": "system_0001", "planet_id": "planet_alpha"
    }
    with pytest.raises(ValueError, match="duplicate canonical system/planet mapping"):
        life_enabled_handoff.build_life_enabled_handoff(
            duplicate, required_world_ids=["boron_nitrogen"]
        )



def test_system_runner_rejects_incomplete_canonical_mapping_before_generation(tmp_path, monkeypatch):
    called = []
    monkeypatch.setattr(
        system_runner, "generate_system_population",
        lambda **kwargs: called.append(True),
    )
    with pytest.raises(ValueError, match="exactly the six canonical world IDs"):
        system_runner.generate_systems(
            {"seed": 1, "systems": 1, "formation": {},
             "canonical_system_map": {"earth_prime": {"system_id": "s", "planet_id": "p"}}},
            tmp_path, module0_data_dir=tmp_path, snapshot=_snapshot(),
        )
    assert called == []


def test_canonical_map_matches_versioned_six_world_schema():
    schema_path = Path(__file__).resolve().parents[1] / "schemas" / "canonical_system_map.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    jsonschema.validate(_canonical_map(), schema)
    incomplete = _canonical_map()
    incomplete.pop("nyx_sterile")
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(incomplete, schema)



def test_system_runner_canonical_mode_requires_explicit_complete_map_before_generation(tmp_path, monkeypatch):
    called = []
    monkeypatch.setattr(
        system_runner, "generate_system_population",
        lambda **kwargs: called.append(True),
    )
    with pytest.raises(ValueError, match="canonical_mode requires an explicit canonical_system_map"):
        system_runner.generate_systems(
            {"seed": 1, "systems": 6, "canonical_mode": True, "formation": {}},
            tmp_path, module0_data_dir=tmp_path, snapshot=_snapshot(),
        )
    with pytest.raises(ValueError, match="exactly the six canonical world IDs"):
        system_runner.generate_systems(
            {"seed": 1, "systems": 6, "canonical_mode": True,
             "canonical_system_map": {}, "formation": {}},
            tmp_path, module0_data_dir=tmp_path, snapshot=_snapshot(),
        )
    assert called == []


def test_system_runner_rejects_empty_mapping_and_non_integer_counts_before_generation(tmp_path, monkeypatch):
    called = []
    monkeypatch.setattr(
        system_runner, "generate_system_population",
        lambda **kwargs: called.append(True),
    )
    with pytest.raises(ValueError, match="exactly the six canonical world IDs"):
        system_runner.generate_systems(
            {"seed": 1, "systems": 1, "canonical_system_map": {}, "formation": {}},
            tmp_path, module0_data_dir=tmp_path, snapshot=_snapshot(),
        )
    for invalid_count in (True, 1.5, 0, -1, "2"):
        with pytest.raises(ValueError, match="settings.systems must be a positive integer"):
            system_runner.generate_systems(
                {"seed": 1, "systems": invalid_count, "formation": {}},
                tmp_path, module0_data_dir=tmp_path, snapshot=_snapshot(),
            )
    assert called == []



def test_system_runner_rejects_canonical_mapping_to_absent_generated_planet_before_world_generation(tmp_path, monkeypatch):
    class _MappedSystem(_FakeSystem):
        planets = ()

    monkeypatch.setattr(system_runner, "generate_system_population", lambda **kwargs: [_MappedSystem()])
    called = []
    monkeypatch.setattr(system_runner, "generate_world", lambda *a, **k: called.append(True))
    with pytest.raises(ValueError, match="references planet .* missing or duplicated"):
        system_runner.generate_systems(
            {"seed": 5, "systems": 1, "formation": {},
             "canonical_system_map": _canonical_map()},
            tmp_path, module0_data_dir=tmp_path, snapshot=_snapshot(),
        )
    assert called == []
    assert not (tmp_path / "generation_manifest.json").exists()



def test_canonical_handoff_rejects_eligible_world_without_final_landscape_balance():
    broken = _manifest()
    broken["systems"][0]["planets"][0]["final_iteration_landscape_status"] = "needs_generation_review"
    with pytest.raises(ValueError, match="latest-iteration"):
        life_enabled_handoff.build_life_enabled_handoff(
            broken, required_world_ids=["boron_nitrogen"]
        )



def test_required_earth_analogue_fails_before_world_generation_when_population_has_no_candidate(tmp_path, monkeypatch):
    monkeypatch.setattr(system_runner, "generate_system_population", lambda **kwargs: [_FakeSystem()])
    monkeypatch.setattr(system_runner, "generate_planetary_system", lambda **kwargs: _FakeSystem())
    monkeypatch.setattr(system_runner, "audit_system", lambda system, **kwargs: {
        "system_id": system.system_id, "embryo_mass_ledger_complete": True,
        "production_eligible": True, "resolution_cap_reported": False,
    })
    called = []
    monkeypatch.setattr(system_runner, "generate_world", lambda *a, **k: called.append(True))

    with pytest.raises(ValueError, match="Earth-analogue world bias"):
        system_runner.generate_systems(
            {
                "seed": 5, "systems": 1, "formation": {},
                "world_generation_biases": {
                    "earth_analogue": {"enabled": True, "required": True, "max_target_attempts": 2},
                    "final_iteration_landscapes": {"enabled": True},
                },
            },
            tmp_path, module0_data_dir=tmp_path, snapshot=_snapshot(),
        )
    assert called == []
    assert not (tmp_path / "generation_manifest.json").exists()



def test_system_runner_resamples_world_seed_until_earth_and_landscape_requirements_pass(tmp_path, monkeypatch):
    class _EarthPlanet:
        planet_id = "planet_001"
        mass_earth = 1.0
        radius_earth = 1.0
        orbital_au = 1.0
        atm_pressure_atm = 1.0

    class _EarthSystem:
        system_id = "system_0001"
        star = {"mass_solar": 1.0, "luminosity_solar": 1.0}
        planets = (_EarthPlanet(),)

        def to_dict(self):
            return {
                "system_id": self.system_id,
                "star": self.star,
                "planets": [{"planet_id": planet.planet_id} for planet in self.planets],
            }

    monkeypatch.setattr(system_runner, "generate_system_population", lambda **kwargs: [_EarthSystem()])
    monkeypatch.setattr(system_runner, "audit_system", lambda system, **kwargs: {
        "system_id": system.system_id, "embryo_mass_ledger_complete": True,
        "production_eligible": True, "resolution_cap_reported": False,
    })
    monkeypatch.setattr(
        system_runner, "build_planet_config",
        lambda **kwargs: {"root_seed": 123, "provenance": {}, "world_profile": kwargs.get("world_profile")},
    )
    monkeypatch.setattr(
        system_runner.WorldGenerationConfig, "from_dict",
        classmethod(lambda cls, raw: raw),
    )
    monkeypatch.setattr(system_runner, "_physics", lambda cfg: {"gravity_g": 1.0})

    world_seeds = []

    def fake_generate_world(cfg, output_dir, **kwargs):
        from pathlib import Path
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        world_seeds.append(cfg["root_seed"])
        landscape_status = "needs_generation_review" if len(world_seeds) == 1 else "passed"
        (output_dir / "world_state.json").write_text(json.dumps({
            "final_iteration_landscape_assessment": {
                "status": landscape_status,
                "scope": "latest_generated_world_state_only",
                "applies_to_previous_eons": False,
            },
            "world_shape_spec": (
                {"hydrologic_coverage_fraction": 0.7} if len(world_seeds) > 1 else {}
            ),
            "biomes": (
                [
                    {
                        "vertical_layer": "SURFACE", "solvent_id": "H2O",
                        "solvent_depth_ratio": 0.5, "area_km2": 700.0,
                        "temp_mean_K": 290.0,
                    },
                    {
                        "vertical_layer": "SURFACE", "solvent_id": "",
                        "solvent_depth_ratio": 0.0, "area_km2": 300.0,
                        "temp_mean_K": 280.0,
                    },
                ] if len(world_seeds) > 1 else []
            ),
        }))
        (output_dir / "module1_manifest.json").write_text(json.dumps({"artifacts": {}}))
        return {"world_viability": "VIABLE_LIFE"}

    def fake_history(*, config, physics, snapshot, seed, output_path):
        output_path.write_text("{}")
        return {
            "schema_version": "1.0", "model": "test", "root_subseed": seed,
            "planet_age_myr": 100.0, "module0_schema_versions": {},
            "thermal_states": [], "impact_events": [], "geological_boundaries": [],
            "environment_field_quality": {},
        }

    def fake_handoff(*, config, physics, history, output_path, final_iteration_landscape_assessment, earth_analogue_environment_assessment):
        output_path.write_text("{}")
        return {"schema_version": "1.1", "geological_epochs": []}

    monkeypatch.setattr(system_runner, "generate_world", fake_generate_world)
    monkeypatch.setattr(system_runner, "build_planetary_history", fake_history)
    monkeypatch.setattr(system_runner, "build_downstream_environment_handoff", fake_handoff)

    manifest = system_runner.generate_systems(
        {
            "seed": 17, "systems": 1, "formation": {},
            "world_generation_biases": {
                "earth_analogue": {"enabled": True, "required": True},
                "final_iteration_landscapes": {"enabled": True, "max_attempts": 2},
            },
        },
        tmp_path, module0_data_dir=tmp_path, snapshot=_snapshot(),
    )

    planet = manifest["systems"][0]["planets"][0]
    assert manifest["status"] == "completed"
    assert len(world_seeds) == 2
    assert world_seeds[0] != world_seeds[1]
    assert planet["status"] == "completed"
    assert planet["final_iteration_landscape_status"] == "passed"
    assert planet["landscape_generation_attempt_count"] == 2
    assert planet["world_profile"] == "earth_analogue"
    assert planet["earth_analogue_surface_water_biome_count"] == 1
    assert planet["earth_analogue_surface_water_coverage_fraction"] == 0.7
    assert planet["earth_analogue_global_surface_mean_temperature_K"] == 287.0
    assert manifest["world_generation_biases"]["earth_analogue"]["status"] == "selected"
    assert manifest["world_generation_biases"]["earth_analogue"]["realization_status"] == "passed"
    assert len(planet["landscape_attempt_history"]) == 2
    assert planet["selected_world_seed"] == world_seeds[1]


def test_system_runner_rejects_in_checkout_output_before_population(tmp_path, monkeypatch):
    repository = Path(__file__).resolve().parents[3]
    called = []
    monkeypatch.setattr(
        system_runner, "generate_system_population",
        lambda **kwargs: called.append(kwargs) or [],
    )
    output = repository / "outputs" / "blocked-runner"
    with pytest.raises(ValueError, match="outside the GenosX source checkout"):
        system_runner.generate_systems(
            {"seed": 3, "systems": 1, "formation": {}},
            output,
            module0_data_dir=tmp_path,
            snapshot=_snapshot(),
        )
    assert called == []
    assert not output.exists()


def test_system_runner_requires_trusted_sar_before_creating_output(tmp_path):
    output = tmp_path / "unanchored-output"
    with pytest.raises(RuntimeError, match="persistent SAR registrar"):
        system_runner.generate_systems(
            {"seed": 5, "systems": 1, "formation": {}},
            output,
            module0_data_dir=tmp_path,
            snapshot=_snapshot(),
            artifact_registrar=None,
        )
    assert not output.exists()


def test_system_runner_rejects_nonempty_output_root_before_generation(tmp_path, monkeypatch):
    output = tmp_path / "existing-output"
    output.mkdir()
    (output / "unrelated.txt").write_text("preserve")
    called = []
    monkeypatch.setattr(
        system_runner, "generate_system_population",
        lambda **kwargs: called.append(True),
    )
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    registrar = _TestDeploymentSAR(
        tmp_path.parent / f"{tmp_path.name}-existing-test-sar.sqlite3",
        signing_private_key=Ed25519PrivateKey.from_private_bytes(bytes(range(32))),
        require_signatures=True,
    )
    with pytest.raises(FileExistsError, match="must be new or empty"):
        system_runner.generate_systems(
            {"seed": 5, "systems": 1, "formation": {}},
            output,
            module0_data_dir=tmp_path,
            snapshot=_snapshot(),
            artifact_registrar=registrar,
        )
    assert called == []
    assert (output / "unrelated.txt").read_text() == "preserve"


def test_generation_artifact_inventory_detects_file_tampering_and_unlisted_additions(tmp_path):
    from module1_world_engine.system_runner import verify_generation_artifact_inventory

    root = tmp_path / "bundle"
    system_dir = root / "system_0001"
    system_dir.mkdir(parents=True)
    artifact = system_dir / "system.json"
    artifact.write_text('{"status":"completed"}', encoding="utf-8")
    payload = artifact.read_bytes()
    manifest = {
        "artifact_integrity": {
            "scheme": "ed25519_signed_sar_generation_manifest",
            "system_output_file_count": 1,
        },
        "systems": [{
            "system_id": "system_0001",
            "output": "system_0001",
            "artifact_files": [{
                "path": "system_0001/system.json",
                "size_bytes": len(payload),
                "sha256": hashlib.sha256(payload).hexdigest(),
            }],
        }],
    }
    verified = verify_generation_artifact_inventory(manifest, root)
    assert verified == {
        "status": "verified", "verified_file_count": 1,
        "system_count": 1, "inventory_root": ".",
    }

    artifact.write_text('{"status":"tampered"}', encoding="utf-8")
    with pytest.raises(ValueError, match="artifact (size|SHA-256) mismatch"):
        verify_generation_artifact_inventory(manifest, root)

    artifact.write_bytes(payload)
    (system_dir / "unlisted.txt").write_text("unexpected", encoding="utf-8")
    with pytest.raises(ValueError, match="inventory does not cover disk contents"):
        verify_generation_artifact_inventory(manifest, root)


def test_generation_artifact_inventory_rejects_traversal_and_missing_files(tmp_path):
    from module1_world_engine.system_runner import verify_generation_artifact_inventory

    root = tmp_path / "bundle"
    system_dir = root / "system_0001"
    system_dir.mkdir(parents=True)
    artifact = system_dir / "system.json"
    artifact.write_text("{}", encoding="utf-8")
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    base = {
        "artifact_integrity": {
            "scheme": "ed25519_signed_sar_generation_manifest",
            "system_output_file_count": 1,
        },
        "systems": [{
            "system_id": "system_0001",
            "output": "system_0001",
            "artifact_files": [{
                "path": "system_0001/system.json",
                "size_bytes": artifact.stat().st_size,
                "sha256": digest,
            }],
        }],
    }
    traversal = json.loads(json.dumps(base))
    traversal["systems"][0]["artifact_files"][0]["path"] = "../outside.json"
    with pytest.raises(ValueError, match="unsafe artifact path"):
        verify_generation_artifact_inventory(traversal, root)

    artifact.unlink()
    with pytest.raises(FileNotFoundError):
        verify_generation_artifact_inventory(base, root)
