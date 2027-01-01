from __future__ import annotations

from types import SimpleNamespace

from module1_world_engine.world_biases import (
    assess_earth_analogue_environment,
    assess_final_iteration_landscapes,
    select_earth_analogue,
)


def _system(system_id, *, star_mass=1.0, luminosity=1.0, planets=()):
    return SimpleNamespace(
        system_id=system_id,
        star={"mass_solar": star_mass, "luminosity_solar": luminosity},
        planets=planets,
    )


def _planet(planet_id, *, mass=1.0, radius=1.0, orbit=1.0, pressure=1.0):
    return SimpleNamespace(
        planet_id=planet_id, mass_earth=mass, radius_earth=radius,
        orbital_au=orbit, atm_pressure_atm=pressure,
    )


def test_earth_analogue_selection_is_physical_deterministic_and_does_not_relabel():
    systems = [
        _system("outer", planets=[_planet("too_large", mass=4.0, radius=1.6)]),
        _system("solar_like", planets=[_planet("earth_candidate")]),
    ]
    policy = {"enabled": True, "required": True}
    first = select_earth_analogue(systems, policy)
    second = select_earth_analogue(systems, policy)

    assert first == second
    assert first["status"] == "selected"
    assert first["candidate_count"] == 1
    assert first["selected"]["system_id"] == "solar_like"
    assert first["selected"]["planet_id"] == "earth_candidate"
    assert first["selected"]["score"] == 1.0
    assert first["selected"]["criteria"]["incident_flux_earth"] == 1.0


def test_required_earth_analogue_reports_unmet_instead_of_fabricating_candidate():
    result = select_earth_analogue(
        [_system("wrong_star", star_mass=0.5, planets=[_planet("p")])],
        {"enabled": True, "required": True},
    )
    assert result["status"] == "unmet"
    assert result["selected"] is None
    assert result["candidate_count"] == 0


def test_latest_iteration_landscape_assessment_ignores_prior_epochs_and_overlays():
    biomes = [
        {
            "biome_id": "coast", "vertical_layer": "SURFACE",
            "relief_archetype": "LOWLAND_COAST", "solvent_id": "H2O",
            "cloud_condensation_index": 0.8, "geothermal_flux": 0.1,
            "radiation_flux": 0.2, "wind_shear": 0.1,
            "temp_mean_K": 290.0, "solvent_depth_ratio": 0.4,
        },
        {
            "biome_id": "trench", "vertical_layer": "SURFACE",
            "relief_archetype": "DEEP_TRENCH_BASIN", "solvent_id": "H2O",
            "cloud_condensation_index": 0.1, "geothermal_flux": 1.0,
            "radiation_flux": 1.0, "wind_shear": 0.9,
            "temp_mean_K": 370.0, "solvent_depth_ratio": 1.0,
        },
        {
            "biome_id": "subsurface", "vertical_layer": "SUBSURFACE",
            "relief_archetype": "DEEP_TRENCH_BASIN", "solvent_id": "H2O",
            "cloud_condensation_index": 0.0, "geothermal_flux": 1.0,
            "radiation_flux": 0.0, "wind_shear": 0.0,
            "temp_mean_K": 300.0, "solvent_depth_ratio": 1.0,
        },
    ]
    result = assess_final_iteration_landscapes(biomes, "VIABLE_LIFE")

    assert result["status"] == "passed"
    assert result["both_landscape_types_present"] is True
    assert [x["biome_id"] for x in result["beautiful_places"]] == ["coast"]
    assert "trench" in [x["biome_id"] for x in result["terrifying_places"]]
    assert "subsurface" not in [x["biome_id"] for x in result["terrifying_places"]]
    assert result["scope"] == "latest_generated_world_state_only"
    assert result["applies_to_previous_eons"] is False


def test_sterile_world_does_not_claim_life_or_require_life_enabled_landscape_balance():
    result = assess_final_iteration_landscapes([], "STERILE_WORLD")
    assert result["environmentally_eligible_world"] is False
    assert result["status"] == "passed"
    assert result["both_landscape_types_present"] is False



