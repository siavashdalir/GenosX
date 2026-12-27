"""Integrated reduced-order thermal and impact chronology for Module 1 output.

The solver records thermal evolution and atmosphere-coupled impacts across the
planet's configured age, then derives candidate geological boundaries from
those state/event records. It is an explicit reduced-order model, not a
high-resolution mantle, climate, or N-body simulation.
"""
from __future__ import annotations

import json
import math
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
        radiogenic_power_w=6.0e13 * max(0.05, mass / 5.9722e24) * max(0.25, heat),
        radiogenic_half_life_myr=3000.0,
        tidal_power_w=2.0e12 * max(0.0, float(physics["tidal_heating_index"])),
        initial_mantle_temperature_K=2200.0 + 100.0 * (min(2.0, heat) - 1.0),
        initial_core_temperature_K=4800.0 + 300.0 * min(2.0, heat),
        reference_surface_heat_flux_w_m2=0.08,
        core_mantle_conductance_w_m2_k=1.0e-6,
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
        duration_myr=max(0.001, min(5.0, 0.03 * (
            max(1.0, impact.surface_energy_j * impact.multiplicity) / 1.0e22
        ) ** 0.25)),
        spatial_fraction=min(1.0, (impact.crater_diameter_m / (2.0 * radius)) ** 2
                             * math.sqrt(max(1, impact.multiplicity))),
        evidence={"diameter_m": impact.diameter_m,
                  "surface_energy_j_per_impact": impact.surface_energy_j,
                  "aggregate_surface_energy_j": impact.surface_energy_j * impact.multiplicity,
                  "airburst": impact.airburst, "multiplicity": impact.multiplicity,
                  "duration_model": "energy_scaled_environmental_recovery_proxy_not_crater_diameter"},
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
        "environment_field_quality": {
            "mantle_temperature_K": "modeled_reduced_order_thermal_state",
            "surface_temperature_K": "constant_present_day_equilibrium_proxy_not_time_evolved",
            "surface_pressure_atm": "constant_configured_pressure_proxy_not_time_evolved",
            "solvent_coverage": "placeholder_zero_not_simulated",
            "redox_score": "placeholder_zero_not_simulated",
            "tectonic_activity": "thermal_melt_fraction_proxy_not_tectonic_solver",
            "magnetic_field_strength": "thermal_dynamo_proxy_not_magnetosphere_solver",
        },
        "environment_archive": {
            "artifact_role": "complete_planetary_history_and_research_record",
            "default_downstream_input": False,
            "contains": [
                "thermal state chronology",
                "impact event chronology and event identifiers",
                "candidate geological boundaries and their evidence",
                "Module 0 schema provenance and model limitations",
            ],
        },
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


