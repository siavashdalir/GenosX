"""Orbital, radiative equilibrium, gravity, and magnetosphere solver."""

from __future__ import annotations

import math

from module1_world_engine.guards import MAX_KELVIN, MIN_KELVIN, clamp_finite
from module1_world_engine.models import PlanetaryGlobals, WorldInput


def solve_planetary_globals(world_input: WorldInput) -> PlanetaryGlobals:
    """Compute baseline planetary globals from validated WorldInput."""
    wi = world_input.clamped()
    star = wi.star
    planet = wi.planet
    trig = wi.cycle_triggers

    gravity_g = clamp_finite(
        planet.mass_earth / (planet.radius_earth ** 2),
        1e-3,
        100.0,
        1.0,
    )
    escape_velocity_factor = clamp_finite(
        math.sqrt(planet.mass_earth / planet.radius_earth),
        0.05,
        25.0,
        1.0,
    )

    # Radiative equilibrium temperature (Earth at 1 AU, 1 L_sun, bond albedo ~0.3 -> ~255 K)
    albedo = 0.30 if planet.atm_pressure_atm > 0.05 else 0.12
    flux_factor = (star.luminosity_solar * (1.0 - albedo) / (1.0 - 0.30)) ** 0.25
    radiative_eq_temp_k = clamp_finite(
        255.0 * flux_factor / math.sqrt(planet.orbital_au),
        MIN_KELVIN,
        MAX_KELVIN,
        255.0,
    )

    # Planetary dynamo magnetosphere scales with core heat, mass, and rotation rate
    spin_factor = clamp_finite(24.0 / max(trig.rotation_hours, 1.0), 0.05, 3.0, 1.0)
    raw_mag = planet.core_heat_index * math.sqrt(planet.mass_earth) * (spin_factor ** 0.5)
    magnetosphere_strength = clamp_finite(raw_mag, 0.0, 5.0, 0.0)

    return PlanetaryGlobals(
        gravity_g=gravity_g,
        escape_velocity_factor=escape_velocity_factor,
        base_surface_pressure_atm=planet.atm_pressure_atm,
        magnetosphere_strength=magnetosphere_strength,
        radiative_eq_temp_K=radiative_eq_temp_k,
        axial_tilt_deg=planet.axial_tilt_deg,
        rotation_hours=trig.rotation_hours,
        orbital_au=planet.orbital_au,
    )
