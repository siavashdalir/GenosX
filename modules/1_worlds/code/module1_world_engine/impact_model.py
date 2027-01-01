"""Probabilistic impact chronology and atmosphere-coupled entry model.

Rates are supplied as population-specific priors. This module never treats
Earth NEO recurrence intervals as universal planetary constants.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
import math
import random
from typing import Any, Mapping


@dataclass(frozen=True, slots=True)
class ImpactEvent:
    event_id: str
    age_myr: float
    diameter_m: float
    density_kg_m3: float
    velocity_m_s: float
    angle_deg: float
    kinetic_energy_j: float
    atmospheric_energy_fraction: float
    surface_energy_j: float
    airburst: bool
    crater_diameter_m: float
    source_prior_id: str
    uncertainty_note: str
    multiplicity: int = 1

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def earth_interval_prior(priors: Mapping[str, Any], diameter_m: float) -> float | None:
    """Log-log interpolate Earth-only interval anchors; return years or None."""
    rows = priors.get("earth_neo_impact_intervals", [])
    anchors: list[tuple[float, float]] = []
    for row in rows:
        lo, hi = row["diameter_m_range"]
        d = math.sqrt(float(lo) * float(hi))
        interval = row.get("mean_interval_years")
        if interval is None:
            a, b = row["mean_interval_years_range"]
            interval = math.sqrt(float(a) * float(b))
        anchors.append((d, float(interval)))
    anchors.sort()
    if len(anchors) < 2 or diameter_m <= 0:
        return None
    x = math.log(diameter_m)
    if x <= math.log(anchors[0][0]):
        a, b = anchors[0], anchors[1]
    elif x >= math.log(anchors[-1][0]):
        a, b = anchors[-2], anchors[-1]
    else:
        for a, b in zip(anchors, anchors[1:]):
            if math.log(a[0]) <= x <= math.log(b[0]):
                break
    fraction = (x - math.log(a[0])) / (math.log(b[0]) - math.log(a[0]))
    return math.exp(math.log(a[1]) + fraction * (math.log(b[1]) - math.log(a[1])))


def atmospheric_entry(
    diameter_m: float,
    density_kg_m3: float,
    velocity_m_s: float,
    angle_deg: float,
    surface_pressure_atm: float,
    gravity_m_s2: float,
    strength_pa: float,
) -> tuple[float, bool, float]:
    """Return deposited atmospheric energy fraction, airburst flag and residual energy.

    This is a transparent first-order screening model, not a replacement for
    fragment-resolved hydrocodes. Column mass, object strength and entry angle
    control energy deposition; calibrate against observed fireballs/entry models.
    """
    mass = math.pi / 6.0 * diameter_m**3 * density_kg_m3
    energy = 0.5 * mass * velocity_m_s**2
    column = max(0.0, surface_pressure_atm) * 101325.0 / max(gravity_m_s2, 0.1)
    ballistic_parameter = mass / max(math.pi * (diameter_m / 2.0)**2, 1e-9)
    path_factor = 1.0 / max(math.sin(math.radians(max(1.0, min(90.0, angle_deg)))), 0.05)
    attenuation = column * path_factor / max(ballistic_parameter * 18.0, 1.0)
    strength_factor = max(0.15, min(2.0, strength_pa / 1.0e6))
    deposition = 1.0 - math.exp(-attenuation / strength_factor)
    deposition = max(0.0, min(0.98, deposition))
    # Airburst is a classification of dominant energy deposition aloft.
    airburst = deposition >= 0.55 and diameter_m < 300.0
    return deposition, airburst, energy * (1.0 - deposition)


def sample_impact_events(
    *,
    priors: Mapping[str, Any],
    seed: int,
    planet_age_myr: float,
    radius_m: float,
    mass_kg: float,
    gravity_m_s2: float,
    surface_pressure_atm: float,
    population_multiplier: float = 1.0,
    diameter_bins_m: tuple[float, ...] = (25.0, 50.0, 140.0, 400.0, 1000.0, 10000.0),
    max_events_per_bin: int = 128,
    early_flux_amplitude: float = 8.0,
    early_flux_decay_myr: float = 100.0,
    late_flux_floor: float = 0.05,
    asteroid_density_kg_m3: tuple[float, float] = (1800.0, 3500.0),
    velocity_range_m_s: tuple[float, float] = (11000.0, 30000.0),
) -> list[ImpactEvent]:
    """Sample a Poisson impact history from Earth-calibrated size bins.

    Planetary cross-section and gravitational focusing scale the Earth rate.
    A caller must supply a system-specific population multiplier from its
    dynamical model. The Earth calibration is explicitly an extrapolation.
    """
    rng = random.Random(seed)
    years = max(0.0, planet_age_myr) * 1.0e6
    if max_events_per_bin < 1 or early_flux_amplitude < 0 or early_flux_decay_myr <= 0:
        raise ValueError("event cap/flux parameters are outside valid ranges")
    late_flux_floor = max(0.0, min(1.0, late_flux_floor))
    # The prior is the present-day normalization. Integrate an early decaying
    # bombardment component plus a late-time floor over the planet's age.
    tau = early_flux_decay_myr
    age = max(planet_age_myr, 0.0)
    decay_integral_myr = late_flux_floor * age + (1.0 - late_flux_floor) * tau * (1.0 - math.exp(-age / tau))
    flux_integral_myr = age + early_flux_amplitude * decay_integral_myr
    escape_velocity = math.sqrt(max(0.0, 2.0 * gravity_m_s2 * radius_m))
    focusing = 1.0 + (escape_velocity / max(velocity_range_m_s[0], 1.0))**2
    area_scale = (radius_m / 6_371_000.0)**2 * focusing
    events: list[ImpactEvent] = []
    for index, diameter in enumerate(diameter_bins_m):
        interval = earth_interval_prior(priors, diameter)
        if interval is None:
            continue
        expected = (flux_integral_myr * 1.0e6 / interval * area_scale * max(0.0, population_multiplier))
        # Poisson sampling via Knuth for small lambda; normal approximation for large lambda.
        if expected < 30:
            limit = math.exp(-expected)
            product = 1.0
            count = 0
            while product > limit:
                count += 1
                product *= rng.random()
            count = max(0, count - 1)
        else:
            count = max(0, int(round(rng.gauss(expected, math.sqrt(expected)))))
        sampled_count = min(count, max_events_per_bin)
        # Inverse-CDF sampling from a constant floor plus an exponential early
        # bombardment component; ages are measured forward from planet formation.
        for j in range(sampled_count):
            event_multiplicity = count // sampled_count + (1 if j < count % sampled_count else 0)
            rho = rng.uniform(*asteroid_density_kg_m3)
            velocity = rng.uniform(*velocity_range_m_s)
            angle = math.degrees(math.asin(math.sqrt(rng.random())))
            strength = rng.lognormvariate(math.log(1.0e6), 0.8)
            fraction, airburst, residual = atmospheric_entry(
                diameter, rho, velocity, angle, surface_pressure_atm,
                gravity_m_s2, strength,
            )
            mass = math.pi / 6.0 * diameter**3 * rho
            energy = 0.5 * mass * velocity**2
            # Crater scaling is intentionally a placeholder power-law pending
            # target-specific gravity/strength scaling calibration.
            crater = 1.8 * (max(residual, 1.0) / 1.0e6)**0.28
            u = rng.random()
            if age <= 0:
                event_age = 0.0
            else:
                target = u * flux_integral_myr
                lo, hi = 0.0, age
                for _ in range(48):
                    mid = (lo + hi) / 2.0
                    integral = mid + early_flux_amplitude * (late_flux_floor * mid + (1.0 - late_flux_floor) * tau * (1.0 - math.exp(-mid / tau)))
                    if integral < target: lo = mid
                    else: hi = mid
                event_age = (lo + hi) / 2.0
            events.append(ImpactEvent(
                event_id=f"impact_{index:02d}_{j:06d}",
                age_myr=event_age,
                diameter_m=diameter, density_kg_m3=rho, velocity_m_s=velocity,
                angle_deg=angle, kinetic_energy_j=energy,
                atmospheric_energy_fraction=fraction, surface_energy_j=residual,
                airburst=airburst, crater_diameter_m=crater,
                source_prior_id="NASEM_NEO_2019",
                uncertainty_note="Earth NEO flux scaled by area/focusing and caller population multiplier; early decay is an explicit tunable approximation, not calibrated exoplanet rate.",
                multiplicity=event_multiplicity,
            ))
    return sorted(events, key=lambda event: event.age_myr, reverse=True)
