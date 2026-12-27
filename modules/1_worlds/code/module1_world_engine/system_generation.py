"""Seeded reduced-order stellar-disk evolution and emergent planet population.

Planet count is an outcome of disk material, growth time, migration and merger
screening. This is a population-synthesis approximation, not an N-body or
hydrodynamic disk simulation. Numerical annuli are resolution elements, not
preselected planets.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict, replace
import hashlib
import json
import math
import random
from typing import Any


SOLAR_TO_EARTH_MASS = 332946.0
EARTH_PER_AU2_TO_G_CM2 = 0.0267


@dataclass(frozen=True)
class PlanetSeed:
    planet_id: str
    mass_earth: float
    radius_earth: float
    orbital_au: float
    atm_pressure_atm: float
    core_heat_index: float
    formation_mass_fraction: float
    formation_stage: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PlanetarySystem:
    system_id: str
    seed: int
    star: dict[str, float]
    disk: dict[str, float]
    planets: tuple[PlanetSeed, ...]
    formation_events: tuple[dict[str, Any], ...]
    model: str = "reduced_order_disk_growth_v2"

    def to_dict(self) -> dict[str, Any]:
        return {
            "system_id": self.system_id,
            "seed": self.seed,
            "star": self.star,
            "disk": self.disk,
            "planets": [p.to_dict() for p in self.planets],
            "formation_events": list(self.formation_events),
            "formation_model": self.model,
            "limitations": [
                "Disk structure and growth are reduced-order statistical approximations, not hydrodynamics.",
                "No direct N-body integration; adjacent-body interactions use mutual-Hill merger screening.",
                "Runaway gas accretion, satellite formation, atmospheric escape and long-term dynamical ejection are not solved.",
                "Disk priors and resulting population distributions require calibration against observed exoplanet populations.",
            ],
        }


def _seed(root: int, *parts: str) -> int:
    payload = json.dumps([int(root), *parts], separators=(",", ":")).encode()
    return int.from_bytes(hashlib.sha256(payload).digest()[:8], "big")


def _log_uniform(rng: random.Random, lo: float, hi: float) -> float:
    if lo <= 0 or hi < lo:
        raise ValueError("log-uniform bounds must satisfy 0 < low <= high")
    return math.exp(rng.uniform(math.log(lo), math.log(hi)))


def _clip(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _annulus_weights(edges: list[float], exponent: float, characteristic_radius: float) -> list[float]:
    """Approximate mass integral for Sigma proportional to r^-p exp(-r/Rc)."""
    weights = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        mid = math.sqrt(lo * hi)
        radial = (hi ** (2.0 - exponent) - lo ** (2.0 - exponent)) / (2.0 - exponent)
        weights.append(max(0.0, radial * math.exp(-mid / characteristic_radius)))
    total = sum(weights)
    if total <= 0:
        raise ValueError("disk surface-density profile has no positive mass")
    return [weight / total for weight in weights]


def generate_planetary_system(
    *, root_seed: int, system_index: int, settings: dict[str, Any]
) -> PlanetarySystem:
    """Generate one deterministic star, disk and emergent surviving planet system."""
    if system_index < 0:
        raise ValueError("system_index must be non-negative")
    sid = f"system_{system_index + 1:04d}"
    seed = _seed(root_seed, sid, "formation")
    rng = random.Random(seed)
    star_cfg = settings.get("star", {})
    disk_cfg = settings.get("disk", {})
    population_cfg = settings.get("population", {})

    if "planets_min" in population_cfg or "planets_max" in population_cfg:
        raise ValueError(
            "Fixed population.planets_min/max are no longer supported; "
            "planet count must emerge from disk growth and dynamical processing."
        )

    mstar_min = float(star_cfg.get("mass_solar_min", 0.65))
    mstar_max = float(star_cfg.get("mass_solar_max", 1.35))
    if not 0 < mstar_min <= mstar_max:
        raise ValueError("stellar mass bounds must satisfy 0 < min <= max")
    earth_target = population_cfg.get("earth_familiar_target", {})
    earth_target_enabled = bool(earth_target.get("enabled", False)) and system_index == int(earth_target.get("system_index", 0))
    if earth_target_enabled:
        target_min = max(mstar_min, float(earth_target.get("stellar_mass_min_solar", 0.90)))
        target_max = min(mstar_max, float(earth_target.get("stellar_mass_max_solar", 1.10)))
        if target_min > target_max:
            raise ValueError("Earth-familiar target stellar-mass range does not intersect formation bounds")
        mstar = rng.uniform(target_min, target_max)
    else:
        mstar = rng.uniform(mstar_min, mstar_max)
    # Main-sequence scaling; evolved-star luminosity evolution is not modelled here.
    luminosity = mstar ** float(star_cfg.get("mass_luminosity_exponent", 3.5))
    age_min = float(star_cfg.get("age_myr_min", 1000.0))
    age_max = float(star_cfg.get("age_myr_max", 10000.0))
    if age_min <= 0 or age_max < age_min:
        raise ValueError("stellar age bounds must satisfy 0 < min <= max")
    if earth_target_enabled:
        target_age_min = max(age_min, float(earth_target.get("stellar_age_min_myr", 2500.0)))
        target_age_max = min(age_max, float(earth_target.get("stellar_age_max_myr", 9000.0)))
        if target_age_min > target_age_max:
            raise ValueError("Earth-familiar target stellar-age range does not intersect formation bounds")
        age = rng.uniform(target_age_min, target_age_max)
    else:
        age = rng.uniform(age_min, age_max)

    ratio_min = float(disk_cfg.get("mass_ratio_min", 0.005))
    ratio_max = float(disk_cfg.get("mass_ratio_max", 0.10))
    if earth_target_enabled:
        target_ratio_min = max(ratio_min, float(earth_target.get("disk_mass_ratio_min", 0.02)))
        target_ratio_max = min(ratio_max, float(earth_target.get("disk_mass_ratio_max", 0.10)))
        if target_ratio_min > target_ratio_max:
            raise ValueError("Earth-familiar target disk-mass range does not intersect formation bounds")
        disk_ratio = _log_uniform(rng, target_ratio_min, target_ratio_max)
    else:
        disk_ratio = _log_uniform(rng, ratio_min, ratio_max)
    disk_mass_solar = disk_ratio * mstar
    disk_mass_earth = disk_mass_solar * SOLAR_TO_EARTH_MASS
    metallicity = (
        rng.gauss(0.0, float(earth_target.get("metallicity_sigma_dex", 0.10)))
        if earth_target_enabled else rng.gauss(
            float(disk_cfg.get("metallicity_mean_dex", 0.0)),
            float(disk_cfg.get("metallicity_sigma_dex", 0.2)),
        )
    )
    dust_to_gas = float(disk_cfg.get("dust_to_gas_ratio", 0.01))
    if not 0 < dust_to_gas < 0.2:
        raise ValueError("disk.dust_to_gas_ratio must be between 0 and 0.2")
    solid_mass = disk_mass_earth * dust_to_gas * (10.0 ** metallicity)

    radius_median = float(disk_cfg.get("characteristic_radius_median_au", 50.0))
    radius_sigma = float(disk_cfg.get("characteristic_radius_log_sigma", 0.45))
    characteristic_radius = _clip(
        radius_median * (mstar ** 0.5) * rng.lognormvariate(0.0, radius_sigma),
        float(disk_cfg.get("characteristic_radius_min_au", 10.0)),
        float(disk_cfg.get("characteristic_radius_max_au", 200.0)),
    )
    if earth_target_enabled:
        target_radius_min = max(float(disk_cfg.get("characteristic_radius_min_au", 10.0)),
                                float(earth_target.get("characteristic_radius_min_au", 10.0)))
        target_radius_max = min(float(disk_cfg.get("characteristic_radius_max_au", 200.0)),
                                float(earth_target.get("characteristic_radius_max_au", 20.0)))
        if target_radius_min > target_radius_max:
            raise ValueError("Earth-familiar target disk-radius range does not intersect formation bounds")
        characteristic_radius = rng.uniform(target_radius_min, target_radius_max)
    lifetime_median = float(disk_cfg.get("lifetime_median_myr", 3.0))
    lifetime_sigma = float(disk_cfg.get("lifetime_log_sigma", 0.45))
    # Mass-dependent lifetime prior is deliberately broad and population-level.
    disk_lifetime = _clip(
        lifetime_median * (mstar ** -0.5) * rng.lognormvariate(0.0, lifetime_sigma),
        float(disk_cfg.get("lifetime_min_myr", 0.3)),
        float(disk_cfg.get("lifetime_max_myr", 15.0)),
    )

    inner = float(disk_cfg.get("inner_edge_au", 0.03)) * (mstar ** 0.25)
    outer = max(inner * 2.0, 3.0 * characteristic_radius)
    exponent = float(
        earth_target.get("surface_density_exponent", 1.2)
        if earth_target_enabled else disk_cfg.get("surface_density_exponent", 1.0)
    )
    if inner <= 0 or outer <= inner or not 0.0 < exponent < 2.0:
        raise ValueError("disk radial bounds or surface_density_exponent are invalid")
    resolution = float(disk_cfg.get("radial_resolution_log", 0.14))
    if resolution <= 0:
        raise ValueError("disk.radial_resolution_log must be positive")
    annulus_count = max(12, min(256, math.ceil(math.log(outer / inner) / resolution)))
    edges = [
        inner * math.exp(math.log(outer / inner) * i / annulus_count)
        for i in range(annulus_count + 1)
    ]
    weights = _annulus_weights(edges, exponent, characteristic_radius)
    if earth_target_enabled:
        # Conditional formation prior: concentrate some of the existing solid
        # inventory near the temperate-insolation orbit without creating mass.
        target_orbit = math.sqrt(max(luminosity, 1e-8))
        target_width = max(0.12, float(earth_target.get("orbital_bias_width_au", 0.45)))
        target_strength = max(0.0, float(earth_target.get("orbital_bias_strength", 3.0)))
        weights = [
            weight * (1.0 + target_strength * math.exp(-0.5 * ((math.sqrt(lo * hi) - target_orbit) / target_width) ** 2))
            for lo, hi, weight in zip(edges[:-1], edges[1:], weights)
        ]
        weight_total = sum(weights)
        weights = [weight / weight_total for weight in weights]
    snow_line = 2.7 * math.sqrt(max(luminosity, 1e-8))
    snow_line_enhancement = float(disk_cfg.get("snow_line_solid_enhancement", 2.0))
    if snow_line_enhancement <= 0:
        raise ValueError("disk.snow_line_solid_enhancement must be positive")
    # Redistribute a fixed total solid inventory across the condensation front;
    # normalization preserves disk mass while enhancing outer-disk solid surface density.
    enhanced = [
        weight * (snow_line_enhancement if math.sqrt(lo * hi) >= snow_line else 1.0)
        for lo, hi, weight in zip(edges[:-1], edges[1:], weights)
    ]
    enhanced_total = sum(enhanced)
    weights = [weight / enhanced_total for weight in enhanced]
    minimum_embryo = float(disk_cfg.get("minimum_embryo_mass_earth", 0.03))
    max_embryos = int(disk_cfg.get("max_embryos", 192))
    if minimum_embryo <= 0 or not 1 <= max_embryos <= 512:
        raise ValueError("disk embryo resolution limits are invalid")

    events: list[dict[str, Any]] = []
    annulus_ledger: list[dict[str, Any]] = []
    embryos: list[tuple[float, float]] = []
    resolution_cap_reached = False
    migration_sigma = float(population_cfg.get("migration_log_sigma", 0.08))
    if earth_target_enabled:
        migration_sigma *= float(earth_target.get("migration_sigma_scale", 0.35))
    if migration_sigma < 0:
        raise ValueError("population.migration_log_sigma cannot be negative")

    # Disk-limited growth: each annulus contributes only its local solid inventory.
    # Growth time scales with orbital period and local solid surface density.
    for index, (lo, hi, weight) in enumerate(zip(edges[:-1], edges[1:], weights)):
        annulus_mass = solid_mass * weight
        mid = math.sqrt(lo * hi)
        area_au2 = math.pi * (hi * hi - lo * lo)
        sigma_solid = annulus_mass / max(area_au2, 1e-12) * EARTH_PER_AU2_TO_G_CM2
        growth_time = (
            0.10 * (mid ** 1.5) / math.sqrt(mstar)
            * math.sqrt(10.0 / max(sigma_solid, 1e-4))
        )
        growth_efficiency = 1.0 - math.exp(-disk_lifetime / max(growth_time, 1e-6))
        embryo_mass = annulus_mass * growth_efficiency
        if embryo_mass < minimum_embryo:
            annulus_ledger.append({
                "event_id": f"{sid}_annulus_ledger_{index:03d}",
                "event_type": "ANNULUS_MASS_ACCOUNTING",
                "annulus_index": index,
                "annulus_solid_mass_earth": annulus_mass,
                "annulus_midpoint_au": mid,
                "embryo_mass_earth": 0.0,
                "unaccreted_local_solids_earth": annulus_mass,
                "unprocessed_or_unresolved_solids_earth": 0.0,
                "accounting_status": "BELOW_EMBRYO_THRESHOLD",
            })
            continue
        annulus_ledger.append({
            "event_id": f"{sid}_annulus_ledger_{index:03d}",
            "event_type": "ANNULUS_MASS_ACCOUNTING",
            "annulus_index": index,
            "annulus_solid_mass_earth": annulus_mass,
            "annulus_midpoint_au": mid,
            "embryo_mass_earth": embryo_mass,
            "unaccreted_local_solids_earth": max(0.0, annulus_mass - embryo_mass),
            "unprocessed_or_unresolved_solids_earth": 0.0,
            "accounting_status": "EMBRYO_GROWN",
        })
        embryos.append((mid, embryo_mass))
        events.append({
            "event_id": f"{sid}_embryo_{len(embryos):03d}",
            "event_type": "LOCAL_ANNULUS_EMBRYO_GROWTH",
            "annulus_index": index,
            "annulus_solid_mass_earth": annulus_mass,
            "embryo_mass_earth": embryo_mass,
            "unaccreted_local_solids_earth": max(0.0, annulus_mass - embryo_mass),
            "initial_orbit_au": mid,
            "growth_efficiency": growth_efficiency,
        })
        if len(embryos) >= max_embryos and index < annulus_count - 1:
            resolution_cap_reached = True
            events.append({
                "event_id": f"{sid}_resolution_cap",
                "event_type": "EMBRYO_RESOLUTION_CAP_REACHED",
                "max_embryos": max_embryos,
                "first_unprocessed_annulus_index": index + 1,
                "note": "Numerical resolution cap; remaining annulus inventory is recorded as unresolved.",
            })
            for remaining_index in range(index + 1, annulus_count):
                remaining_mass = solid_mass * weights[remaining_index]
                annulus_ledger.append({
                    "event_id": f"{sid}_annulus_ledger_{remaining_index:03d}",
                    "event_type": "ANNULUS_MASS_ACCOUNTING",
                    "annulus_index": remaining_index,
                    "annulus_solid_mass_earth": remaining_mass,
                    "annulus_midpoint_au": math.sqrt(edges[remaining_index] * edges[remaining_index + 1]),
                    "embryo_mass_earth": 0.0,
                    "unaccreted_local_solids_earth": 0.0,
                    "unprocessed_or_unresolved_solids_earth": remaining_mass,
                    "accounting_status": "UNPROCESSED_AFTER_RESOLUTION_CAP",
                })
            break

    # Migration strength increases with time spent in the gas disk. Each embryo has
    # its own deterministic draw from this system's seeded random stream.
    migrated: list[tuple[float, float]] = []
    for index, (orbit, mass) in enumerate(embryos):
        sigma = migration_sigma * math.sqrt(max(0.1, disk_lifetime / 3.0))
        factor = math.exp(rng.gauss(0.0, sigma))
        migrated_orbit = _clip(orbit * factor, inner, outer)
        migrated.append((migrated_orbit, mass))
        events.append({
            "event_id": f"{sid}_migration_{index + 1:03d}",
            "event_type": "REDUCED_ORDER_DISK_MIGRATION",
            "embryo_index": index,
            "initial_orbit_au": orbit,
            "final_orbit_au": migrated_orbit,
            "orbital_factor": factor,
            "model_sigma": sigma,
        })

    if earth_target_enabled:
        # Reduced-order temperate-orbit migration trap. This is a declared
        # conditional formation pathway, not a post-hoc world-template assignment.
        target_orbit = math.sqrt(max(luminosity, 1e-8))
        target_mass_min = float(earth_target.get("mass_min_earth", 0.5))
        target_mass_max = float(earth_target.get("mass_max_earth", 1.8))
        target_embryos = [
            index for index, (orbit, mass) in enumerate(migrated)
            if target_mass_min <= mass <= target_mass_max
        ]
        if target_embryos:
            target_index = min(
                target_embryos,
                key=lambda index: abs(math.log(max(migrated[index][0], 1e-12) / target_orbit)),
            )
            initial_orbit, target_mass = migrated[target_index]
            trap_sigma = max(0.0, float(earth_target.get("migration_trap_sigma_log", 0.02)))
            trapped_orbit = _clip(
                target_orbit * math.exp(rng.gauss(0.0, trap_sigma)), inner, outer
            )
            migrated[target_index] = (trapped_orbit, target_mass)
            events.append({
                "event_id": f"{sid}_earth_familiar_migration_trap",
                "event_type": "EARTH_FAMILIAR_TEMPERATE_ORBIT_MIGRATION_TRAP",
                "status": "APPLIED",
                "embryo_index": target_index,
                "initial_orbit_au": initial_orbit,
                "final_orbit_au": trapped_orbit,
                "target_insolation_orbit_au": target_orbit,
                "embryo_mass_earth": target_mass,
                "model_sigma_log": trap_sigma,
                "note": "Reduced-order migration-trap prior; not a coupled gas-disk torque or N-body solution.",
            })
        else:
            events.append({
                "event_id": f"{sid}_earth_familiar_migration_trap",
                "event_type": "EARTH_FAMILIAR_TEMPERATE_ORBIT_MIGRATION_TRAP",
                "status": "NOT_APPLIED_NO_MASS_MATCH",
                "target_insolation_orbit_au": target_orbit,
                "target_embryo_mass_range_earth": [target_mass_min, target_mass_max],
            })

    # Conservative adjacent mutual-Hill screening. This merges close neighbours;
    # it does not claim to solve scattering, ejection or long-term N-body stability.
    pairs = sorted(migrated, key=lambda item: item[0])
    merged: list[tuple[float, float]] = []
    for orbit, mass in pairs:
        if merged:
            previous_orbit, previous_mass = merged[-1]
            mutual_hill = (
                (previous_mass + mass) / (3.0 * mstar * SOLAR_TO_EARTH_MASS)
            ) ** (1.0 / 3.0) * (previous_orbit + orbit) / 2.0
            if orbit - previous_orbit < 8.0 * mutual_hill:
                combined_mass = previous_mass + mass
                combined_orbit = (
                    previous_orbit * previous_mass + orbit * mass
                ) / combined_mass
                merged[-1] = (combined_orbit, combined_mass)
                events.append({
                    "event_id": f"{sid}_merger_{len(events) + 1:03d}",
                    "event_type": "EMBRYO_MERGER_SCREEN",
                    "input_orbits_au": [previous_orbit, orbit],
                    "output_orbit_au": combined_orbit,
                    "combined_mass_earth": combined_mass,
                })
                continue
        merged.append((orbit, mass))

    planets: list[PlanetSeed] = []
    for index, (orbit, mass) in enumerate(merged):
        if mass < minimum_embryo:
            continue
        rocky_fraction = max(0.25, min(1.0, rng.betavariate(5.0, 2.0)))
        radius = max(0.05, mass ** (0.27 if rocky_fraction > 0.65 else 0.30))
        # These are explicitly provisional atmosphere/interior proxies, not a
        # coupled volatile-retention or thermal-evolution solution.
        pressure = _clip(
            rng.lognormvariate(-0.4, 1.1) * (mass ** 0.25)
            / max(0.5, math.sqrt(luminosity) * orbit ** 0.25),
            1e-6, 1000.0,
        )
        heat = _clip(
            0.25 + 0.30 * math.log1p(mass) + rng.lognormvariate(-1.2, 0.45),
            0.05, 2.0,
        )
        planets.append(PlanetSeed(
            planet_id=f"{sid}_planet_{len(planets) + 1:02d}",
            mass_earth=mass,
            radius_earth=radius,
            orbital_au=orbit,
            atm_pressure_atm=pressure,
            core_heat_index=heat,
            formation_mass_fraction=min(1.0, mass / max(solid_mass, 1e-12)),
            formation_stage="POST_DISK_GROWTH_AND_HILL_MERGER_SCREEN",
        ))

    events.extend(annulus_ledger)
    embryo_total_mass = sum(float(row["embryo_mass_earth"]) for row in annulus_ledger)
    surviving_total_mass = sum(p.mass_earth for p in planets)
    annulus_total_mass = sum(float(row["annulus_solid_mass_earth"]) for row in annulus_ledger)
    unaccreted_annulus_solids = sum(float(row["unaccreted_local_solids_earth"]) for row in annulus_ledger)
    unprocessed_solids = sum(float(row["unprocessed_or_unresolved_solids_earth"]) for row in annulus_ledger)
    mass_accounting_complete = (
        len(annulus_ledger) == annulus_count
        and math.isclose(annulus_total_mass, solid_mass, rel_tol=1e-10, abs_tol=1e-10)
        and not resolution_cap_reached
    )
    if earth_target_enabled:
        events.append({
            "event_id": f"{sid}_earth_familiar_conditioning",
            "event_type": "EARTH_FAMILIAR_CONDITIONAL_FORMATION_PRIOR",
            "status": "CONDITIONED_PRIOR_NOT_WORLD_MATCH_PROOF",
            "target_stellar_mass_solar": [target_min, target_max],
            "target_stellar_age_myr": [target_age_min, target_age_max],
            "target_disk_mass_ratio": [target_ratio_min, target_ratio_max],
            "target_characteristic_radius_au": [target_radius_min, target_radius_max],
            "surface_density_exponent": exponent,
            "target_insolation_orbit_au": math.sqrt(max(luminosity, 1e-8)),
            "orbital_bias_width_au": target_width,
            "orbital_bias_strength": target_strength,
            "solid_inventory_conserved": True,
            "note": "The target conditions the system formation prior; final planet suitability is independently scored after formation.",
        })
    events.insert(0, {
        "event_id": f"{sid}_mass_budget",
        "event_type": "SOLID_MASS_BUDGET",
        "initial_solid_mass_earth": solid_mass,
        "embryo_mass_before_mergers_earth": embryo_total_mass,
        "surviving_planet_mass_earth": surviving_total_mass,
        "unaccreted_local_solids_earth": unaccreted_annulus_solids,
        "unprocessed_or_unresolved_solids_earth": unprocessed_solids,
        "annulus_count": annulus_count,
        "ledger_annulus_count": len(annulus_ledger),
        "annulus_input_mass_earth": annulus_total_mass,
        "annulus_ledger_residual_earth": solid_mass - annulus_total_mass,
        "merger_mass_residual_earth": embryo_total_mass - surviving_total_mass,
        "resolution_cap_reached": resolution_cap_reached,
        "mass_accounting_complete": mass_accounting_complete,
    })
    events.insert(1, {
        "event_id": f"{sid}_disk_initial_conditions",
        "event_type": "DISK_INITIAL_CONDITIONS",
        "stellar_mass_solar": mstar,
        "disk_mass_solar": disk_mass_solar,
        "disk_solid_mass_earth": solid_mass,
        "disk_lifetime_myr": disk_lifetime,
        "characteristic_radius_au": characteristic_radius,
        "snow_line_au": snow_line,
        "snow_line_solid_enhancement": snow_line_enhancement,
        "embryo_count": len(embryos),
        "surviving_planet_count": len(planets),
    })

    return PlanetarySystem(
        system_id=sid,
        seed=seed,
        star={
            "mass_solar": mstar,
            "luminosity_solar": luminosity,
            "age_myr": age,
            "metallicity_dex": metallicity,
        },
        disk={
            "initial_mass_solar": disk_mass_solar,
            "solid_mass_earth": solid_mass,
            "metallicity_dex": metallicity,
            "dust_to_gas_ratio": dust_to_gas,
            "lifetime_myr": disk_lifetime,
            "characteristic_radius_au": characteristic_radius,
            "inner_edge_au": inner,
            "outer_edge_au": outer,
            "surface_density_exponent": exponent,
            "snow_line_au": snow_line,
            "snow_line_solid_enhancement": snow_line_enhancement,
            "annulus_count": float(annulus_count),
            "embryo_count": float(len(embryos)),
            "surviving_planet_count": float(len(planets)),
        },
        planets=tuple(planets),
        formation_events=tuple(events),
    )


def _earth_target_has_candidate(system: PlanetarySystem, target: dict[str, Any]) -> bool:
    star = system.star
    mass_range = (float(target.get("mass_min_earth", 0.5)), float(target.get("mass_max_earth", 1.8)))
    radius_range = (float(target.get("radius_min_earth", 0.75)), float(target.get("radius_max_earth", 1.25)))
    flux_range = (float(target.get("insolation_min_earth", 0.70)), float(target.get("insolation_max_earth", 1.30)))
    star_mass_range = (float(target.get("stellar_mass_min_solar", 0.90)), float(target.get("stellar_mass_max_solar", 1.10)))
    age_range = (float(target.get("stellar_age_min_myr", 2500.0)), float(target.get("stellar_age_max_myr", 9000.0)))
    stellar_mass = float(star["mass_solar"])
    stellar_age = float(star["age_myr"])
    if not (star_mass_range[0] <= stellar_mass <= star_mass_range[1] and age_range[0] <= stellar_age <= age_range[1]):
        return False
    for planet in system.planets:
        flux = float(star["luminosity_solar"]) / max(float(planet.orbital_au) ** 2, 1e-12)
        if (mass_range[0] <= float(planet.mass_earth) <= mass_range[1]
            and radius_range[0] <= float(planet.radius_earth) <= radius_range[1]
            and flux_range[0] <= flux <= flux_range[1]):
            return True
    return False


def generate_system_population(
    *, count: int, root_seed: int, settings: dict[str, Any]
) -> list[PlanetarySystem]:
    if count < 1 or count > int(settings.get("limits", {}).get("max_systems", 10000)):
        raise ValueError("system count is outside configured limits")
    population_cfg = settings.get("population", {})
    target = population_cfg.get("earth_familiar_target", {})
    target_enabled = bool(target.get("enabled", False))
    target_index = int(target.get("system_index", 0))
    max_attempts = int(target.get("max_attempts", 64))
    if target_enabled and max_attempts < 1:
        raise ValueError("earth_familiar_target.max_attempts must be positive")
    systems = []
    for index in range(count):
        if target_enabled and index == target_index:
            best_system = None
            target_attempts = []
            for attempt in range(max_attempts):
                attempt_seed = _seed(root_seed, "earth_familiar_target", str(index), str(attempt))
                candidate = generate_planetary_system(
                    root_seed=attempt_seed, system_index=index, settings=settings
                )
                matched = _earth_target_has_candidate(candidate, target)
                target_attempts.append({
                    "attempt_index": attempt,
                    "attempt_root_seed": attempt_seed,
                    "planet_count": len(candidate.planets),
                    "target_envelope_satisfied": matched,
                })
                if best_system is None or len(candidate.planets) > len(best_system.planets):
                    best_system = candidate
                if matched:
                    sampling_event = {
                        "event_id": f"{candidate.system_id}_earth_familiar_sampling",
                        "event_type": "EARTH_FAMILIAR_CONDITIONAL_SAMPLING",
                        "status": "TARGET_ENVELOPE_SATISFIED",
                        "attempt_index": attempt,
                        "attempt_count": attempt + 1,
                        "attempt_root_seed": attempt_seed,
                        "max_attempts": max_attempts,
                        "attempts": target_attempts,
                        "note": "The system is selected by deterministic conditional sampling; the target planet remains an emergent formation result.",
                    }
                    candidate = replace(candidate, formation_events=candidate.formation_events + (sampling_event,))
                    best_system = candidate
                    break
            if best_system is None:
                raise RuntimeError("Earth-familiar conditional sampling produced no system")
            if not any(event.get("event_type") == "EARTH_FAMILIAR_CONDITIONAL_SAMPLING" for event in best_system.formation_events):
                sampling_event = {
                    "event_id": f"{best_system.system_id}_earth_familiar_sampling",
                    "event_type": "EARTH_FAMILIAR_CONDITIONAL_SAMPLING",
                    "status": "TARGET_ENVELOPE_UNMET",
                    "attempt_count": max_attempts,
                    "max_attempts": max_attempts,
                    "attempts": target_attempts,
                    "note": "No sampled system satisfied the configured target envelope; the best populated attempt is retained and the unmet target is reported.",
                }
                best_system = replace(best_system, formation_events=best_system.formation_events + (sampling_event,))
            systems.append(best_system)
        else:
            systems.append(generate_planetary_system(
                root_seed=root_seed, system_index=index, settings=settings
            ))
    return systems
