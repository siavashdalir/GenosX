"""Bounded Newtonian gravity and fixed-column isothermal hydrostatic proof.

This module intentionally does not model atmospheric escape, condensation,
outgassing, composition evolution, rotation, oblateness, or local topography.
The hydrostatic branch holds atmospheric column mass fixed.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Literal

GRAVITATIONAL_CONSTANT_M3_KG_S2 = 6.67430e-11
MOLAR_GAS_CONSTANT_J_MOL_K = 8.314462618


class MissingGravityInputsError(ValueError):
    """Required physical inputs are absent; missing values are never defaulted to zero."""

    def __init__(self, missing_inputs: tuple[str, ...]):
        self.missing_inputs = tuple(sorted(set(missing_inputs)))
        super().__init__("Missing required gravity/atmosphere inputs: " + ", ".join(self.missing_inputs))


UncertaintyStatus = Literal["complete", "assumed_exact", "partial", "unavailable"]


@dataclass(frozen=True, slots=True)
class GravityUncertainty:
    """Input standard uncertainties; None means unknown, while 0.0 means exact by declaration.

    Covariance terms may be supplied explicitly. Any covariance not supplied is
    treated as zero only when assume_independent_inputs=True.
    """
    mass_sigma_kg: float | None = None
    radius_sigma_m: float | None = None
    temperature_sigma_k: float | None = None
    molar_mass_sigma_kg_mol: float | None = None
    column_mass_sigma_kg_m2: float | None = None
    mass_radius_covariance_kg_m: float | None = None
    temperature_molar_mass_covariance_k_kg_mol: float | None = None
    assume_independent_inputs: bool = False


@dataclass(frozen=True, slots=True)
class HydrostaticProfile:
    surface_gravity_m_s2: float
    gravity_sigma_m_s2: float | None
    scale_height_m: float
    scale_height_sigma_m: float | None
    surface_pressure_pa: float
    surface_pressure_sigma_pa: float | None
    pressure_by_altitude_pa: tuple[tuple[float, float], ...]
    pressure_sigma_by_altitude_pa: tuple[tuple[float, float | None], ...]
    assumption: str = "fixed_atmospheric_column_mass_isothermal_ideal_gas"
    uncertainty_status: UncertaintyStatus = "unavailable"
    uncertainty_notes: tuple[str, ...] = ()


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
    mass_sigma_kg: float | None = None, radius_sigma_m: float | None = None,
    mass_radius_covariance_kg_m: float | None = None,
    assume_independent_inputs: bool = False,
) -> tuple[float, float | None]:
    """Return g=GM/R² and sigma only when input uncertainty is adequately declared.

    Missing standard uncertainties return None rather than a misleading zero.
    If both sigmas are supplied, a missing covariance is treated as zero only when
    independence is explicitly declared. A supplied covariance is used directly.
    """
    missing = tuple(name for name, value in (("mass_kg", mass_kg), ("radius_m", radius_m)) if value is None)
    if missing:
        raise MissingGravityInputsError(missing)
    mass = _positive("mass_kg", mass_kg)
    radius = _positive("radius_m", radius_m)
    gravity = GRAVITATIONAL_CONSTANT_M3_KG_S2 * mass / radius**2

    for name, sigma, mean in (
        ("mass_sigma_kg", mass_sigma_kg, mass),
        ("radius_sigma_m", radius_sigma_m, radius),
    ):
        if sigma is not None:
            value = float(sigma)
            if not math.isfinite(value) or value < 0 or value > mean:
                raise ValueError(f"{name} must be finite, non-negative and no greater than its mean")

    if mass_sigma_kg is None or radius_sigma_m is None:
        if mass_radius_covariance_kg_m is not None:
            raise ValueError("mass-radius covariance requires both standard uncertainties")
        return gravity, None

    mass_sigma = float(mass_sigma_kg)
    radius_sigma = float(radius_sigma_m)
    covariance = mass_radius_covariance_kg_m
    if covariance is None:
        if not assume_independent_inputs:
            return gravity, None
        covariance = 0.0
    covariance = float(covariance)
    if not math.isfinite(covariance) or abs(covariance) > mass_sigma * radius_sigma:
        raise ValueError("mass-radius covariance must be finite and satisfy the covariance bound")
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
    sigma_values = {
        "mass_sigma_kg": u.mass_sigma_kg,
        "radius_sigma_m": u.radius_sigma_m,
        "temperature_sigma_k": u.temperature_sigma_k,
        "molar_mass_sigma_kg_mol": u.molar_mass_sigma_kg_mol,
        "column_mass_sigma_kg_m2": u.column_mass_sigma_kg_m2,
    }
    means = {
        "mass_sigma_kg": _positive("mass_kg", mass_kg),
        "radius_sigma_m": _positive("radius_m", radius_m),
        "temperature_sigma_k": temperature,
        "molar_mass_sigma_kg_mol": molar_mass,
        "column_mass_sigma_kg_m2": column,
    }
    for name, sigma in sigma_values.items():
        if sigma is not None:
            value = float(sigma)
            if not math.isfinite(value) or value < 0 or value > means[name]:
                raise ValueError(f"{name} must be finite, non-negative and no greater than its mean")

    covariance_pairs = (
        ("mass_sigma_kg", "radius_sigma_m", u.mass_radius_covariance_kg_m,
         "mass-radius covariance"),
        ("temperature_sigma_k", "molar_mass_sigma_kg_mol",
         u.temperature_molar_mass_covariance_k_kg_mol,
         "temperature-molar-mass covariance"),
    )
    for first, second, covariance, label in covariance_pairs:
        if covariance is not None:
            if sigma_values[first] is None or sigma_values[second] is None:
                raise ValueError(f"{label} requires both standard uncertainties")
            covariance = float(covariance)
            if (
                not math.isfinite(covariance)
                or abs(covariance) > float(sigma_values[first]) * float(sigma_values[second])
            ):
                raise ValueError(f"{label} must be finite and satisfy the covariance bound")

    missing_sigmas = tuple(name for name, value in sigma_values.items() if value is None)
    all_sigmas_known = not missing_sigmas
    any_sigmas_known = any(value is not None for value in sigma_values.values())
    if not any_sigmas_known:
        uncertainty_status: UncertaintyStatus = "unavailable"
        uncertainty_notes = (
            "No input standard uncertainties were supplied; derived uncertainty is unavailable, not zero.",
        )
    elif not all_sigmas_known:
        uncertainty_status = "partial"
        uncertainty_notes = (
            "Missing input standard uncertainties: " + ", ".join(missing_sigmas) + ".",
        )
    elif not u.assume_independent_inputs:
        uncertainty_status = "partial"
        uncertainty_notes = (
            "Cross-input covariance is not fully declared; derived uncertainty estimates are withheld. "
            "Set assume_independent_inputs=True only when independence is an explicit modeling assumption.",
        )
    elif all(float(value) == 0.0 for value in sigma_values.values()):
        uncertainty_status = "assumed_exact"
        uncertainty_notes = (
            "All input standard uncertainties were explicitly declared as zero; unspecified covariance terms are assumed zero.",
        )
    else:
        uncertainty_status = "complete"
        uncertainty_notes = (
            "All input standard uncertainties were supplied; unspecified covariance terms are zero under the explicit independence assumption.",
        )

    uncertainty_is_usable = uncertainty_status in {"complete", "assumed_exact"}
    if uncertainty_is_usable:
        gravity, gravity_sigma_value = calculate_surface_gravity(
            mass_kg=mass_kg, radius_m=radius_m,
            mass_sigma_kg=u.mass_sigma_kg, radius_sigma_m=u.radius_sigma_m,
            mass_radius_covariance_kg_m=u.mass_radius_covariance_kg_m,
            assume_independent_inputs=u.assume_independent_inputs,
        )
        gravity_sigma: float | None = gravity_sigma_value
    else:
        gravity, _ = calculate_surface_gravity(mass_kg=mass_kg, radius_m=radius_m)
        gravity_sigma = None
    for name, sigma, mean in (
        ("temperature_sigma_k", u.temperature_sigma_k, temperature),
        ("molar_mass_sigma_kg_mol", u.molar_mass_sigma_kg_mol, molar_mass),
        ("column_mass_sigma_kg_m2", u.column_mass_sigma_kg_m2, column),
    ):
        if not math.isfinite(float(sigma)) or sigma < 0 or sigma > mean:
            raise ValueError(f"{name} must be finite, non-negative and no greater than its mean")
    scale_height = MOLAR_GAS_CONSTANT_J_MOL_K * temperature / (molar_mass * gravity)
    surface_pressure = column * gravity
    pressure_rows = tuple(
        (z, surface_pressure * math.exp(-z / scale_height)) for z in heights
    )

    scale_height_sigma: float | None = None
    surface_pressure_sigma: float | None = None
    pressure_sigma_rows: tuple[tuple[float, float | None], ...] = tuple(
        (z, None) for z, _ in pressure_rows
    )
    if uncertainty_is_usable:
        temperature_molar_covariance = (
            0.0 if u.temperature_molar_mass_covariance_k_kg_mol is None
            else float(u.temperature_molar_mass_covariance_k_kg_mol)
        )
        relative_thermal_variance = (
            (float(u.temperature_sigma_k) / temperature) ** 2
            + (float(u.molar_mass_sigma_kg_mol) / molar_mass) ** 2
            - 2.0 * temperature_molar_covariance / (temperature * molar_mass)
        )
        if relative_thermal_variance < -1e-14:
            raise ValueError("temperature-molar-mass covariance produces a negative variance")
        relative_h_variance = (
            max(0.0, relative_thermal_variance) + (float(gravity_sigma) / gravity) ** 2
        )
        relative_p0_variance = (
            (float(u.column_mass_sigma_kg_m2) / column) ** 2
            + (float(gravity_sigma) / gravity) ** 2
        )
        scale_height_sigma = scale_height * math.sqrt(relative_h_variance)
        surface_pressure_sigma = surface_pressure * math.sqrt(relative_p0_variance)
        sigma_rows = []
        for z, pressure in pressure_rows:
            z_over_h = z / scale_height
            relative_pressure_variance = (
                (float(u.column_mass_sigma_kg_m2) / column) ** 2
                + (1.0 - z_over_h) ** 2 * (float(gravity_sigma) / gravity) ** 2
                + z_over_h**2 * max(0.0, relative_thermal_variance)
            )
            sigma_rows.append((z, pressure * math.sqrt(max(0.0, relative_pressure_variance))))
        pressure_sigma_rows = tuple(sigma_rows)

    return HydrostaticProfile(
        surface_gravity_m_s2=gravity,
        gravity_sigma_m_s2=gravity_sigma,
        scale_height_m=scale_height,
        scale_height_sigma_m=scale_height_sigma,
        surface_pressure_pa=surface_pressure,
        surface_pressure_sigma_pa=surface_pressure_sigma,
        pressure_by_altitude_pa=pressure_rows,
        pressure_sigma_by_altitude_pa=pressure_sigma_rows,
        uncertainty_status=uncertainty_status,
        uncertainty_notes=uncertainty_notes,
    )
