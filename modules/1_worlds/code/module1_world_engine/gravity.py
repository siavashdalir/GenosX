"""Bounded Newtonian gravity and fixed-column isothermal hydrostatic proof.

This module intentionally does not model atmospheric escape, condensation,
outgassing, composition evolution, rotation, oblateness, or local topography.
The hydrostatic branch holds atmospheric column mass fixed.
"""
from __future__ import annotations

from dataclasses import dataclass
import math

GRAVITATIONAL_CONSTANT_M3_KG_S2 = 6.67430e-11
MOLAR_GAS_CONSTANT_J_MOL_K = 8.314462618


@dataclass(frozen=True, slots=True)
class GravityUncertainty:
    mass_sigma_kg: float = 0.0
    radius_sigma_m: float = 0.0
    temperature_sigma_k: float = 0.0
    molar_mass_sigma_kg_mol: float = 0.0
    column_mass_sigma_kg_m2: float = 0.0


@dataclass(frozen=True, slots=True)
class HydrostaticProfile:
    surface_gravity_m_s2: float
    gravity_sigma_m_s2: float
    scale_height_m: float
    scale_height_sigma_m: float
    surface_pressure_pa: float
    surface_pressure_sigma_pa: float
    pressure_by_altitude_pa: tuple[tuple[float, float], ...]
    assumption: str = "fixed_atmospheric_column_mass_isothermal_ideal_gas"


def _positive(name: str, value: float) -> float:
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be finite and positive")
    return value


def calculate_surface_gravity(
    *, mass_kg: float, radius_m: float,
    mass_sigma_kg: float = 0.0, radius_sigma_m: float = 0.0,
) -> tuple[float, float]:
    """Return g=GM/R² and independent first-order standard uncertainty."""
    mass = _positive("mass_kg", mass_kg)
    radius = _positive("radius_m", radius_m)
    mass_sigma = float(mass_sigma_kg)
    radius_sigma = float(radius_sigma_m)
    if not math.isfinite(mass_sigma) or not math.isfinite(radius_sigma):
        raise ValueError("input uncertainties must be finite")
    if mass_sigma < 0 or radius_sigma < 0:
        raise ValueError("input uncertainties cannot be negative")
    if mass_sigma > mass or radius_sigma > radius:
        raise ValueError("input standard uncertainties cannot exceed their positive means")
    gravity = GRAVITATIONAL_CONSTANT_M3_KG_S2 * mass / radius**2
    relative_variance = (mass_sigma / mass) ** 2 + (2.0 * radius_sigma / radius) ** 2
    return gravity, gravity * math.sqrt(relative_variance)


def fixed_column_isothermal_profile(
    *, mass_kg: float, radius_m: float, temperature_k: float,
    mean_molar_mass_kg_mol: float, atmospheric_column_mass_kg_m2: float,
    altitudes_m: tuple[float, ...] | list[float],
    uncertainty: GravityUncertainty | None = None,
) -> HydrostaticProfile:
    """Compute an isothermal ideal-gas profile under fixed atmospheric column mass.

    P(0)=column_mass*g and P(z)=P(0)*exp(-z/H), H=R*T/(mu*g).
    Uncertainties are independent first-order propagation; covariance is omitted.
    """
    temperature = _positive("temperature_k", temperature_k)
    molar_mass = _positive("mean_molar_mass_kg_mol", mean_molar_mass_kg_mol)
    column = _positive("atmospheric_column_mass_kg_m2", atmospheric_column_mass_kg_m2)
    heights = tuple(float(z) for z in altitudes_m)
    if any(not math.isfinite(z) or z < 0 for z in heights):
        raise ValueError("altitudes must be finite and non-negative")
    u = uncertainty or GravityUncertainty()
    gravity, gravity_sigma = calculate_surface_gravity(
        mass_kg=mass_kg, radius_m=radius_m,
        mass_sigma_kg=u.mass_sigma_kg, radius_sigma_m=u.radius_sigma_m,
    )
    for name, sigma, mean in (
        ("temperature_sigma_k", u.temperature_sigma_k, temperature),
        ("molar_mass_sigma_kg_mol", u.molar_mass_sigma_kg_mol, molar_mass),
        ("column_mass_sigma_kg_m2", u.column_mass_sigma_kg_m2, column),
    ):
        if not math.isfinite(float(sigma)) or sigma < 0 or sigma > mean:
            raise ValueError(f"{name} must be finite, non-negative and no greater than its mean")
    scale_height = MOLAR_GAS_CONSTANT_J_MOL_K * temperature / (molar_mass * gravity)
    relative_h_variance = (
        (u.temperature_sigma_k / temperature) ** 2
        + (u.molar_mass_sigma_kg_mol / molar_mass) ** 2
        + (gravity_sigma / gravity) ** 2
    )
    surface_pressure = column * gravity
    relative_p0_variance = (
        (u.column_mass_sigma_kg_m2 / column) ** 2
        + (gravity_sigma / gravity) ** 2
    )
    return HydrostaticProfile(
        surface_gravity_m_s2=gravity,
        gravity_sigma_m_s2=gravity_sigma,
        scale_height_m=scale_height,
        scale_height_sigma_m=scale_height * math.sqrt(relative_h_variance),
        surface_pressure_pa=surface_pressure,
        surface_pressure_sigma_pa=surface_pressure * math.sqrt(relative_p0_variance),
        pressure_by_altitude_pa=tuple(
            (z, surface_pressure * math.exp(-z / scale_height)) for z in heights
        ),
    )
