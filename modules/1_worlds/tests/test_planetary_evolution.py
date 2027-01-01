from __future__ import annotations

import json
from pathlib import Path

import pytest

from module1_world_engine.impact_model import atmospheric_entry, earth_interval_prior, sample_impact_events
from module1_world_engine.thermal_evolution import evolve_thermal_history
from module1_world_engine.geological_history import GeologicalEvent, detect_geological_boundaries

DATA = Path(__file__).parents[2] / "0_registry" / "data" / "0b" / "planetary_science_priors.json"


def test_earth_impact_prior_interpolates_monotonically():
    priors = json.loads(DATA.read_text())
    small = earth_interval_prior(priors, 50.0)
    large = earth_interval_prior(priors, 1000.0)
    assert small is not None and large is not None
    assert large > small


def test_atmosphere_changes_entry_energy_deposition():
    thin, _, residual_thin = atmospheric_entry(50, 3000, 20000, 45, 0.01, 9.81, 1e6)
    thick, _, residual_thick = atmospheric_entry(50, 3000, 20000, 45, 10.0, 9.81, 1e6)
    assert thick > thin
    assert residual_thick < residual_thin


def test_thermal_history_is_deterministic_and_finite():
    args = dict(mass_kg=5.97e24, radius_m=6.37e6, age_myr=100,
                radiogenic_power_w=0.0, tidal_power_w=0.0, step_myr=10)
    first = evolve_thermal_history(**args)
    second = evolve_thermal_history(**args)
    assert first == second
    assert len(first) == 11
    assert all(100 <= x.mantle_temperature_K <= 6000 for x in first)


def test_geological_boundaries_require_state_or_event_evidence():
    events = [GeologicalEvent("e1", 100.0, "LARGE_IGNEOUS_PROVINCE", 0.95, 30.0, 0.9, {})]
    states = [
        {"age_myr": 120.0, "mantle_temperature_K": 1800, "surface_temperature_K": 300},
        {"age_myr": 90.0, "mantle_temperature_K": 1400, "surface_temperature_K": 360},
    ]
    boundaries = detect_geological_boundaries(events, states, minimum_persistence_myr=5)
    assert boundaries
    assert boundaries[0].rank in {"PERIOD", "ERA", "EON"}
    assert boundaries[0].contributing_event_ids == ("e1",)


def test_impact_history_is_bounded_deterministic_and_preserves_multiplicity():
    priors = json.loads(DATA.read_text())
    args = dict(priors=priors, seed=17, planet_age_myr=4500,
                radius_m=6.371e6, mass_kg=5.97e24, gravity_m_s2=9.81,
                surface_pressure_atm=1.0, max_events_per_bin=12)
    first = sample_impact_events(**args)
    second = sample_impact_events(**args)
    assert first == second
    assert len(first) <= 6 * 12
    assert all(event.multiplicity >= 1 for event in first)



def test_integrated_planetary_history_exports_provenance_and_time_order(tmp_path):
    from types import SimpleNamespace
    from module1_world_engine.planetary_history import build_planetary_history

    snapshot = SimpleNamespace(
        s0a=SimpleNamespace(schema_version="0A.3.0"),
        s0b=SimpleNamespace(schema_version="0B.3.0", planetary_priors={}),
        s0c=SimpleNamespace(schema_version="0C.3.0"),
        s0d=SimpleNamespace(schema_version="0D.1.0"),
        s0e=SimpleNamespace(schema_version="0E.3.0"),
        s0f=SimpleNamespace(schema_version="0F.1.0"),
    )
    output = tmp_path / "planetary_evolution.json"
    result = build_planetary_history(
        config={"planet_age_myr": 20.0, "planet": {}},
        physics={
            "mass_kg": 5.97e24, "radius_m": 6.37e6, "gravity_g": 1.0,
            "base_surface_pressure_atm": 1.0, "internal_heat_index": 1.0,
            "tidal_heating_index": 0.0, "equilibrium_temp_greenhouse_K": 288.0,
        },
        snapshot=snapshot, seed=99, output_path=output,
    )
    assert output.is_file()
    assert result["root_subseed"] == 99
    assert result["time_direction"].startswith("age_myr_before_present")
    thermal_states = result["thermal_states"]
    ages_bp = [row["age_myr"] for row in thermal_states]
    elapsed = [row["elapsed_myr_since_formation"] for row in thermal_states]
    assert ages_bp == sorted(ages_bp, reverse=True)
    assert elapsed == sorted(elapsed)
    assert all(
        abs(row["age_myr"] + row["elapsed_myr_since_formation"] - 20.0) < 1e-9
        for row in thermal_states
    )
    serialized = json.loads(output.read_text(encoding="utf-8"))
    assert serialized["thermal_states"] == thermal_states
    assert result["module0_schema_versions"]["0B"] == "0B.3.0"