def build_downstream_environment_handoff(
    *,
    config: dict[str, Any],
    physics: dict[str, Any],
    history: dict[str, Any],
    output_path: str | Path,
) -> dict[str, Any]:
    """Derive a compact geological/environmental contract for life evolution.

    The detailed event and state archive remains in planetary_evolution.json.
    This handoff keeps only epoch summaries, transition drivers and
    environment-regime indicators needed by downstream evolution modules.
    It does not assert that life exists; abiogenesis and life-enabled promotion
    remain separate decisions.
    """
    age_myr = float(history["planet_age_myr"])
    states = list(history.get("thermal_states", []))
    impacts = list(history.get("impact_events", []))
    boundaries = list(history.get("geological_boundaries", []))

    # Partition the complete timeseries by geological boundary ages. The
    # archive uses lookback ages, descending oldest-to-youngest.
    cuts = sorted(
        {age_myr, 0.0, *(float(x["age_myr"]) for x in boundaries)},
        reverse=True,
    )
    epochs = []
    for index, (older, younger) in enumerate(zip(cuts[:-1], cuts[1:]), start=1):
        epoch_states = [
            row for row in states
            if younger <= float(row["age_myr"]) <= older
        ]
        epoch_impacts = [
            row for row in impacts
            if younger <= float(row["age_myr"]) <= older
        ]
        if epoch_states:
            temperatures = [float(x["surface_temperature_K"]) for x in epoch_states]
            pressures = [float(x["surface_pressure_atm"]) for x in epoch_states]
            mantle = [float(x["mantle_temperature_K"]) for x in epoch_states]
            tectonic = [float(x["tectonic_activity"]) for x in epoch_states]
            magnetic = [float(x["magnetic_field_strength"]) for x in epoch_states]
            environment = {
                "surface_temperature_K": {
                    "min": min(temperatures), "mean": sum(temperatures) / len(temperatures),
                    "max": max(temperatures),
                },
                "surface_pressure_atm": {
                    "min": min(pressures), "mean": sum(pressures) / len(pressures),
                    "max": max(pressures),
                },
                "mantle_temperature_K": {
                    "min": min(mantle), "mean": sum(mantle) / len(mantle),
                    "max": max(mantle),
                },
                "tectonic_activity_proxy": {
                    "min": min(tectonic), "mean": sum(tectonic) / len(tectonic),
                    "max": max(tectonic),
                },
                "magnetic_field_proxy": {
                    "min": min(magnetic), "mean": sum(magnetic) / len(magnetic),
                    "max": max(magnetic),
                },
                "solvent_coverage_proxy": {
                    "min": min(float(x["solvent_coverage"]) for x in epoch_states),
                    "max": max(float(x["solvent_coverage"]) for x in epoch_states),
                },
                "redox_score_proxy": {
                    "min": min(float(x["redox_score"]) for x in epoch_states),
                    "max": max(float(x["redox_score"]) for x in epoch_states),
                },
            }
        else:
            environment = {"data_status": "no_thermal_samples_in_epoch"}
        epochs.append({
            "epoch_id": f"epoch_{index:03d}",
            "older_bound_age_myr": older,
            "younger_bound_age_myr": younger,
            "duration_myr": older - younger,
            "boundary_after": index - 1 if index > 1 else None,
            "environment_regime": environment,
            "impact_energy_total_j": sum(
                float(x["surface_energy_j"]) * int(x.get("multiplicity", 1))
                for x in epoch_impacts
            ),
            "impact_event_count": len(epoch_impacts),
            "impact_multiplicity_total": sum(int(x.get("multiplicity", 1)) for x in epoch_impacts),
            "impact_event_ids": [str(x["event_id"]) for x in epoch_impacts],
        })

    world_character = config.get("world_character") or {
        "schema_version": "1.0",
        "scope": "present_day_current_state_only",
        "current_period_id": None,
        "environmentally_eligible": False,
        "bias_enabled": False,
        "requires_scenic_and_dangerous_regions": False,
        "design_bias_status": "not_required",
        "beautiful_regions": [],
        "terrifying_regions": [],
        "prior_epochs_backfilled": False,
        "interpretation": "No current-state world-character inventory was supplied to this handoff builder.",
        "limitations": ["World-character classification was not supplied for this handoff."],
    }
    result = {
        "schema_version": "1.2",
        "handoff_type": "module1_to_module3a_environment",
        "planet_id": str(config.get("world_id", "unknown")),
        "planet_age_myr": age_myr,
        "time_convention": "Myr before present; epoch bounds older_to_younger",
        "full_planetary_history": {
            "artifact": "planetary_evolution.json",
            "artifact_role": "complete_planetary_history_and_research_record",
            "default_downstream_input": False,
            "schema_version": history.get("schema_version"),
            "model": history.get("model"),
        },
        "planet_fundamentals": {
            "mass_earth": float(config.get("planet", {}).get("mass_earth", 0.0)),
            "radius_earth": float(config.get("planet", {}).get("radius_earth", 0.0)),
            "gravity_g": float(physics.get("gravity_g", 0.0)),
            "orbital_au": float(config.get("planet", {}).get("orbital_au", 0.0)),
            "stellar_mass_solar": float(config.get("star", {}).get("mass_solar", 0.0)),
            "stellar_luminosity_solar": float(config.get("star", {}).get("luminosity_solar", 0.0)),
        },
        "world_generation_provenance": {
            "world_seed": int(config.get("seed", 0)),
            "world_design_seed": int(config.get("world_design_seed", config.get("seed", 0))),
            "profile": str(config.get("world_generation_profile", "unbiased")),
            "profile_completeness": config.get("world_generation_profile_completeness", {}),
            "biases": config.get("world_generation_biases", {}),
            "sampling": (config.get("provenance") or {}).get("world_character_sampling", {}),
        },
        "world_character_artifact_ref": "world_character.json",
        "present_day_world_character": world_character,
        "biosphere_design_bias": config.get("biosphere_design_bias"),
        "geological_epochs": epochs,
        "transition_boundaries": [{
            "age_myr": float(x["age_myr"]),
            "rank": str(x["rank"]),
            "rank_order": {"PERIOD": 1, "ERA": 2, "EON": 3}.get(str(x["rank"]), 0),
            "transition_score": float(x["transition_score"]),
            "contributing_event_ids": list(x.get("contributing_event_ids", [])),
            "state_changes": list(x.get("state_changes", [])),
        } for x in boundaries],
        "evolution_inputs": {
            "environmental_time_series_available": True,
            "abiogenesis_status": "not_determined_by_module1",
            "life_presence": "not_asserted",
            "life_evolution_is_downstream": True,
            "world_design_constraints": {
                "scenic_and_terrifying_regions_apply_to_present_day_only": True,
                "prior_epochs_must_use_their_own_environmental_evidence": True,
                "life_presence_remains_unasserted": True,
            },
            "recommended_downstream_use": [
                "evaluate abiogenesis windows using environmental regimes and chemical energy gradients",
                "initialize ecological and evolutionary simulation at evidence-supported epochs",
                "evolve organisms through ordered epoch transitions",
                "derive lineage and extinction pressure from environmental changes",
                "allow downstream modules to query the detailed archive by event ID when needed",
            ],
        },
        "environment_field_quality": history.get("environment_field_quality", {}),
        "provenance": {
            "root_subseed": history.get("root_subseed"),
            "module0_schema_versions": history.get("module0_schema_versions", {}),
            "source_history_model": history.get("model"),
        },
        "limitations": [
            "Surface temperature and pressure are constant proxies; solvent coverage and redox are placeholders and must not be interpreted as simulated history.",
            "Tectonic and magnetic values are proxies, not coupled tectonic or dynamo solvers.",
            "Climate, hydrology, volatile cycling and geochemistry are not yet fully coupled through time.",
            "A geological boundary is a candidate transition, not proof of a biological evolutionary event.",
            "The handoff is an initial consumer contract and must be expanded when validated climate, hydrology and geochemistry time-series solvers are integrated.",
        ],
    }
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(path)
    return result
