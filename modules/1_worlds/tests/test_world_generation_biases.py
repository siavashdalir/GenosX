from __future__ import annotations

import json
import pytest
import numpy as np
from pathlib import Path
from types import SimpleNamespace

import jsonschema

from module1_world_engine.life_enabled_handoff import build_environment_eligible_handoff
from module1_world_engine.planet_config_builder import (
    build_planet_config,
    earth_familiarity_score,
    select_earth_familiar_planet,
)
from module1_world_engine.serialization import _world_character_inventory
from module1_world_engine.system_generation import generate_system_population


def _default_settings():
    root = Path(__file__).resolve().parents[3]
    return json.loads((root / "fixtures/generation/default.json").read_text(encoding="utf-8"))


def test_default_population_generates_a_deterministic_earth_familiar_candidate():
    settings = _default_settings()
    formation = dict(settings["formation"])
    formation["population"] = dict(formation.get("population", {}))
    target = settings["world_generation_biases"]["earth_familiar_world"]
    formation["population"]["earth_familiar_target"] = target
    first = generate_system_population(count=6, root_seed=12345, settings=formation)
    second = generate_system_population(count=6, root_seed=12345, settings=formation)

    selected = select_earth_familiar_planet(first, target)
    selected_again = select_earth_familiar_planet(second, target)

    assert selected is not None
    target_system = next(system for system in first if system.system_id == "system_0001")
    diagnostic = {
        "selection": selected,
        "planets": [
            {
                "planet_id": p.planet_id,
                "mass_earth": p.mass_earth,
                "radius_earth": p.radius_earth,
                "orbital_au": p.orbital_au,
                "insolation_earth": target_system.star["luminosity_solar"] / (p.orbital_au ** 2),
            }
            for p in target_system.planets
        ],
        "trap_events": [
            event for event in target_system.formation_events
            if "EARTH_FAMILIAR" in event.get("event_type", "")
        ],
    }
    assert selected["status"] == "selected", json.dumps(diagnostic, indent=2)
    assert selected["system_id"] == "system_0001"
    assert selected["metrics"]["insolation_earth"] >= target["insolation_min_earth"]
    assert selected["metrics"]["insolation_earth"] <= target["insolation_max_earth"]
    assert selected_again == selected
    target_system = next(system for system in first if system.system_id == "system_0001")
    event = next(
        event for event in target_system.formation_events
        if event.get("event_type") == "EARTH_FAMILIAR_CONDITIONAL_FORMATION_PRIOR"
    )
    assert event["solid_inventory_conserved"] is True
    sampling_event = next(
        event for event in target_system.formation_events
        if event.get("event_type") == "EARTH_FAMILIAR_CONDITIONAL_SAMPLING"
    )
    assert sampling_event["status"] == "TARGET_ENVELOPE_SATISFIED"
    assert sampling_event["attempt_count"] == len(sampling_event["attempts"])
    assert sampling_event["attempts"][-1]["target_envelope_satisfied"] is True


def test_production_runner_accepts_independent_generation_without_canonical_map(tmp_path, monkeypatch):
    from module1_world_engine import system_runner

    class _System:
        system_id = "generated_system_01"
        seed = 123
        planets = ()
        formation_events = ()

        def to_dict(self):
            return {
                "system_id": self.system_id, "seed": self.seed,
                "star": {"mass_solar": 1.0}, "disk": {"solid_mass_earth": 10.0},
                "planets": [], "formation_events": [],
            }

    snapshot = SimpleNamespace(
        s0a=SimpleNamespace(schema_version="0A.3.0"),
        s0b=SimpleNamespace(schema_version="0B.3.0"),
        s0c=SimpleNamespace(schema_version="0C.3.0"),
        s0d=SimpleNamespace(schema_version="0D.1.0"),
        s0e=SimpleNamespace(schema_version="0E.3.0"),
        s0f=SimpleNamespace(schema_version="0F.1.0"),
    )
    monkeypatch.setattr(system_runner, "generate_system_population", lambda **kwargs: [_System()])
    monkeypatch.setattr(system_runner, "audit_system", lambda system: {
        "system_id": system.system_id, "embryo_mass_ledger_complete": True,
        "resolution_cap_reported": False,
    })
    result = system_runner.generate_systems(
        {"systems": 1, "seed": 123, "formation": {}, "world_generation_biases": {}},
        tmp_path / "independent",
        module0_data_dir=tmp_path,
        snapshot=snapshot,
    )
    assert result["status"] == "completed"
    assert result["canonical_system_map"] == {}
    assert result["system_count"] == 1