def test_downstream_environment_handoff_is_compact_and_keeps_history_by_reference(tmp_path):
    from module1_world_engine.planetary_history import build_downstream_environment_handoff

    history = {
        "schema_version": "1.0",
        "model": "test_thermal_impact_chronology",
        "planet_age_myr": 20.0,
        "root_subseed": 123,
        "module0_schema_versions": {"0A": "0A.1", "0B": "0B.1"},
        "environment_field_quality": {
            "solvent_coverage": "placeholder_zero_not_simulated",
        },
        "thermal_states": [
            {"age_myr": 20.0, "mantle_temperature_K": 1800.0,
             "surface_temperature_K": 280.0, "surface_pressure_atm": 1.0,
             "solvent_coverage": 0.0, "redox_score": 0.0,
             "tectonic_activity": 0.8, "magnetic_field_strength": 0.7},
            {"age_myr": 10.0, "mantle_temperature_K": 1500.0,
             "surface_temperature_K": 290.0, "surface_pressure_atm": 0.9,
             "solvent_coverage": 0.0, "redox_score": 0.0,
             "tectonic_activity": 0.5, "magnetic_field_strength": 0.6},
            {"age_myr": 0.0, "mantle_temperature_K": 1200.0,
             "surface_temperature_K": 300.0, "surface_pressure_atm": 0.8,
             "solvent_coverage": 0.0, "redox_score": 0.0,
             "tectonic_activity": 0.2, "magnetic_field_strength": 0.4},
        ],
        "impact_events": [
            {"event_id": "impact_1", "age_myr": 12.0,
             "surface_energy_j": 1.0e18, "multiplicity": 4}
        ],
        "geological_boundaries": [{
            "age_myr": 10.0, "rank": 1, "transition_score": 0.7,
            "contributing_event_ids": ["impact_1"],
            "state_changes": ["thermal_regime_shift"]
        }],
    }
    output = tmp_path / "module1_environment_handoff.json"
    result = build_downstream_environment_handoff(
        config={
            "world_id": "planet_A",
            "planet": {"mass_earth": 1.0, "radius_earth": 1.0, "orbital_au": 1.0},
            "star": {"mass_solar": 1.0, "luminosity_solar": 1.0},
        },
        physics={"gravity_g": 1.0},
        history=history,
        output_path=output,
    )
    assert output.is_file()
    assert result["handoff_type"] == "module1_to_module3a_environment"
    assert result["planet_id"] == "planet_A"
    assert result["full_planetary_history"]["artifact"] == "planetary_evolution.json"
    assert len(result["geological_epochs"]) == 2
    assert result["geological_epochs"][0]["older_bound_age_myr"] == 20.0
    assert result["geological_epochs"][1]["younger_bound_age_myr"] == 0.0
    assert result["geological_epochs"][0]["impact_event_count"] == 1
    assert result["geological_epochs"][0]["impact_multiplicity_total"] == 4
    assert result["geological_epochs"][0]["impact_energy_total_j"] == 4.0e18
    assert result["geological_epochs"][0]["impact_event_ids"] == ["impact_1"]
    assert "thermal_states" not in result
    assert "impact_events" not in result
    assert result["evolution_inputs"]["life_presence"] == "not_asserted"
    assert result["environment_field_quality"]["solvent_coverage"] == "placeholder_zero_not_simulated"


def test_history_keeps_radiogenic_and_tidal_heat_sources_independent(tmp_path):
    from types import SimpleNamespace
    from module1_world_engine.planetary_history import build_planetary_history

    snapshot = SimpleNamespace(
        s0a=SimpleNamespace(schema_version="0A.3.0"),
        s0b=SimpleNamespace(schema_version="0B.3.0", planetary_priors={}),
        s0c=SimpleNamespace(schema_version="0C.3.0"),
        s0d=SimpleNamespace(schema_version="0D.1.0"),
        s0e=SimpleNamespace(schema_version="0E.3.0"),
        s0f=SimpleNamespace(schema_version="0F.1.0"),
    )
    common_physics = {
        "mass_kg": 5.9722e24, "radius_m": 6.371e6, "gravity_g": 1.0,
        "base_surface_pressure_atm": 1.0, "equilibrium_temp_greenhouse_K": 288.0,
    }

    def run(tidal_index: float, output_name: str):
        physics = {**common_physics, "tidal_heating_index": tidal_index}
        return build_planetary_history(
            config={"planet_age_myr": 0.0, "planet": {}},
            physics=physics, snapshot=snapshot, seed=7,
            output_path=tmp_path / output_name,
        )

    no_tides = run(0.0, "no_tides.json")
    with_tides = run(1.0, "with_tides.json")
    no_tides_state = no_tides["thermal_states"][0]
    with_tides_state = with_tides["thermal_states"][0]

    assert no_tides_state["radiogenic_power_w"] == pytest.approx(6.0e13)
    assert with_tides_state["radiogenic_power_w"] == pytest.approx(6.0e13)
    assert no_tides_state["tidal_power_w"] == pytest.approx(0.0)
    assert with_tides_state["tidal_power_w"] == pytest.approx(2.0e12)
    assert with_tides["thermal_model_inputs"]["radiogenic_power_source"] == (
        "provisional_mass_scaled_aggregate_prior"
    )
    assert with_tides["thermal_model_inputs"]["tidal_power_source"] == (
        "moon_derived_constant_power_proxy"
    )


