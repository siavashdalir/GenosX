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


class MissingGravityInputsError(ValueError):
    """Required physical inputs are absent; missing values are never defaulted to zero."""

    def __init__(self, missing_inputs: tuple[str, ...]):
        self.missing_inputs = tuple(sorted(set(missing_inputs)))
        super().__init__("Missing required gravity/atmosphere inputs: " + ", ".join(self.missing_inputs))


@dataclass(frozen=True, slots=True)
class GravityUncertainty:
    mass_sigma_kg: float = 0.0
    radius_sigma_m: float = 0.0
    temperature_sigma_k: float = 0.0
    molar_mass_sigma_kg_mol: float = 0.0
    column_mass_sigma_kg_m2: float = 0.0
    mass_radius_covariance_kg_m: float = 0.0
    temperature_molar_mass_covariance_k_kg_mol: float = 0.0


@dataclass(frozen=True, slots=True)
class HydrostaticProfile:
    surface_gravity_m_s2: float
    gravity_sigma_m_s2: float
    scale_height_m: float
    scale_height_sigma_m: float
    surface_pressure_pa: float
    surface_pressure_sigma_pa: float
    pressure_by_altitude_pa: tuple[tuple[float, float], ...]
    pressure_sigma_by_altitude_pa: tuple[tuple[float, float], ...]
    assumption: str = "fixed_atmospheric_column_mass_isothermal_ideal_gas"


def _positive(name: str, value: float | None) -> float:
    if value is None:
        raise MissingGravityInputsError((name,))
    try:
        value = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a finite positive number") from exc
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be finite and positive")
    return value


def calculate_surface_gravity(
    *, mass_kg: float | None = None, radius_m: float | None = None,
    mass_sigma_kg: float = 0.0, radius_sigma_m: float = 0.0,
    mass_radius_covariance_kg_m: float = 0.0,
) -> tuple[float, float]:
    """Return g=GM/R² with first-order uncertainty and optional M-R covariance."""
    missing = tuple(name for name, value in (("mass_kg", mass_kg), ("radius_m", radius_m)) if value is None)
    if missing:
        raise MissingGravityInputsError(missing)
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
    covariance = float(mass_radius_covariance_kg_m)
    if not math.isfinite(covariance) or abs(covariance) > mass_sigma * radius_sigma:
        raise ValueError("mass-radius covariance must be finite and satisfy the covariance bound")
    gravity = GRAVITATIONAL_CONSTANT_M3_KG_S2 * mass / radius**2
    relative_variance = (
        (mass_sigma / mass) ** 2 + (2.0 * radius_sigma / radius) ** 2
        - 4.0 * covariance / (mass * radius)
    )
    if relative_variance < -1e-14:
        raise ValueError("mass-radius covariance produces a negative gravity variance")
    return gravity, gravity * math.sqrt(max(0.0, relative_variance))


def fixed_column_isothermal_profile(
    *, mass_kg: float | None = None, radius_m: float | None = None, temperature_k: float | None = None,
    mean_molar_mass_kg_mol: float | None = None, atmospheric_column_mass_kg_m2: float | None = None,
    altitudes_m: tuple[float, ...] | list[float],
    uncertainty: GravityUncertainty | None = None,
) -> HydrostaticProfile:
    """Compute an isothermal ideal-gas profile under fixed atmospheric column mass.

    P(0)=column_mass*g and P(z)=P(0)*exp(-z/H), H=R*T/(mu*g).
    First-order propagation includes declared mass-radius and temperature-molar-mass
    covariance pairs. Cross-covariance between those pairs and column mass is omitted.
    Pressure uncertainty is evaluated at each requested altitude.
    """
    required = (
        ("mass_kg", mass_kg), ("radius_m", radius_m), ("temperature_k", temperature_k),
        ("mean_molar_mass_kg_mol", mean_molar_mass_kg_mol),
        ("atmospheric_column_mass_kg_m2", atmospheric_column_mass_kg_m2),
    )
    missing = tuple(name for name, value in required if value is None)
    if missing:
        raise MissingGravityInputsError(missing)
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
        mass_radius_covariance_kg_m=u.mass_radius_covariance_kg_m,
    )
    for name, sigma, mean in (
        ("temperature_sigma_k", u.temperature_sigma_k, temperature),
        ("molar_mass_sigma_kg_mol", u.molar_mass_sigma_kg_mol, molar_mass),
        ("column_mass_sigma_kg_m2", u.column_mass_sigma_kg_m2, column),
    ):
        if not math.isfinite(float(sigma)) or sigma < 0 or sigma > mean:
            raise ValueError(f"{name} must be finite, non-negative and no greater than its mean")
    temperature_molar_covariance = float(u.temperature_molar_mass_covariance_k_kg_mol)
    if (
        not math.isfinite(temperature_molar_covariance)
        or abs(temperature_molar_covariance) > u.temperature_sigma_k * u.molar_mass_sigma_kg_mol
    ):
        raise ValueError("temperature-molar-mass covariance must be finite and satisfy the covariance bound")
    scale_height = MOLAR_GAS_CONSTANT_J_MOL_K * temperature / (molar_mass * gravity)
    relative_thermal_variance = (
        (u.temperature_sigma_k / temperature) ** 2
        + (u.molar_mass_sigma_kg_mol / molar_mass) ** 2
        - 2.0 * temperature_molar_covariance / (temperature * molar_mass)
    )
    if relative_thermal_variance < -1e-14:
        raise ValueError("temperature-molar-mass covariance produces a negative variance")
    relative_h_variance = max(0.0, relative_thermal_variance) + (gravity_sigma / gravity) ** 2
    surface_pressure = column * gravity
    relative_p0_variance = (
        (u.column_mass_sigma_kg_m2 / column) ** 2
        + (gravity_sigma / gravity) ** 2
    )
    pressure_rows = tuple(
        (z, surface_pressure * math.exp(-z / scale_height)) for z in heights
    )
    pressure_sigma_rows = []
    for z, pressure in pressure_rows:
        z_over_h = z / scale_height
        relative_pressure_variance = (
            (u.column_mass_sigma_kg_m2 / column) ** 2
            + (1.0 - z_over_h) ** 2 * (gravity_sigma / gravity) ** 2
            + z_over_h**2 * max(0.0, relative_thermal_variance)
        )
        pressure_sigma_rows.append((z, pressure * math.sqrt(max(0.0, relative_pressure_variance))))
    return HydrostaticProfile(
        surface_gravity_m_s2=gravity,
        gravity_sigma_m_s2=gravity_sigma,
        scale_height_m=scale_height,
        scale_height_sigma_m=scale_height * math.sqrt(relative_h_variance),
        surface_pressure_pa=surface_pressure,
        surface_pressure_sigma_pa=surface_pressure * math.sqrt(relative_p0_variance),
        pressure_by_altitude_pa=pressure_rows,
        pressure_sigma_by_altitude_pa=tuple(pressure_sigma_rows),
    )
