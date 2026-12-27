from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest

from module1_world_engine.planetary_history import build_downstream_environment_handoff


ROOT = Path(__file__).resolve().parents[3]
SCHEMA_DIR = ROOT / "modules" / "1_worlds" / "schemas"


def test_module1_to_module2_contract_is_emitted_and_schema_valid(six_world_outputs):
    schema = json.loads((SCHEMA_DIR / "module1_to_module2_input.schema.json").read_text())
    for output in six_world_outputs.values():
        contract = json.loads((output / "module1_to_module2_input.json").read_text())
        jsonschema.validate(contract, schema)
        assert contract["life_presence"] == "NOT_ASSERTED"
        assert contract["world_viability_semantics"] == "environmental_eligibility_only"


def test_module1_to_module3a_environment_handoff_matches_versioned_schema(tmp_path):
    config = {
        "world_id": "schema_test_world", "planet_age_myr": 20.0,
        "planet": {"mass_earth": 1.0, "radius_earth": 1.0, "orbital_au": 1.0},
        "star": {"mass_solar": 1.0, "luminosity_solar": 1.0},
    }
    physics = {"gravity_g": 1.0}
    state_template = {
        "surface_temperature_K": 288.0, "surface_pressure_atm": 1.0,
        "mantle_temperature_K": 1800.0, "tectonic_activity": 0.5,
        "magnetic_field_strength": 0.6, "solvent_coverage": 0.4,
        "redox_score": 0.3,
    }
    history = {
        "schema_version": "1.0", "model": "test_reduced_order",
        "planet_age_myr": 20.0, "root_subseed": 123, "module0_schema_versions": {},
        "environment_field_quality": {"surface_temperature_K": "constant_proxy"},
        "thermal_states": [
            dict(state_template, age_myr=20.0),
            dict(state_template, age_myr=0.0),
        ],
        "impact_events": [], "geological_boundaries": [],
    }
    handoff = build_downstream_environment_handoff(
        config=config, physics=physics, history=history,
        output_path=tmp_path / "module1_environment_handoff.json",
    )
    schema = json.loads((SCHEMA_DIR / "module1_environment_handoff.schema.json").read_text())
    jsonschema.validate(handoff, schema)
    assert handoff["schema_version"] == "1.2"
    assert handoff["handoff_type"] == "module1_to_module3a_environment"
    assert handoff["evolution_inputs"]["life_presence"] == "not_asserted"
    assert handoff["world_character_artifact_ref"] == "world_character.json"
    assert handoff["present_day_world_character"]["prior_epochs_backfilled"] is False
    assert handoff["biosphere_design_bias"] is None
    assert handoff["full_planetary_history"]["default_downstream_input"] is False


def test_module1_to_module3a_schema_rejects_life_assertion(tmp_path):
    config = {
        "world_id": "schema_test_world", "planet_age_myr": 20.0,
        "planet": {"mass_earth": 1.0, "radius_earth": 1.0, "orbital_au": 1.0},
        "star": {"mass_solar": 1.0, "luminosity_solar": 1.0},
    }
    state = {
        "age_myr": 20.0, "surface_temperature_K": 288.0,
        "surface_pressure_atm": 1.0, "mantle_temperature_K": 1800.0,
        "tectonic_activity": 0.5, "magnetic_field_strength": 0.6,
        "solvent_coverage": 0.4, "redox_score": 0.3,
    }
    history = {
        "schema_version": "1.0", "model": "test", "planet_age_myr": 20.0, "root_subseed": 1,
        "module0_schema_versions": {}, "environment_field_quality": {},
        "thermal_states": [state], "impact_events": [], "geological_boundaries": [],
    }
    handoff = build_downstream_environment_handoff(
        config=config, physics={"gravity_g": 1.0}, history=history,
        output_path=tmp_path / "handoff.json",
    )
    handoff["evolution_inputs"]["life_presence"] = "present"
    schema = json.loads((SCHEMA_DIR / "module1_environment_handoff.schema.json").read_text())
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(handoff, schema)
