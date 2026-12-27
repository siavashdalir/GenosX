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
    thermal_cfg = config.get("thermal", {})
    if not isinstance(thermal_cfg, dict):
        raise ValueError("config.thermal must be an object")

    # Keep radiogenic inventory and tidal dissipation as independent heat sources.
    # The mass-scaled fallback is a provisional aggregate prior, not isotope-resolved
    # heating; scenarios can override it with an evidence-backed absolute power.
    radiogenic_power = float(
        thermal_cfg.get("radiogenic_power_w", 6.0e13 * mass / 5.9722e24)
    )
    radiogenic_half_life = float(thermal_cfg.get("radiogenic_half_life_myr", 3000.0))
    tidal_index = max(0.0, float(physics["tidal_heating_index"]))
    tidal_power = float(thermal_cfg.get("tidal_power_w", 2.0e12 * tidal_index))
    initial_mantle_temperature = float(thermal_cfg.get("initial_mantle_temperature_K", 2200.0))
    initial_core_temperature = float(thermal_cfg.get("initial_core_temperature_K", 4800.0))
    reference_surface_heat_flux = float(
        thermal_cfg.get("reference_surface_heat_flux_w_m2", 0.08)
    )
    core_radius_fraction = float(thermal_cfg.get("core_radius_fraction", 0.55))
    mantle_mass_fraction = float(thermal_cfg.get("mantle_mass_fraction", 0.67))
    core_mantle_conductance = float(
        thermal_cfg.get("core_mantle_conductance_w_m2_k", 1.0e-6)
    )
    step_myr = max(1.0, min(10.0, age_myr / 500.0 if age_myr else 1.0))

    thermal = evolve_thermal_history(
        mass_kg=mass, radius_m=radius, age_myr=age_myr,
        radiogenic_power_w=radiogenic_power,
        radiogenic_half_life_myr=radiogenic_half_life,
        tidal_power_w=tidal_power,
        initial_mantle_temperature_K=initial_mantle_temperature,
        initial_core_temperature_K=initial_core_temperature,
        reference_surface_heat_flux_w_m2=reference_surface_heat_flux,
        core_radius_fraction=core_radius_fraction,
        mantle_mass_fraction=mantle_mass_fraction,
        core_mantle_conductance_w_m2_k=core_mantle_conductance,
        step_myr=step_myr,
    )
    thermal_model_inputs = {
        "radiogenic_power_w": radiogenic_power,
        "radiogenic_power_source": (
            "config.thermal.radiogenic_power_w"
            if "radiogenic_power_w" in thermal_cfg
            else "provisional_mass_scaled_aggregate_prior"
        ),
        "radiogenic_half_life_myr": radiogenic_half_life,
        "radiogenic_decay_source": (
            "config.thermal.radiogenic_half_life_myr"
            if "radiogenic_half_life_myr" in thermal_cfg
            else "provisional_single_exponential_3000_myr"
        ),
        "tidal_power_w": tidal_power,
        "tidal_power_source": (
            "config.thermal.tidal_power_w"
            if "tidal_power_w" in thermal_cfg
            else "moon_derived_constant_power_proxy"
        ),
        "initial_mantle_temperature_K": initial_mantle_temperature,
        "initial_core_temperature_K": initial_core_temperature,
        "reference_surface_heat_flux_w_m2": reference_surface_heat_flux,
        "core_radius_fraction": core_radius_fraction,
        "mantle_mass_fraction": mantle_mass_fraction,
        "core_mantle_conductance_w_m2_k": core_mantle_conductance,
        "step_myr": step_myr,
    }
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
        "thermal_model_inputs": thermal_model_inputs,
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
    final_iteration_landscape_assessment: dict[str, Any] | None = None,
    earth_analogue_environment_assessment: dict[str, Any] | None = None,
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

    result = {
        "schema_version": "1.1",
        "handoff_type": "module1_to_module3a_environment",
        "planet_id": str(config.get("world_id", "unknown")),
        "planet_age_myr": age_myr,
        "time_convention": "Myr before present; epoch bounds older_to_younger",
        "latest_world_state": {
            "artifact": "world_state.json",
            "artifact_role": "latest abiotic world state and biome catalogue",
            "schema_version": "3.2",
            "world_profile": str(config.get("world_profile", "unbiased_population")),
            "earth_analogue_environment_assessment": earth_analogue_environment_assessment or {
                "status": "not_applicable",
            },
            "spatial_artifacts": [
                {"artifact": "world_geography_grid.npz", "role": "latest gridded planetary surface and environmental fields"},
                {"artifact": "grid_manifest.json", "role": "grid coordinates, dimensions, units and field metadata"},
                {"artifact": "world_shape_spec.json", "role": "planetary dimensions, relief and hydrologic summary"},
                {"artifact": "biomes_summary.csv", "role": "latest spatial biome catalogue and local environmental properties"},
                {"artifact": "tectonic_plates.csv", "role": "plate geometry and kinematic proxies"},
                {"artifact": "tectonic_boundaries.csv", "role": "tectonic boundary locations and process proxies"},
                {"artifact": "hydrology_basins.csv", "role": "basin geometry and solvent-volume summaries"},
                {"artifact": "unique_pockets.csv", "role": "spatially associated chemical and solvent pocket inventory"},
                {"artifact": "pocket_history.csv", "role": "time-indexed pocket evolution records"},
                {"artifact": "biome_period_timeseries.csv", "role": "time-indexed biome environmental and viability state"},
                {"artifact": "biome_adjacency_periods.csv", "role": "time-indexed biome connectivity and migration corridors"},
                {"artifact": "perturbation_biome_effects.csv", "role": "spatial effects of planetary perturbation events"},
                {"artifact": "world_geologic_timescale.csv", "role": "ordered geological hierarchy and current-period markers"},
                {"artifact": "perturbation_events.csv", "role": "time-indexed planetary perturbation records"},
            ],
            "final_iteration_landscape_assessment": final_iteration_landscape_assessment or {
                "status": "not_provided",
                "scope": "latest_generated_world_state_only",
                "applies_to_previous_eons": False,
            },
        },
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
            "recommended_downstream_use": [
                "evaluate abiogenesis windows using environmental regimes and chemical energy gradients",
                "initialize ecological and evolutionary simulation at evidence-supported epochs",
                "evolve organisms through ordered epoch transitions",
                "derive lineage and extinction pressure from environmental changes",
                "for the earth_analogue profile, consider familiar terrestrial and marine ecological roles plus novel clades while deriving all organisms from this world's actual conditions",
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
