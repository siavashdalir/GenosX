"""Reduced-order two-reservoir planetary thermal evolution.

The model explicitly tracks mantle/core sensible heat, radiogenic and tidal
input, core-mantle exchange and surface convective loss. Parameters are broad
Earth-reference engineering priors, not a mantle-convection calculation.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
import math
from typing import Any


MYR_SECONDS = 1.0e6 * 365.25 * 86400.0
EARTH_REFERENCE_MANTLE_TEMPERATURE_K = 1600.0
EARTH_REFERENCE_SURFACE_HEAT_FLUX_W_M2 = 0.08
EARTH_REFERENCE_TEMPERATURE_FLOOR_K = 250.0


@dataclass(frozen=True, slots=True)
class ThermalState:
    """Internal solver state; age_myr is elapsed time since formation."""
    age_myr: float
    mantle_temperature_K: float
    core_temperature_K: float
    radiogenic_power_w: float
    tidal_power_w: float
    core_mantle_exchange_power_w: float
    secular_cooling_power_w: float
    surface_heat_flux_w_m2: float
    melt_fraction_proxy: float
    dynamo_proxy: float
    energy_budget_residual_w: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def evolve_thermal_history(
    *,
    mass_kg: float,
    radius_m: float,
    age_myr: float,
    initial_mantle_temperature_K: float = 2200.0,
    initial_core_temperature_K: float = 4800.0,
    radiogenic_power_w: float = 6.0e13,
    radiogenic_half_life_myr: float = 3000.0,
    tidal_power_w: float = 0.0,
    mantle_heat_capacity_j_kg_k: float = 1200.0,
    core_heat_capacity_j_kg_k: float = 800.0,
    mantle_mass_fraction: float = 0.67,
    core_radius_fraction: float = 0.55,
    reference_surface_heat_flux_w_m2: float = EARTH_REFERENCE_SURFACE_HEAT_FLUX_W_M2,
    reference_mantle_temperature_K: float = EARTH_REFERENCE_MANTLE_TEMPERATURE_K,
    cooling_exponent: float = 2.0,
    core_mantle_conductance_w_m2_k: float = 1.0e-6,
    step_myr: float = 10.0,
    convective_cooling_coefficient: float | None = None,
) -> list[ThermalState]:
    """Integrate a stable explicit two-reservoir heat-budget model.

    convective_cooling_coefficient is a deprecated compatibility alias for
    reference_surface_heat_flux_w_m2. Cooling is calibrated as a surface
    heat-flux law at the Earth-reference mantle temperature. Core-mantle
    exchange is signed, so heat can flow in either direction.
    """
    if mass_kg <= 0 or radius_m <= 0 or age_myr < 0 or step_myr <= 0:
        raise ValueError("mass/radius/step must be positive and age non-negative")
    if not 0.0 < mantle_mass_fraction < 1.0:
        raise ValueError("mantle_mass_fraction must be between zero and one")
    if not 0.0 < core_radius_fraction < 1.0:
        raise ValueError("core_radius_fraction must be between zero and one")
    if radiogenic_power_w < 0 or tidal_power_w < 0 or radiogenic_half_life_myr <= 0:
        raise ValueError("heat sources must be non-negative and half-life positive")
    if reference_surface_heat_flux_w_m2 <= 0 or reference_mantle_temperature_K <= EARTH_REFERENCE_TEMPERATURE_FLOOR_K:
        raise ValueError("thermal reference values are invalid")
    if cooling_exponent <= 0 or core_mantle_conductance_w_m2_k < 0:
        raise ValueError("cooling exponent/conductance are invalid")
    if convective_cooling_coefficient is not None:
        if convective_cooling_coefficient <= 0:
            raise ValueError("legacy convective cooling coefficient must be positive")
        reference_surface_heat_flux_w_m2 = float(convective_cooling_coefficient)

    mantle_mass = mass_kg * mantle_mass_fraction
    core_mass = mass_kg - mantle_mass
    mantle_capacity = mantle_mass * mantle_heat_capacity_j_kg_k
    core_capacity = core_mass * core_heat_capacity_j_kg_k
    area = 4.0 * math.pi * radius_m**2
    core_mantle_boundary_area = 4.0 * math.pi * (radius_m * core_radius_fraction) ** 2
    mantle_t = float(initial_mantle_temperature_K)
    core_t = float(initial_core_temperature_K)
    if min(mantle_t, core_t, mantle_capacity, core_capacity) <= 0:
        raise ValueError("initial temperatures and heat capacities must be positive")

    n_steps = 0 if age_myr == 0 else max(1, math.ceil(age_myr / step_myr))
    dt_myr = age_myr / n_steps if n_steps else 0.0
    seconds = dt_myr * MYR_SECONDS
    states: list[ThermalState] = []
    last_residual_w = 0.0

    def cooling_power(temperature_k: float) -> float:
        excess = max(0.0, temperature_k - EARTH_REFERENCE_TEMPERATURE_FLOOR_K)
        reference_excess = reference_mantle_temperature_K - EARTH_REFERENCE_TEMPERATURE_FLOOR_K
        flux = reference_surface_heat_flux_w_m2 * (excess / reference_excess) ** cooling_exponent
        return flux * area

    for index in range(n_steps + 1):
        elapsed = index * dt_myr
        decay = 0.5 ** (elapsed / radiogenic_half_life_myr)
        radiogenic = radiogenic_power_w * decay
        cooling = cooling_power(mantle_t)
        exchange = (
            (core_t - mantle_t)
            * core_mantle_boundary_area
            * core_mantle_conductance_w_m2_k
        )
        melt = max(0.0, min(1.0, (mantle_t - 1200.0) / 1400.0))
        dynamo = max(0.0, min(1.0, (core_t - mantle_t - 300.0) / 2500.0))
        states.append(ThermalState(
            age_myr=elapsed,
            mantle_temperature_K=mantle_t,
            core_temperature_K=core_t,
            radiogenic_power_w=radiogenic,
            tidal_power_w=tidal_power_w,
            core_mantle_exchange_power_w=exchange,
            secular_cooling_power_w=cooling,
            surface_heat_flux_w_m2=cooling / area,
            melt_fraction_proxy=melt,
            dynamo_proxy=dynamo,
            energy_budget_residual_w=last_residual_w,
        ))
        if index == n_steps:
            break

        mantle_before, core_before = mantle_t, core_t
        mantle_input = radiogenic + tidal_power_w + exchange - cooling
        core_input = -exchange
        mantle_t += mantle_input * seconds / mantle_capacity
        core_t += core_input * seconds / core_capacity
        if not all(math.isfinite(x) and 100.0 <= x <= 8000.0 for x in (mantle_t, core_t)):
            raise ValueError("thermal integration left the supported positive-temperature domain")
        actual_energy_change = (
            mantle_capacity * (mantle_t - mantle_before)
            + core_capacity * (core_t - core_before)
        )
        expected_energy_change = (radiogenic + tidal_power_w - cooling) * seconds
        last_residual_w = (actual_energy_change - expected_energy_change) / seconds if seconds else 0.0

    return states
