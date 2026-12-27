"""Build generated-world configs from formed systems and explicit design profiles.

The unbiased baseline does not load or inherit scenario JSON. Optional profiles
are conditional priors recorded in provenance. Properties not solved by the
reduced-order formation model are explicit assumptions, not measurements.
Module 0 abundances are relative inventory proxies, not measured planet chemistry.
"""
from __future__ import annotations

import math
import random
from typing import Any

from .seeds import derive_seed


def _clip(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _module0_relative_inventory(
    snapshot: Any, *, metallicity_dex: float, orbital_au: float, snow_line_au: float
) -> dict[str, float]:
    elements = getattr(getattr(snapshot, "s0a", None), "elements", None)
    if not elements:
        raise ValueError("A live Module 0A element catalog is required to build population chemistry.")
    inventory: dict[str, float] = {}
    metal_scale = 10.0 ** _clip(metallicity_dex, -2.0, 1.0)
    volatile_retention = 0.05 + 0.95 / (
        1.0 + (max(snow_line_au, 1e-6) / max(orbital_au, 1e-4)) ** 4
    )
    for element_id, element in elements.items():
        abundance = max(0.0, float(element.cosmic_abundance))
        if abundance <= 0:
            continue
        raw_flags = element.role_flags
        flags = set(raw_flags.split("|")) if isinstance(raw_flags, str) else set(raw_flags)
        chemical_class = str(getattr(element, "chemical_class", "")).upper()
        volatile_classes = {
            "POLAR_SOLVENT", "NONPOLAR_SOLVENT", "SUPERCRITICAL_FLUID",
            "REACTIVE_HYDRIDE", "NOBLE_GAS",
        }
        is_volatile = "SOLVENT_CANDIDATE" in flags or chemical_class in volatile_classes
        # H and He are primordial carriers and are not scaled by metallicity.
        # Every other catalog species receives the stellar-metallicity proxy;
        # volatile classes additionally receive a smooth snow-line retention
        # factor. This fixes the former unreachable compound/volatile branch.
        scale = 1.0 if element_id in {"H", "He"} else metal_scale
        if is_volatile:
            scale *= volatile_retention
        inventory[element_id] = abundance * scale * metal_scale
    if not inventory:
        raise ValueError("Module 0A produced an empty relative elemental inventory.")
    return {key: round(value, 8) for key, value in sorted(inventory.items())}



def earth_familiarity_score(planet: Any, system: Any, target: dict[str, Any] | None = None) -> dict[str, Any]:
    """Score a formed planet against an explicit Earth-familiar target envelope."""
    target = target or {}
    mass = float(planet.mass_earth)
    radius = float(planet.radius_earth)
    orbit = float(planet.orbital_au)
    stellar_mass = float(system.star["mass_solar"])
    stellar_age = float(system.star["age_myr"])
    luminosity = float(system.star["luminosity_solar"])
    insolation = luminosity / max(orbit * orbit, 1e-12)
    ranges = {
        "mass_earth": (float(target.get("mass_min_earth", 0.5)), float(target.get("mass_max_earth", 1.8))),
        "radius_earth": (float(target.get("radius_min_earth", 0.75)), float(target.get("radius_max_earth", 1.25))),
        "insolation_earth": (float(target.get("insolation_min_earth", 0.70)), float(target.get("insolation_max_earth", 1.30))),
        "stellar_mass_solar": (float(target.get("stellar_mass_min_solar", 0.90)), float(target.get("stellar_mass_max_solar", 1.10))),
        "stellar_age_myr": (float(target.get("stellar_age_min_myr", 2500.0)), float(target.get("stellar_age_max_myr", 9000.0))),
    }
    values = {
        "mass_earth": mass, "radius_earth": radius,
        "insolation_earth": insolation, "stellar_mass_solar": stellar_mass,
        "stellar_age_myr": stellar_age,
    }
    penalties = []
    for key, (low, high) in ranges.items():
        value = values[key]
        if low <= value <= high:
            penalties.append(0.0)
        else:
            boundary = low if value < low else high
            penalties.append(abs(math.log(max(value, 1e-12) / max(boundary, 1e-12))))
    score = 1.0 / (1.0 + sum(penalties))
    return {
        "score": score,
        "eligible": all(low <= values[key] <= high for key, (low, high) in ranges.items()),
        "metrics": values,
        "target_ranges": {key: [low, high] for key, (low, high) in ranges.items()},
    }


def select_earth_familiar_planet(
    systems: list[Any], target: dict[str, Any] | None = None
) -> dict[str, Any] | None:
    """Select the best candidate from the explicitly targeted formation system."""
    target = target or {}
    if not bool(target.get("enabled", False)):
        return None
    target_index = int(target.get("system_index", 0))
    target_system_id = f"system_{target_index + 1:04d}"
    candidates = []
    for system in systems:
        if str(system.system_id) != target_system_id:
            continue
        for planet in system.planets:
            assessment = earth_familiarity_score(planet, system, target)
            candidates.append({
                "system_id": str(system.system_id),
                "planet_id": str(planet.planet_id),
                **assessment,
            })
    if not candidates:
        return {
            "status": "unmet",
            "reason": "target formation system contains no surviving planets",
            "system_id": target_system_id,
            "planet_id": None,
        }
    candidates.sort(key=lambda item: (item["eligible"], item["score"]), reverse=True)
    selected = candidates[0]
    return {"status": "selected" if selected["eligible"] else "unmet", **selected,
            "reason": None if selected["eligible"] else "no surviving planet satisfies the configured Earth-familiar envelope"}

def build_planet_config(
    *,
    planet: Any,
    system: Any,
    root_seed: int,
    server_id: str,
    snapshot: Any,
    world_profile: str | None = None,
) -> dict[str, Any]:
    """Construct a complete Module 1 config; profiles are explicit conditional priors."""
    rng = random.Random(derive_seed(
        root_seed, system.system_id, planet.planet_id, "world_config"
    ))
    star_mass = float(system.star["mass_solar"])
    luminosity = float(system.star["luminosity_solar"])
    star_age = float(system.star["age_myr"])
    metallicity = float(system.star["metallicity_dex"])
    orbital_au = float(planet.orbital_au)
    snow_line = float(system.disk["snow_line_au"])
    mass = float(planet.mass_earth)
    radius = float(planet.radius_earth)

    # Isotropic spin-axis orientation: cos(obliquity) is sampled uniformly.
    axial_tilt = math.degrees(math.acos(rng.uniform(-1.0, 1.0)))
    rotation_hours = _clip(rng.lognormvariate(math.log(18.0), 0.55), 3.0, 120.0)
    albedo = rng.uniform(0.10, 0.60)
    atmosphere_molar_mass = rng.uniform(0.018, 0.044)
    atmosphere_cp = rng.uniform(700.0, 1500.0)
    earth_profile = world_profile == "earth_familiar"
    profile_pressure = float(planet.atm_pressure_atm)
    biosphere_design_bias = None
    if earth_profile:
        # These are declared design priors, not measured atmospheric solutions.
        axial_tilt = rng.uniform(20.0, 26.0)
        rotation_hours = rng.uniform(20.0, 28.0)
        albedo = rng.uniform(0.25, 0.32)
        atmosphere_molar_mass = rng.uniform(0.027, 0.031)
        atmosphere_cp = rng.uniform(950.0, 1050.0)
        profile_pressure = rng.uniform(0.80, 1.20)
        biosphere_design_bias = {
            "profile": "earth_familiar_high_biodiversity",
            "ecological_breadth": "earth_comparable_or_greater",
            "ecological_complexity_target": "high_biodiversity_multi_trophic_food_webs",
            "familiar_ecosystem_analogues": [
                "open_ocean_and_coastal_marine_ecosystems",
                "freshwater_rivers_lakes_and_wetlands",
                "temperate_and_tropical_forest_analogues",
                "grassland_and_open_plains_analogues",
                "mountain_and_highland_ecosystems",
                "polar_or_cold_region_ecosystems_where_supported",
            ],
            "familiar_ecological_roles": [
                "large_terrestrial_apex_predators_lion_analogues",
                "marine_megafauna_orca_cetacean_analogues",
                "large_herbivores_and_complex_prey_webs",
                "diverse_aquatic_and_terrestrial_food_webs",
            ],
            "additional_novel_evolutionary_lineages": True,
            "copy_earth_species_verbatim": False,
            "owner": "downstream_biological_evolution_module",
            "activation_condition": "only_if_module1_environmentally_eligible",
        }

    # Activity values are age/mass-dependent reduced-order proxies, not stellar
    # atmosphere or magnetohydrodynamic calculations.
    activity_age_factor = 1.0 + 0.8 * math.exp(-star_age / 1500.0)
    uv_proxy = max(0.01, (star_mass ** 1.5) * activity_age_factor)
    flare_proxy = _clip(0.03 * (star_mass ** 1.2) * activity_age_factor, 0.001, 0.8)
    geothermal_proxy = _clip(0.15 + 0.25 * float(planet.core_heat_index), 0.01, 1.0)

    abundances = _module0_relative_inventory(
        snapshot,
        metallicity_dex=metallicity,
        orbital_au=orbital_au,
        snow_line_au=snow_line,
    )
    seed = derive_seed(root_seed, system.system_id, planet.planet_id)
    profile_completeness = {
        "status": "partial_bulk_environmental_profile",
        "implemented": [
            "conditional_solar_type_host_star_and_age",
            "planet_mass_radius_and_temperate_insolation_envelope",
            "spin_tilt_albedo_and_bulk_atmospheric_pressure_molar_mass_heat_capacity_priors",
            "live_module0_inventory_and_stable_surface_water_check",
        ] if earth_profile else [],
        "not_yet_modeled_or_validated": [
            "atmospheric_gas_species_composition_and_vertical_chemical_profiles",
            "earth_calibrated_cloud_weather_and_long_term_climate_cycles",
            "earth_comparable_continent_ocean_and_biome_distribution",
            "actual_biosphere_and_species_generation_downstream_in_module3a",
        ] if earth_profile else [],
    }
    return {
        "server_id": str(server_id),
        "world_id": str(planet.planet_id),
        "root_seed": seed,
        "host_star_age_myr": star_age,
        "planet_age_myr": star_age,
        "star": {
            "mass_solar": star_mass,
            "luminosity_solar": luminosity,
            "uv_radiation": uv_proxy,
            "uv_radiation_reference_au": 1.0,
            "flare_activity": flare_proxy,
        },
        "planet": {
            "mass_earth": mass,
            "radius_earth": radius,
            "orbital_au": orbital_au,
            "axial_tilt_deg": axial_tilt,
            "core_heat_index": float(planet.core_heat_index),
            "atm_pressure_atm": profile_pressure,
            "element_abundances": abundances,
        },
        "cycle_triggers": {
            "has_moon": False,
            "rotation_hours": rotation_hours,
            "geothermal_vent_density": geothermal_proxy,
        },
        "albedo": albedo,
        "atmosphere_molar_mass_kg_mol": atmosphere_molar_mass,
        "atmosphere_cp_j_kg_k": atmosphere_cp,
        "unique_quota": 4,
        "require_life": bool(earth_profile),
        "preferred_solvent_id": "H2O" if earth_profile else None,
        "world_generation_profile": "earth_familiar_bulk_environment" if earth_profile else "unbiased",
        "world_generation_profile_completeness": profile_completeness,
        "biosphere_design_bias": biosphere_design_bias,
        "formation": {
            "system_id": system.system_id,
            "formation_model": system.model,
            "formation_stage": planet.formation_stage,
            "formation_mass_fraction": float(planet.formation_mass_fraction),
            "disk_lifetime_myr": float(system.disk["lifetime_myr"]),
            "disk_solid_mass_earth": float(system.disk["solid_mass_earth"]),
            "snow_line_au": snow_line,
        },
        "provenance": {
            "configuration_mode": "population_generated",
            "scenario_template": None,
            "world_generation_profile": "earth_familiar_bulk_environment" if earth_profile else "unbiased",
            "world_generation_profile_status": "partial_bulk_environmental_profile" if earth_profile else "unbiased_sampling",
            "world_generation_profile_completeness": profile_completeness,
            "biosphere_design_bias": biosphere_design_bias,
            "properties": {
                "star.mass_solar": "sampled_stellar_population_prior",
                "star.luminosity_solar": "derived_main_sequence_mass_luminosity_proxy",
                "star.uv_radiation": "assumed_age_mass_activity_proxy_at_1_au",
                "star.uv_radiation_reference_au": "explicit_1_au_reference_for_inverse_square_scaling",
                "star.flare_activity": "assumed_age_mass_activity_proxy",
                "planet.mass_earth": "disk_growth_and_merger_model",
                "planet.radius_earth": "provisional_mass_radius_proxy",
                "planet.orbital_au": "disk_annulus_and_migration_model",
                "planet.axial_tilt_deg": "earth_familiar_conditional_obliquity_prior" if earth_profile else "sampled_isotropic_spin_orientation",
                "planet.core_heat_index": "assumed_reduced_order_interior_proxy",
                "planet.atm_pressure_atm": "earth_familiar_conditional_atmospheric_prior" if earth_profile else "assumed_volatile_retention_proxy",
                "planet.element_abundances": "module0_cosmic_abundance_relative_inventory_proxy",
                "cycle_triggers.rotation_hours": "earth_familiar_conditional_rotation_prior" if earth_profile else "sampled_spin_prior",
                "cycle_triggers.has_moon": "not_modelled_no_moon_assumed",
                "albedo": "earth_familiar_conditional_albedo_prior" if earth_profile else "sampled_broad_surface_albedo_prior",
                "atmosphere_molar_mass_kg_mol": "sampled_atmosphere_composition_proxy",
                "atmosphere_cp_j_kg_k": "sampled_atmosphere_heat_capacity_proxy",
            },
            "limitations": [
                "Module 0 cosmic_abundance is a relative catalog index, not a calibrated stellar abundance table.",
                "Element and solvent inventory is a coarse proxy; stoichiometric condensation chemistry is not solved.",
                "Satellite formation and atmospheric escape are not modelled.",
                "Atmosphere, albedo, spin and interior values are assumptions or broad priors, not observations.",
            ],
        },
    }
