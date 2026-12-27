"""Integrated reduced-order thermal and impact chronology for Module 1 output.

The solver records thermal evolution and atmosphere-coupled impacts across the
planet's configured age, then derives candidate geological boundaries from
those state/event records. It is an explicit reduced-order model, not a
high-resolution mantle, climate, or N-body simulation.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .geological_history import GeologicalEvent, detect_geological_boundaries
from .impact_model import sample_impact_events
from .thermal_evolution import evolve_thermal_history


def build_planetary_history(
    *, config: dict[str, Any], physics: dict[str, Any], snapshot: Any,
    seed: int, output_path: str | Path,
) -> dict[str, Any]:
    planet = config.get("planet", {})
    age_myr = float(config.get("planet_age_myr", config.get("host_star_age_myr", 5000.0)))
    mass = float(physics["mass_kg"])
    radius = float(physics["radius_m"])
    gravity = float(physics["gravity_g"]) * 9.80665
    pressure = float(physics["base_surface_pressure_atm"])
    heat = float(physics["internal_heat_index"])
    thermal = evolve_thermal_history(
        mass_kg=mass, radius_m=radius, age_myr=age_myr,
        radiogenic_power_w=2.0e13 * max(0.05, mass / 5.9722e24),
        tidal_power_w=2.0e12 * max(0.0, float(physics["tidal_heating_index"])),
        initial_mantle_temperature_K=1900.0 + 250.0 * min(2.0, heat),
        initial_core_temperature_K=4800.0 + 300.0 * min(2.0, heat),
        step_myr=max(1.0, min(10.0, age_myr / 500.0 if age_myr else 1.0)),
    )
    priors = getattr(snapshot.s0b, "planetary_priors", {})
    impacts = sample_impact_events(
        priors=priors, seed=seed, planet_age_myr=age_myr,
        radius_m=radius, mass_kg=mass, gravity_m_s2=gravity,
        surface_pressure_atm=pressure,
        population_multiplier=float(config.get("impact_population_multiplier", 1.0)),
        max_events_per_bin=int(config.get("max_impact_records_per_bin", 32)),
    ) if priors else []
    state_history = []
    for state in thermal:
        state_history.append({
            "age_myr": age_myr - state.age_myr,
            "mantle_temperature_K": state.mantle_temperature_K,
            "surface_temperature_K": float(physics["equilibrium_temp_greenhouse_K"]),
            "surface_pressure_atm": pressure,
            "solvent_coverage": 0.0,
            "redox_score": 0.0,
            "tectonic_activity": state.melt_fraction_proxy,
            "magnetic_field_strength": state.dynamo_proxy,
        })
    events = [GeologicalEvent(
        event_id=impact.event_id, age_myr=age_myr - impact.age_myr,
        event_type="IMPACT", magnitude=min(1.0, impact.surface_energy_j / 1.0e22),
        duration_myr=max(0.01, impact.crater_diameter_m / 1000.0),
        spatial_fraction=min(1.0, (impact.crater_diameter_m / (2.0 * radius)) ** 2),
        evidence={"diameter_m": impact.diameter_m, "surface_energy_j": impact.surface_energy_j,
                  "airburst": impact.airburst, "multiplicity": impact.multiplicity},
    ) for impact in impacts]
    boundaries = detect_geological_boundaries(events, state_history)
    impact_records = sorted(
        [{**x.to_dict(), "age_myr": age_myr - x.age_myr,
          "age_convention": "Myr before present"} for x in impacts],
        key=lambda row: row["age_myr"], reverse=True,
    )
    result = {
        "schema_version": "1.0",
        "root_subseed": int(seed),
        "module0_schema_versions": {
            "0A": snapshot.s0a.schema_version, "0B": snapshot.s0b.schema_version,
            "0C": snapshot.s0c.schema_version, "0D": snapshot.s0d.schema_version,
            "0E": snapshot.s0e.schema_version, "0F": snapshot.s0f.schema_version,
        },
        "model": "reduced_order_thermal_and_impact_chronology",
        "planet_age_myr": age_myr,
        "time_direction": "age_myr_before_present; records sorted oldest_to_youngest",
        "thermal_states": [
            {
                **x.to_dict(),
                "age_myr": age_myr - x.age_myr,
                "elapsed_myr_since_formation": x.age_myr,
            }
            for x in thermal
        ],
        "impact_events": impact_records,
        "geological_boundaries": [{
            "age_myr": x.age_myr, "rank": x.rank,
            "transition_score": x.transition_score,
            "contributing_event_ids": list(x.contributing_event_ids),
            "state_changes": list(x.state_changes),
        } for x in boundaries],
        "model_limits": [
            "Thermal history is a lumped heat-budget approximation, not mantle convection.",
            "Impact frequency is Earth NEO-normalized and extrapolated using target area/focusing and a configured population multiplier.",
            "Climate, atmosphere loss, tectonic regime and volatile cycling are not yet integrated as time-dependent coupled solvers.",
            "Geological boundaries are heuristic candidates from the modeled state/event evidence, not fixed Earth-like eras.",
        ],
    }
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(path)
    return result
