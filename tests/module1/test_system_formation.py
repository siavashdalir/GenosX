from __future__ import annotations

from types import SimpleNamespace

import pytest

from module1_world_engine.planet_config_builder import build_planet_config
from module1_world_engine.system_generation import generate_planetary_system


def formation_settings(*, disk_ratio: float = 0.05) -> dict:
    return {
        "star": {
            "mass_solar_min": 1.0,
            "mass_solar_max": 1.0,
            "age_myr_min": 4000.0,
            "age_myr_max": 4000.0,
        },
        "disk": {
            "mass_ratio_min": disk_ratio,
            "mass_ratio_max": disk_ratio,
            "dust_to_gas_ratio": 0.01,
            "metallicity_mean_dex": 0.0,
            "metallicity_sigma_dex": 0.0,
            "characteristic_radius_median_au": 50.0,
            "characteristic_radius_log_sigma": 0.0,
            "characteristic_radius_min_au": 50.0,
            "characteristic_radius_max_au": 50.0,
            "lifetime_median_myr": 3.0,
            "lifetime_log_sigma": 0.0,
            "lifetime_min_myr": 3.0,
            "lifetime_max_myr": 3.0,
            "radial_resolution_log": 0.14,
            "minimum_embryo_mass_earth": 0.03,
            "max_embryos": 192,
        },
        "population": {"migration_log_sigma": 0.08},
    }


def test_system_generation_is_seed_reproducible() -> None:
    settings = formation_settings()
    first = generate_planetary_system(root_seed=1234, system_index=0, settings=settings)
    second = generate_planetary_system(root_seed=1234, system_index=0, settings=settings)
    assert first.to_dict() == second.to_dict()


def test_disk_solid_inventory_changes_emergent_planet_population() -> None:
    low = generate_planetary_system(
        root_seed=77, system_index=0, settings=formation_settings(disk_ratio=1e-8)
    )
    high = generate_planetary_system(
        root_seed=77, system_index=0, settings=formation_settings(disk_ratio=0.1)
    )
    assert high.disk["solid_mass_earth"] > low.disk["solid_mass_earth"]
    assert len(high.planets) > len(low.planets)


def test_population_mode_rejects_fixed_planet_count_bounds() -> None:
    settings = formation_settings()
    settings["population"]["planets_min"] = 3
    settings["population"]["planets_max"] = 8
    with pytest.raises(ValueError, match="Fixed population"):
        generate_planetary_system(root_seed=1, system_index=0, settings=settings)


def test_planet_config_does_not_inherit_earth_prime_and_records_provenance() -> None:
    elements = {
        "C": SimpleNamespace(id="C", symbol_or_formula="C", cosmic_abundance=0.88, role_flags=frozenset({"CHAIN_CANDIDATE"})),
        "H": SimpleNamespace(id="H", symbol_or_formula="H", cosmic_abundance=1.0, role_flags=frozenset({"CHAIN_CANDIDATE"})),
        "O": SimpleNamespace(id="O", symbol_or_formula="O", cosmic_abundance=0.92, role_flags=frozenset({"CHAIN_CANDIDATE"})),
        "H2O": SimpleNamespace(id="H2O", symbol_or_formula="H2O", cosmic_abundance=0.91, role_flags=frozenset({"SOLVENT_CANDIDATE"})),
        "NH3": SimpleNamespace(id="NH3", symbol_or_formula="NH3", cosmic_abundance=0.82, role_flags=frozenset({"SOLVENT_CANDIDATE"})),
    }
    snapshot = SimpleNamespace(s0a=SimpleNamespace(elements=elements))
    system = SimpleNamespace(
        system_id="system_0001",
        model="reduced_order_disk_growth_v2",
        star={"mass_solar": 1.0, "luminosity_solar": 1.0, "age_myr": 4000.0, "metallicity_dex": 0.0},
        disk={"snow_line_au": 2.7, "lifetime_myr": 3.0, "solid_mass_earth": 50.0},
    )
    planet = SimpleNamespace(
        planet_id="system_0001_planet_01",
        mass_earth=0.8,
        radius_earth=0.9,
        orbital_au=1.0,
        atm_pressure_atm=0.4,
        core_heat_index=0.7,
        formation_mass_fraction=0.02,
        formation_stage="POST_DISK_GROWTH_AND_HILL_MERGER_SCREEN",
    )
    config = build_planet_config(
        planet=planet, system=system, root_seed=19, server_id="test", snapshot=snapshot
    )
    assert config["provenance"]["scenario_template"] is None
    assert config["provenance"]["configuration_mode"] == "population_generated"
    assert config["planet"]["element_abundances"] != {
        "C": 0.08, "H": 0.35, "N": 0.2, "O": 0.3,
        "H2O": 0.65, "N2": 0.25, "O2": 0.08, "CO2": 0.02,
    }
    assert config["cycle_triggers"]["has_moon"] is False
    assert "planet.element_abundances" in config["provenance"]["properties"]
    assert "relative_inventory_proxy" in config["provenance"]["properties"]["planet.element_abundances"]


def test_population_config_varies_with_orbit_and_stellar_metallicity() -> None:
    elements = {
        "C": SimpleNamespace(id="C", symbol_or_formula="C", cosmic_abundance=0.88, role_flags=frozenset()),
        "H2O": SimpleNamespace(id="H2O", symbol_or_formula="H2O", cosmic_abundance=0.91, role_flags=frozenset({"SOLVENT_CANDIDATE"})),
    }
    snapshot = SimpleNamespace(s0a=SimpleNamespace(elements=elements))
    system = SimpleNamespace(
        system_id="system_0001", model="reduced_order_disk_growth_v2",
        star={"mass_solar": 1.0, "luminosity_solar": 1.0, "age_myr": 4000.0, "metallicity_dex": 0.0},
        disk={"snow_line_au": 2.7, "lifetime_myr": 3.0, "solid_mass_earth": 50.0},
    )
    planet = SimpleNamespace(
        planet_id="p1", mass_earth=1.0, radius_earth=1.0, orbital_au=0.5,
        atm_pressure_atm=0.5, core_heat_index=0.8, formation_mass_fraction=0.02,
        formation_stage="POST_DISK_GROWTH_AND_HILL_MERGER_SCREEN",
    )
    inner = build_planet_config(planet=planet, system=system, root_seed=7, server_id="test", snapshot=snapshot)
    outer_system = SimpleNamespace(**{**system.__dict__, "star": {**system.star, "metallicity_dex": 0.5}})
    outer_planet = SimpleNamespace(**{**planet.__dict__, "planet_id": "p2", "orbital_au": 8.0})
    outer = build_planet_config(planet=outer_planet, system=outer_system, root_seed=7, server_id="test", snapshot=snapshot)
    assert inner["planet"]["element_abundances"]["H2O"] != outer["planet"]["element_abundances"]["H2O"]
