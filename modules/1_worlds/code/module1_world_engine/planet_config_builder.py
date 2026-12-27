"""Build unbiased population-mode world configs from generated system properties.

This builder deliberately does not load or inherit a scenario JSON. Properties
not solved by the reduced-order formation model are sampled from explicit,
versioned assumptions and recorded as such. Module 0 cosmic-abundance values
are used only as a relative inventory proxy, not as measured planet chemistry.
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


def build_planet_config(
    *,
    planet: Any,
    system: Any,
    root_seed: int,
    server_id: str,
    snapshot: Any,
    world_profile: str | None = None,
) -> dict[str, Any]:
    """Construct a complete Module 1 config without an Earth/scenario template."""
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

    # The ordinary population uses broad priors. The Earth-analogue profile
    # narrows only uncertain climate/spin priors after stellar flux, orbit,
    # planet mass/radius and pressure have passed physical selection limits.
    if world_profile == "earth_analogue":
        axial_tilt = _clip(rng.gauss(23.44, 4.0), 10.0, 35.0)
        rotation_hours = _clip(rng.lognormvariate(math.log(24.0), 0.12), 18.0, 30.0)
        albedo = _clip(rng.gauss(0.30, 0.04), 0.22, 0.38)
        atmosphere_molar_mass = _clip(rng.gauss(0.02897, 0.002), 0.025, 0.034)
        atmosphere_cp = _clip(rng.gauss(1004.0, 60.0), 850.0, 1150.0)
    else:
        # Isotropic spin-axis orientation: cos(obliquity) is sampled uniformly.
        axial_tilt = math.degrees(math.acos(rng.uniform(-1.0, 1.0)))
        rotation_hours = _clip(rng.lognormvariate(math.log(18.0), 0.55), 3.0, 120.0)
        albedo = rng.uniform(0.10, 0.60)
        atmosphere_molar_mass = rng.uniform(0.018, 0.044)
        atmosphere_cp = rng.uniform(700.0, 1500.0)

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
            "atm_pressure_atm": float(planet.atm_pressure_atm),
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
        "require_life": False,
        "world_profile": world_profile or "unbiased_population",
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
            "world_profile": world_profile or "unbiased_population",
            "world_profile_semantics": (
                "Earth-like target narrows uncertain spin/climate priors only; "
                "does not overwrite formation-derived mass, radius, orbit, star or pressure."
                if world_profile == "earth_analogue"
                else "No targeted world profile applied."
            ),
            "properties": {
                "star.mass_solar": "sampled_stellar_population_prior",
                "star.luminosity_solar": "derived_main_sequence_mass_luminosity_proxy",
                "star.uv_radiation": "assumed_age_mass_activity_proxy_at_1_au",
                "star.uv_radiation_reference_au": "explicit_1_au_reference_for_inverse_square_scaling",
                "star.flare_activity": "assumed_age_mass_activity_proxy",
                "planet.mass_earth": "disk_growth_and_merger_model",
                "planet.radius_earth": "provisional_mass_radius_proxy",
                "planet.orbital_au": "disk_annulus_and_migration_model",
                "planet.axial_tilt_deg": "sampled_isotropic_spin_orientation",
                "planet.core_heat_index": "assumed_reduced_order_interior_proxy",
                "planet.atm_pressure_atm": "assumed_volatile_retention_proxy",
                "planet.element_abundances": "module0_cosmic_abundance_relative_inventory_proxy",
                "cycle_triggers.rotation_hours": "sampled_spin_prior",
                "cycle_triggers.has_moon": "not_modelled_no_moon_assumed",
                "albedo": "sampled_broad_surface_albedo_prior",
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