def test_world_generation_resamples_until_present_day_region_gate_is_met(tmp_path, monkeypatch):
    from module1_world_engine import system_runner

    calls = []

    def fake_generate_world(config, output_dir, **kwargs):
        attempt = len(calls)
        calls.append((config["seed"], config["world_design_seed"]))
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "attempt.txt").write_text(str(attempt), encoding="utf-8")
        status = "unmet" if attempt == 0 else "met"
        return {
            "world_viability": "VIABLE_LIFE",
            "world_state": {
                "world_character": {
                    "design_bias_status": status,
                    "beautiful_regions": [{"scenic_score": 0.6}],
                    "terrifying_regions": [{"hazard_score": 0.7}],
                },
                "biomes": [],
            },
            "output_dir": output_dir,
        }

    monkeypatch.setattr(system_runner, "generate_world", fake_generate_world)
    cfg = {"seed": 1234, "provenance": {}}
    output = tmp_path / "system" / "planet"
    chosen_cfg, result, sampling = system_runner._generate_world_with_design_bias(
        cfg, output, snapshot=SimpleNamespace(), module0_data_dir=tmp_path,
        module0_archive_path=None,
        world_biases={"present_day_scenic_and_dangerous_regions": {"enabled": True, "max_attempts": 3}},
        is_earth_target=False, earth_target={},
    )
    assert len(calls) == 2
    assert calls[0][0] == calls[1][0] == 1234
    assert calls[0][1] != calls[1][1]
    assert sampling["status"] == "met"
    assert sampling["attempt_count"] == 2
    assert sampling["selected_attempt_index"] == 1
    assert chosen_cfg["seed"] == 1234
    assert chosen_cfg["world_design_seed"] == calls[1][1]
    assert result["output_dir"] == output
    assert (output / "attempt.txt").read_text(encoding="utf-8") == "1"
    assert not list(output.parent.glob(".planet.world_attempt_*"))


def test_earth_familiar_world_sampling_requires_stable_surface_water(tmp_path, monkeypatch):
    from module1_world_engine import system_runner

    calls = []

    def fake_generate_world(config, output_dir, **kwargs):
        attempt = len(calls)
        calls.append(config["seed"])
        output_dir.mkdir(parents=True, exist_ok=True)
        water_ratio = 0.05 if attempt == 0 else 0.25
        return {
            "world_viability": "VIABLE_LIFE",
            "world_state": {
                "world_character": {
                    "design_bias_status": "met",
                    "beautiful_regions": [{"scenic_score": 0.8}],
                    "terrifying_regions": [{"hazard_score": 0.6}],
                },
                "biomes": [{
                    "vertical_layer": "SURFACE",
                    "solvent_id": "H2O",
                    "solvent_depth_ratio": water_ratio,
                }],
            },
            "output_dir": output_dir,
        }

    monkeypatch.setattr(system_runner, "generate_world", fake_generate_world)
    cfg = {"seed": 5678, "provenance": {}}
    output = tmp_path / "system" / "earth_target"
    chosen_cfg, result, sampling = system_runner._generate_world_with_design_bias(
        cfg, output, snapshot=SimpleNamespace(), module0_data_dir=tmp_path,
        module0_archive_path=None,
        world_biases={"present_day_scenic_and_dangerous_regions": {"enabled": True, "max_attempts": 3}},
        is_earth_target=True, earth_target={"minimum_water_depth_ratio": 0.10},
    )
    assert len(calls) == 2
    assert sampling["status"] == "met"
    assert sampling["selected_attempt_index"] == 1
    assert result["world_state"]["biomes"][0]["solvent_depth_ratio"] == 0.25


def test_earth_familiarity_score_rejects_out_of_envelope_planet():
    planet = SimpleNamespace(mass_earth=4.0, radius_earth=1.6, orbital_au=1.0)
    system = SimpleNamespace(star={"mass_solar": 1.0, "luminosity_solar": 1.0, "age_myr": 5000.0})
    score = earth_familiarity_score(planet, system)
    assert score["eligible"] is False
    assert 0.0 < score["score"] < 1.0