def test_history_accepts_explicit_thermal_source_overrides(tmp_path):
    from types import SimpleNamespace
    from module1_world_engine.planetary_history import build_planetary_history

    snapshot = SimpleNamespace(
        s0a=SimpleNamespace(schema_version="0A.3.0"),
        s0b=SimpleNamespace(schema_version="0B.3.0", planetary_priors={}),
        s0c=SimpleNamespace(schema_version="0C.3.0"),
        s0d=SimpleNamespace(schema_version="0D.1.0"),
        s0e=SimpleNamespace(schema_version="0E.3.0"),
        s0f=SimpleNamespace(schema_version="0F.1.0"),
    )
    result = build_planetary_history(
        config={
            "planet_age_myr": 0.0,
            "planet": {},
            "thermal": {
                "radiogenic_power_w": 4.0e13,
                "radiogenic_half_life_myr": 2500.0,
                "tidal_power_w": 1.5e12,
                "initial_mantle_temperature_K": 2050.0,
                "initial_core_temperature_K": 4600.0,
                "core_radius_fraction": 0.60,
                "mantle_mass_fraction": 0.65,
            },
        },
        physics={
            "mass_kg": 5.9722e24, "radius_m": 6.371e6, "gravity_g": 1.0,
            "base_surface_pressure_atm": 1.0, "equilibrium_temp_greenhouse_K": 288.0,
            "tidal_heating_index": 0.0,
        },
        snapshot=snapshot, seed=8, output_path=tmp_path / "overrides.json",
    )
    state = result["thermal_states"][0]
    inputs = result["thermal_model_inputs"]
    assert state["radiogenic_power_w"] == pytest.approx(4.0e13)
    assert state["tidal_power_w"] == pytest.approx(1.5e12)
    assert state["mantle_temperature_K"] == pytest.approx(2050.0)
    assert state["core_temperature_K"] == pytest.approx(4600.0)
    assert inputs["radiogenic_power_source"] == "config.thermal.radiogenic_power_w"
    assert inputs["tidal_power_source"] == "config.thermal.tidal_power_w"
    assert inputs["core_radius_fraction"] == pytest.approx(0.60)



def test_actual_physics_builder_does_not_double_count_tidal_heat_in_radiogenic_source(tmp_path):
    from types import SimpleNamespace

    from module1_world_engine._shared import WorldGenerationConfig
    from module1_world_engine.planetary import _physics
    from module1_world_engine.planetary_history import build_planetary_history

    snapshot = SimpleNamespace(
        s0a=SimpleNamespace(schema_version="0A.3.0"),
        s0b=SimpleNamespace(schema_version="0B.3.0", planetary_priors={}),
        s0c=SimpleNamespace(schema_version="0C.3.0"),
        s0d=SimpleNamespace(schema_version="0D.1.0"),
        s0e=SimpleNamespace(schema_version="0E.3.0"),
        s0f=SimpleNamespace(schema_version="0F.1.0"),
    )
    base = {
        "star": {"mass_solar": 1.0, "luminosity_solar": 1.0, "uv_radiation": 1.0},
        "planet": {
            "mass_earth": 1.0, "radius_earth": 1.0, "orbital_au": 1.0,
            "atm_pressure_atm": 1.0, "core_heat_index": 1.0,
        },
        "moons": [],
    }
    with_moon = {
        **base,
        "moons": [{"mass_ratio": 0.01, "orbital_distance_earth_moon": 1.0}],
    }
    no_tide_physics = _physics(WorldGenerationConfig.from_dict(base))
    tide_physics = _physics(WorldGenerationConfig.from_dict(with_moon))

    assert tide_physics["internal_heat_index"] > no_tide_physics["internal_heat_index"]
    assert tide_physics["tidal_heating_index"] > no_tide_physics["tidal_heating_index"]

    def build(physics, filename):
        return build_planetary_history(
            config={"planet_age_myr": 0.0, "planet": {}},
            physics=physics,
            snapshot=snapshot,
            seed=31,
            output_path=tmp_path / filename,
        )

    no_tide = build(no_tide_physics, "no_tide_history.json")
    with_tide = build(tide_physics, "with_tide_history.json")
    no_tide_inputs = no_tide["thermal_model_inputs"]
    with_tide_inputs = with_tide["thermal_model_inputs"]

    assert no_tide_inputs["radiogenic_power_w"] == pytest.approx(6.0e13)
    assert with_tide_inputs["radiogenic_power_w"] == pytest.approx(6.0e13)
    assert no_tide_inputs["tidal_power_w"] == pytest.approx(0.0)
    assert with_tide_inputs["tidal_power_w"] == pytest.approx(2.0e10)
    assert no_tide["thermal_states"][0]["radiogenic_power_w"] == pytest.approx(
        with_tide["thermal_states"][0]["radiogenic_power_w"]
    )