def test_environment_handoff_carries_latest_world_state_and_validates_schema(tmp_path):
    import json
    from pathlib import Path

    import jsonschema
    from module1_world_engine.planetary_history import build_downstream_environment_handoff

    assessment = assess_final_iteration_landscapes(
        [{
            "biome_id": "coast", "vertical_layer": "SURFACE",
            "relief_archetype": "LOWLAND_COAST", "solvent_id": "H2O",
            "cloud_condensation_index": 0.8, "geothermal_flux": 0.1,
            "radiation_flux": 0.2, "wind_shear": 0.1,
            "temp_mean_K": 290.0, "solvent_depth_ratio": 0.4,
        }, {
            "biome_id": "trench", "vertical_layer": "SURFACE",
            "relief_archetype": "DEEP_TRENCH_BASIN", "solvent_id": "H2O",
            "cloud_condensation_index": 0.1, "geothermal_flux": 1.0,
            "radiation_flux": 1.0, "wind_shear": 0.9,
            "temp_mean_K": 370.0, "solvent_depth_ratio": 1.0,
        }],
        "VIABLE_LIFE",
    )
    earth_assessment = assess_earth_analogue_environment({
        "world_shape_spec": {"hydrologic_coverage_fraction": 0.7},
        "biomes": [
            {"vertical_layer": "SURFACE", "solvent_id": "H2O", "solvent_depth_ratio": 0.5, "area_km2": 700.0, "temp_mean_K": 290.0},
            {"vertical_layer": "SURFACE", "solvent_id": "", "solvent_depth_ratio": 0.0, "area_km2": 300.0, "temp_mean_K": 280.0},
        ],
    })
    result = build_downstream_environment_handoff(
        config={
            "world_id": "test_world",
            "world_profile": "earth_analogue",
            "planet": {"mass_earth": 1.0, "radius_earth": 1.0, "orbital_au": 1.0},
            "star": {"mass_solar": 1.0, "luminosity_solar": 1.0},
        },
        physics={"gravity_g": 1.0},
        history={
            "planet_age_myr": 100.0, "thermal_states": [], "impact_events": [],
            "geological_boundaries": [], "schema_version": "1.0", "model": "test",
            "environment_field_quality": {}, "root_subseed": 7,
            "module0_schema_versions": {},
        },
        output_path=tmp_path / "module1_environment_handoff.json",
        final_iteration_landscape_assessment=assessment,
        earth_analogue_environment_assessment=earth_assessment,
    )
    schema_path = Path(__file__).resolve().parents[1] / "schemas" / "module1_environment_handoff.schema.json"
    schema = json.loads(schema_path.read_text())
    jsonschema.validate(result, schema)
    assert result["schema_version"] == "1.1"
    assert result["latest_world_state"]["artifact"] == "world_state.json"
    assert result["latest_world_state"]["world_profile"] == "earth_analogue"
    assert result["latest_world_state"]["earth_analogue_environment_assessment"]["status"] == "passed"
    spatial_names = {item["artifact"] for item in result["latest_world_state"]["spatial_artifacts"]}
    assert {
        "world_geography_grid.npz", "grid_manifest.json", "biomes_summary.csv",
        "tectonic_plates.csv", "hydrology_basins.csv", "unique_pockets.csv",
        "pocket_history.csv", "biome_period_timeseries.csv",
        "biome_adjacency_periods.csv", "perturbation_events.csv",
    } <= spatial_names
    assert result["latest_world_state"]["final_iteration_landscape_assessment"]["status"] == "passed"



def test_earth_analogue_environment_requires_h2o_water_coverage_and_temperate_climate():
    world_state = {
        "world_shape_spec": {"hydrologic_coverage_fraction": 0.70},
        "biomes": [
            {
                "vertical_layer": "SURFACE", "solvent_id": "H2O",
                "solvent_depth_ratio": 0.8, "area_km2": 700.0,
                "temp_mean_K": 290.0,
            },
            {
                "vertical_layer": "SURFACE", "solvent_id": "",
                "solvent_depth_ratio": 0.0, "area_km2": 300.0,
                "temp_mean_K": 280.0,
            },
            {
                "vertical_layer": "SUBSURFACE", "solvent_id": "H2O",
                "solvent_depth_ratio": 0.9, "area_km2": 100.0,
                "temp_mean_K": 300.0,
            },
        ],
    }
    result = assess_earth_analogue_environment(world_state)
    assert result["status"] == "passed"
    assert result["surface_h2o_biome_count"] == 1
    assert result["surface_water_coverage_fraction"] == 0.7
    assert result["global_surface_mean_temperature_K"] == 287.0


def test_earth_analogue_environment_rejects_non_temperate_or_low_water_world():
    result = assess_earth_analogue_environment({
        "world_shape_spec": {"hydrologic_coverage_fraction": 0.1},
        "biomes": [{
            "vertical_layer": "SURFACE", "solvent_id": "H2O",
            "solvent_depth_ratio": 0.2, "area_km2": 100.0,
            "temp_mean_K": 190.0,
        }],
    })
    assert result["status"] == "unmet"
    assert len(result["reasons"]) == 2