def test_earth_familiar_profile_is_a_downstream_biosphere_brief_not_life_assertion():
    element = SimpleNamespace(
        cosmic_abundance=1.0,
        role_flags="SOLVENT_CANDIDATE",
        chemical_class="POLAR_SOLVENT",
    )
    snapshot = SimpleNamespace(s0a=SimpleNamespace(elements={"H2O": element}))
    planet = SimpleNamespace(
        planet_id="p1", mass_earth=1.0, radius_earth=1.0, orbital_au=1.0,
        core_heat_index=1.0, atm_pressure_atm=1.0, formation_mass_fraction=0.1,
        formation_stage="POST_DISK_GROWTH_AND_HILL_MERGER_SCREEN",
    )
    system = SimpleNamespace(
        system_id="s1", model="test",
        star={"mass_solar": 1.0, "luminosity_solar": 1.0, "age_myr": 5000.0, "metallicity_dex": 0.0},
        disk={"snow_line_au": 2.7, "lifetime_myr": 3.0, "solid_mass_earth": 50.0},
    )
    config = build_planet_config(
        planet=planet, system=system, root_seed=42, server_id="test",
        snapshot=snapshot, world_profile="earth_familiar",
    )
    assert config["require_life"] is True
    assert config["preferred_solvent_id"] == "H2O"
    assert config["world_generation_profile"] == "earth_familiar_bulk_environment"
    assert config["world_generation_profile_completeness"]["status"] == "partial_bulk_environmental_profile"
    assert config["biosphere_design_bias"]["activation_condition"] == "only_if_module1_environmentally_eligible"
    assert config["biosphere_design_bias"]["copy_earth_species_verbatim"] is False
    handoff_schema = json.loads(
        (Path(__file__).resolve().parents[1] / "schemas" / "module1_environment_handoff.schema.json").read_text(encoding="utf-8")
    )
    jsonschema.validate(
        config["biosphere_design_bias"],
        handoff_schema["properties"]["biosphere_design_bias"],
    )
    assert config["planet"]["atm_pressure_atm"] >= 0.8
    assert config["planet"]["atm_pressure_atm"] <= 1.2


def test_world_design_seed_changes_only_the_surface_grid_stream():
    from module1_world_engine._shared import WorldGenerationConfig, seed_tree
    from module1_world_engine.planetary import _physics
    from module1_world_engine.surface_grid import _grid

    element = SimpleNamespace(
        cosmic_abundance=1.0,
        role_flags="SOLVENT_CANDIDATE",
        chemical_class="POLAR_SOLVENT",
    )
    snapshot = SimpleNamespace(s0a=SimpleNamespace(elements={"H2O": element}))
    planet = SimpleNamespace(
        planet_id="p-grid", mass_earth=1.0, radius_earth=1.0, orbital_au=1.0,
        core_heat_index=1.0, atm_pressure_atm=1.0, formation_mass_fraction=0.1,
        formation_stage="POST_DISK_GROWTH_AND_HILL_MERGER_SCREEN",
    )
    system = SimpleNamespace(
        system_id="s-grid", model="test",
        star={"mass_solar": 1.0, "luminosity_solar": 1.0, "age_myr": 5000.0, "metallicity_dex": 0.0},
        disk={"snow_line_au": 2.7, "lifetime_myr": 3.0, "solid_mass_earth": 50.0},
    )
    base = build_planet_config(
        planet=planet, system=system, root_seed=99, server_id="test", snapshot=snapshot,
    )
    cfg_a = WorldGenerationConfig.from_dict({**base, "world_design_seed": 111})
    cfg_b = WorldGenerationConfig.from_dict({**base, "world_design_seed": 222})
    cfg_a_repeat = WorldGenerationConfig.from_dict({**base, "world_design_seed": 111})
    def _streams(cfg):
        streams = dict(seed_tree(cfg.seed, cfg.server_id, cfg.world_id)["streams"])
        design_streams = seed_tree(
            int(cfg.raw.get("world_design_seed", cfg.seed)), cfg.server_id, cfg.world_id
        )["streams"]
        streams["plates"] = design_streams["plates"]
        streams["relief"] = design_streams["relief"]
        return streams

    grid_a = _grid(cfg_a, _physics(cfg_a), _streams(cfg_a))
    grid_b = _grid(cfg_b, _physics(cfg_b), _streams(cfg_b))
    grid_a_repeat = _grid(cfg_a_repeat, _physics(cfg_a_repeat), _streams(cfg_a_repeat))
    assert cfg_a.seed == cfg_b.seed
    assert {
        key: value for key, value in _streams(cfg_a).items() if key not in {"plates", "relief"}
    } == {
        key: value for key, value in _streams(cfg_b).items() if key not in {"plates", "relief"}
    }
    assert np.array_equal(grid_a["elevation_m"], grid_a_repeat["elevation_m"])
    assert not np.array_equal(grid_a["elevation_m"], grid_b["elevation_m"])


