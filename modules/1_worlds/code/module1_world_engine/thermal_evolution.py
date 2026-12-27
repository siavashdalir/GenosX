"""Reduced-order planetary thermal evolution with explicit energy terms."""
from __future__ import annotations

from dataclasses import dataclass, asdict
import math
from typing import Any


@dataclass(frozen=True, slots=True)
class ThermalState:
    """Internal solver state; ``age_myr`` is elapsed time since formation."""
    age_myr: float
    mantle_temperature_K: float
    core_temperature_K: float
    radiogenic_power_w: float
    tidal_power_w: float
    secular_cooling_power_w: float
    surface_heat_flux_w_m2: float
    melt_fraction_proxy: float
    dynamo_proxy: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def evolve_thermal_history(
    *,
    mass_kg: float,
    radius_m: float,
    age_myr: float,
    initial_mantle_temperature_K: float = 2200.0,
    initial_core_temperature_K: float = 5000.0,
    radiogenic_power_w: float = 2.0e13,
    radiogenic_half_life_myr: float = 2000.0,
    tidal_power_w: float = 0.0,
    mantle_heat_capacity_j_kg_k: float = 1200.0,
    core_heat_capacity_j_kg_k: float = 800.0,
    mantle_mass_fraction: float = 0.67,
    convective_cooling_coefficient: float = 1.2e-8,
    step_myr: float = 10.0,
) -> list[ThermalState]:
    """Integrate a transparent lumped heat-budget model using explicit steps.

    Defaults are broad Earth-like engineering assumptions. Production runs must
    replace them with composition/pressure-dependent values from Module 0 and
    uncertainty distributions. This is not a mantle-convection solver.
    """
    if mass_kg <= 0 or radius_m <= 0 or age_myr < 0 or step_myr <= 0:
        raise ValueError("mass/radius/step must be positive and age non-negative")
    mantle_mass = mass_kg * mantle_mass_fraction
    core_mass = mass_kg - mantle_mass
    area = 4.0 * math.pi * radius_m**2
    mantle_heat_capacity = max(1.0, mantle_mass * mantle_heat_capacity_j_kg_k)
    core_heat_capacity = max(1.0, core_mass * core_heat_capacity_j_kg_k)
    mantle_t = initial_mantle_temperature_K
    core_t = initial_core_temperature_K
    states: list[ThermalState] = []
    n = max(1, math.ceil(age_myr / step_myr))
    dt_myr = age_myr / n if n else 0.0
    seconds = dt_myr * 1.0e6 * 365.25 * 86400.0
    for i in range(n + 1):
        t = i * dt_myr
        decay = 0.5 ** (t / max(radiogenic_half_life_myr, 1e-9))
        rad = radiogenic_power_w * decay
        # Convective heat loss scales with super-solidus excess; coefficient is calibrated.
        cooling = max(0.0, convective_cooling_coefficient * area * max(mantle_t - 250.0, 0.0)**1.25)
        core_mantle_exchange = max(0.0, (core_t - mantle_t) * area * 2.0e-4)
        net_mantle = rad + tidal_power_w + core_mantle_exchange - cooling
        if i < n:
            mantle_t += net_mantle * seconds / mantle_heat_capacity
            core_t -= core_mantle_exchange * seconds / core_heat_capacity
            mantle_t = max(100.0, min(6000.0, mantle_t))
            core_t = max(100.0, min(8000.0, core_t))
        melt = max(0.0, min(1.0, (mantle_t - 1200.0) / 1400.0))
        dynamo = max(0.0, min(1.0, (core_t - mantle_t - 300.0) / 2500.0))
        states.append(ThermalState(
            age_myr=t, mantle_temperature_K=mantle_t,
            core_temperature_K=core_t, radiogenic_power_w=rad,
            tidal_power_w=tidal_power_w, secular_cooling_power_w=cooling,
            surface_heat_flux_w_m2=cooling / area, melt_fraction_proxy=melt,
            dynamo_proxy=dynamo,
        ))
    return states
