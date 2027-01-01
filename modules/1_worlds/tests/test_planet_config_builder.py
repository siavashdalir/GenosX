from __future__ import annotations

from types import SimpleNamespace

from module1_world_engine.planet_config_builder import build_planet_config


def test_generated_config_has_no_scenario_inheritance_and_records_provenance():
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
        planet_id="system_0001_planet_01", mass_earth=0.8, radius_earth=0.9,
        orbital_au=1.0, atm_pressure_atm=0.4, core_heat_index=0.7,
        formation_mass_fraction=0.02, formation_stage="POST_DISK_GROWTH_AND_HILL_MERGER_SCREEN",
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


def test_relative_volatile_inventory_changes_with_orbit_and_metallicity():
    elements = {
        "C": SimpleNamespace(id="C", symbol_or_formula="C", cosmic_abundance=0.88, role_flags=frozenset()),
        "H2O": SimpleNamespace(id="H2O", symbol_or_formula="H2O", cosmic_abundance=0.91, role_flags=frozenset({"SOLVENT_CANDIDATE"})),
    }
    snapshot = SimpleNamespace(s0a=SimpleNamespace(elements=elements))
    base_system = SimpleNamespace(
        system_id="system_0001", model="reduced_order_disk_growth_v2",
        star={"mass_solar": 1.0, "luminosity_solar": 1.0, "age_myr": 4000.0, "metallicity_dex": 0.0},
        disk={"snow_line_au": 2.7, "lifetime_myr": 3.0, "solid_mass_earth": 50.0},
    )
    base_planet = SimpleNamespace(
        planet_id="p1", mass_earth=1.0, radius_earth=1.0, orbital_au=0.5,
        atm_pressure_atm=0.5, core_heat_index=0.8, formation_mass_fraction=0.02,
        formation_stage="POST_DISK_GROWTH_AND_HILL_MERGER_SCREEN",
    )
    inner = build_planet_config(
        planet=base_planet, system=base_system, root_seed=7, server_id="test", snapshot=snapshot
    )
    outer_system = SimpleNamespace(
        system_id=base_system.system_id, model=base_system.model,
        star={**base_system.star, "metallicity_dex": 0.5}, disk=base_system.disk,
    )
    outer_planet = SimpleNamespace(
        planet_id="p2", mass_earth=1.0, radius_earth=1.0, orbital_au=8.0,
        atm_pressure_atm=0.5, core_heat_index=0.8, formation_mass_fraction=0.02,
        formation_stage="POST_DISK_GROWTH_AND_HILL_MERGER_SCREEN",
    )
    outer = build_planet_config(
        planet=outer_planet, system=outer_system, root_seed=7, server_id="test", snapshot=snapshot
    )
    assert inner["planet"]["element_abundances"]["H2O"] != outer["planet"]["element_abundances"]["H2O"]



def test_earth_analogue_profile_narrows_only_climate_and_spin_priors():
    elements = {
        "C": SimpleNamespace(id="C", symbol_or_formula="C", cosmic_abundance=0.88, role_flags=frozenset()),
        "H": SimpleNamespace(id="H", symbol_or_formula="H", cosmic_abundance=1.0, role_flags=frozenset()),
        "H2O": SimpleNamespace(id="H2O", symbol_or_formula="H2O", cosmic_abundance=0.91, role_flags=frozenset({"SOLVENT_CANDIDATE"})),
    }
    snapshot = SimpleNamespace(s0a=SimpleNamespace(elements=elements))
    system = SimpleNamespace(
        system_id="system_0001", model="reduced_order_disk_growth_v2",
        star={"mass_solar": 1.0, "luminosity_solar": 1.0, "age_myr": 4500.0, "metallicity_dex": 0.0},
        disk={"snow_line_au": 2.7, "lifetime_myr": 3.0, "solid_mass_earth": 50.0},
    )
    planet = SimpleNamespace(
        planet_id="earth_candidate", mass_earth=1.0, radius_earth=1.0,
        orbital_au=1.0, atm_pressure_atm=1.0, core_heat_index=0.8,
        formation_mass_fraction=0.02,
        formation_stage="POST_DISK_GROWTH_AND_HILL_MERGER_SCREEN",
    )
    cfg = build_planet_config(
        planet=planet, system=system, root_seed=91, server_id="test",
        snapshot=snapshot, world_profile="earth_analogue",
    )
    assert cfg["world_profile"] == "earth_analogue"
    assert 10.0 <= cfg["planet"]["axial_tilt_deg"] <= 35.0
    assert 18.0 <= cfg["cycle_triggers"]["rotation_hours"] <= 30.0
    assert 0.22 <= cfg["albedo"] <= 0.38
    assert 0.025 <= cfg["atmosphere_molar_mass_kg_mol"] <= 0.034
    assert 850.0 <= cfg["atmosphere_cp_j_kg_k"] <= 1150.0
    assert cfg["planet"]["mass_earth"] == 1.0
    assert cfg["planet"]["radius_earth"] == 1.0
    assert cfg["planet"]["orbital_au"] == 1.0
    assert cfg["planet"]["atm_pressure_atm"] == 1.0
    assert cfg["provenance"]["world_profile"] == "earth_analogue"


def test_metallicity_is_applied_once_and_not_to_primordial_hydrogen_or_helium():
    from module1_world_engine.planet_config_builder import _module0_relative_inventory

    elements = {
        "H": SimpleNamespace(
            cosmic_abundance=2.0, role_flags=frozenset(),
            chemical_class="NONMETAL",
        ),
        "He": SimpleNamespace(
            cosmic_abundance=1.0, role_flags=frozenset(),
            chemical_class="NOBLE_GAS",
        ),
        "Fe": SimpleNamespace(
            cosmic_abundance=0.4, role_flags=frozenset(),
            chemical_class="TRANSITION_METAL",
        ),
        "Si": SimpleNamespace(
            cosmic_abundance=0.3, role_flags=frozenset(),
            chemical_class="METAL",
        ),
    }
    snapshot = SimpleNamespace(s0a=SimpleNamespace(elements=elements))
    baseline = _module0_relative_inventory(
        snapshot, metallicity_dex=0.0, orbital_au=1.0, snow_line_au=2.7
    )
    enriched = _module0_relative_inventory(
        snapshot, metallicity_dex=0.3, orbital_au=1.0, snow_line_au=2.7
    )
    metal_scale = 10.0 ** 0.3
    # H/He primordial inventory is independent of [Fe/H]; He still follows its
    # separately declared noble-gas retention class at the selected orbit.
    assert enriched["H"] == baseline["H"] == 2.0
    assert enriched["He"] == baseline["He"]
    assert enriched["Fe"] == round(baseline["Fe"] * metal_scale, 8)
    assert enriched["Si"] == round(baseline["Si"] * metal_scale, 8)