def test_world_character_inventory_is_present_day_only_and_requires_both_classes():
    cfg = SimpleNamespace(raw={
        "world_generation_biases": {
            "present_day_scenic_and_dangerous_regions": {"enabled": True}
        }
    })
    biomes = [
        {
            "biome_id": "world::mountains", "vertical_layer": "SURFACE",
            "elevation_min_m": 0.0, "elevation_max_m": 9000.0,
            "solvent_depth_ratio": 0.6, "solvent_id": "H2O",
            "cloud_condensation_index": 0.7, "relief_archetype": "ALPINE_PEAK",
            "hazard_index": 0.5, "radiation_flux": 0.5,
            "temp_day_peak_K": 290.0, "temp_night_min_K": 270.0,
            "wind_shear": 0.2, "geothermal_flux": 0.2,
            "local_pressure_atm": 1.0, "lat_deg": 20.0, "lon_deg": 30.0,
        },
        {
            "biome_id": "world::volcanic", "vertical_layer": "SURFACE",
            "elevation_min_m": -100.0, "elevation_max_m": 1500.0,
            "solvent_depth_ratio": 0.0, "solvent_id": "",
            "cloud_condensation_index": 0.1, "relief_archetype": "MID_PLATEAU",
            "hazard_index": 0.8, "radiation_flux": 3.0,
            "temp_day_peak_K": 390.0, "temp_night_min_K": 250.0,
            "wind_shear": 0.8, "geothermal_flux": 0.9,
            "local_pressure_atm": 1.0, "lat_deg": -10.0, "lon_deg": 80.0,
        },
    ]
    timescale = {
        "abiotic_to_biotic_gate": True,
        "nodes": [{"node_id": "period_now", "level": "PERIOD", "is_current": True}],
    }
    result = _world_character_inventory(cfg, biomes, timescale)
    schema_path = Path(__file__).resolve().parents[1] / "schemas" / "world_character.schema.json"
    jsonschema.validate(result, json.loads(schema_path.read_text(encoding="utf-8")))
    assert result["design_bias_status"] == "met"
    assert result["scope"] == "present_day_current_state_only"
    assert result["current_period_id"] == "period_now"
    assert result["prior_epochs_backfilled"] is False
    assert result["beautiful_regions"][0]["biome_id"] == "world::mountains"
    assert result["terrifying_regions"][0]["biome_id"] == "world::volcanic"
    assert result["beautiful_regions"][0]["spatial_reference"]["grid_file"] == "world_geography_grid.npz"


def test_environment_eligible_handoff_rejects_missing_present_day_region_classes():
    manifest = {
        "systems": [{
            "system_id": "generated_system_01",
            "status": "completed_with_errors",
            "planets": [{
                "planet_id": "generated_planet_01",
                "status": "completed",
                "world_viability": "VIABLE_LIFE",
                "world_character_design_bias_status": "unmet",
                "output": "generated_system_01/generated_planet_01",
                "planetary_history_archive": "generated_system_01/generated_planet_01/planetary_evolution.json",
                "environment_handoff": "generated_system_01/generated_planet_01/module1_environment_handoff.json",
            }],
        }]
    }
    with pytest.raises(ValueError, match="does not satisfy the required present-day scenic/dangerous region gate"):
        build_environment_eligible_handoff(manifest)


def test_environment_eligible_handoff_does_not_require_historical_world_ids():
    manifest = {
        "systems": [{
            "system_id": "generated_system_01",
            "status": "completed",
            "planets": [{
                "planet_id": "generated_planet_01",
                "status": "completed",
                "world_viability": "VIABLE_LIFE",
                "world_character_design_bias_status": "met",
                "output": "generated_system_01/generated_planet_01",
                "planetary_history_archive": "generated_system_01/generated_planet_01/planetary_evolution.json",
                "environment_handoff": "generated_system_01/generated_planet_01/module1_environment_handoff.json",
            }],
        }]
    }
    result = build_environment_eligible_handoff(manifest)
    schema_path = Path(__file__).resolve().parents[1] / "schemas" / "environment_eligible_worlds_handoff.schema.json"
    jsonschema.validate(result, json.loads(schema_path.read_text(encoding="utf-8")))
    assert result["historical_reference_dependency"] is False
    assert result["contract"]["present_day_scenic_and_dangerous_region_gate_must_be_met"] is True
    assert result["selected_world_count"] == 1
    assert result["systems"][0]["planets"][0]["life_presence"] == "NOT_ASSERTED"
    assert result["systems"][0]["planets"][0]["world_character"].endswith("/world_character.json")
