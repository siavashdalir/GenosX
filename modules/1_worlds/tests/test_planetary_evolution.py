from __future__ import annotations

import json
from pathlib import Path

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



