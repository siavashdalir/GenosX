"""Deterministic reduced-order stellar-system formation and planet population.

This is a statistical formation model, not an N-body integrator. It creates
mass/orbit-consistent initial architectures, models disk-limited embryo growth,
migration and orbit-overlap mergers, and records every approximation.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
import hashlib
import json
import math
import random
from typing import Any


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
    model: str = "reduced_order_statistical_accretion_v1"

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
                "No direct N-body integration; orbital stability is screened by mutual-Hill spacing.",
                "Accretion, migration and merger outcomes are reduced-order stochastic approximations.",
                "Disk and population priors must be calibrated against observed exoplanet populations.",
            ],
        }


def _seed(root: int, *parts: str) -> int:
    payload = json.dumps([int(root), *parts], separators=(",", ":")).encode()
    return int.from_bytes(hashlib.sha256(payload).digest()[:8], "big")


def _log_uniform(rng: random.Random, lo: float, hi: float) -> float:
    if lo <= 0 or hi < lo:
        raise ValueError("log-uniform bounds must satisfy 0 < low <= high")
    return math.exp(rng.uniform(math.log(lo), math.log(hi)))


def generate_planetary_system(
    *, root_seed: int, system_index: int, settings: dict[str, Any]
) -> PlanetarySystem:
    """Generate one deterministic star/disk/planet architecture."""
    sid = f"system_{system_index + 1:04d}"
    seed = _seed(root_seed, sid, "formation")
    rng = random.Random(seed)
    star_cfg = settings.get("star", {})
    disk_cfg = settings.get("disk", {})
    planet_cfg = settings.get("population", {})
    mstar = rng.uniform(float(star_cfg.get("mass_solar_min", 0.65)),
                        float(star_cfg.get("mass_solar_max", 1.35)))
    # Main-sequence mass-luminosity scaling; deliberately not applied to evolved stars.
    luminosity = mstar ** float(star_cfg.get("mass_luminosity_exponent", 3.5))
    age = rng.uniform(float(star_cfg.get("age_myr_min", 1000.0)),
                      float(star_cfg.get("age_myr_max", 10000.0)))
    disk_ratio = _log_uniform(rng, float(disk_cfg.get("mass_ratio_min", 0.005)),
                              float(disk_cfg.get("mass_ratio_max", 0.10)))
    disk_mass_earth = disk_ratio * mstar * 332946.0
    metallicity = rng.gauss(float(disk_cfg.get("metallicity_mean_dex", 0.0)),
                            float(disk_cfg.get("metallicity_sigma_dex", 0.2)))
    nmin = int(planet_cfg.get("planets_min", 3))
    nmax = int(planet_cfg.get("planets_max", 8))
    if nmin < 1 or nmax < nmin or nmax > 32:
        raise ValueError("population.planets_min/max must satisfy 1 <= min <= max <= 32")
    n = rng.randint(nmin, nmax)
    inner = float(planet_cfg.get("inner_orbit_au", 0.08))
    outer = float(planet_cfg.get("outer_orbit_au", 30.0))
    if inner <= 0 or outer <= inner:
        raise ValueError("population orbital bounds are invalid")
    orbits = sorted(_log_uniform(rng, inner, outer) for _ in range(n))
    # Disk-limited mass budget is allocated among embryos with a broad log-normal spectrum.
    disk_efficiency = max(0.005, min(0.5, float(disk_cfg.get("solid_fraction", 0.015)) *
                                     (10.0 ** metallicity)))
    available_solids = disk_mass_earth * disk_efficiency
    raw_masses = [rng.lognormvariate(math.log(0.7), 0.9) for _ in range(n)]
    norm = sum(raw_masses) or 1.0
    masses = [max(0.03, available_solids * x / norm) for x in raw_masses]
    events: list[dict[str, Any]] = []
    migration_sigma = float(planet_cfg.get("migration_log_sigma", 0.08))
    for i, orbit in enumerate(orbits):
        factor = math.exp(rng.gauss(0.0, migration_sigma))
        orbits[i] = max(inner, min(outer, orbit * factor))
        events.append({"event_id": f"{sid}_migration_{i+1:02d}",
                       "event_type": "REDUCED_ORDER_DISK_MIGRATION",
                       "planet_index": i, "orbital_factor": factor})
    # Merge adjacent embryos when their separation falls below a conservative
    # mutual-Hill screening threshold. This is not a dynamical collision solver.
    pairs = sorted(zip(orbits, masses), key=lambda x: x[0])
    merged: list[tuple[float, float]] = []
    for orbit, mass in pairs:
        if merged:
            prev_orbit, prev_mass = merged[-1]
            mutual_hill = ((prev_mass + mass) / (3.0 * mstar * 332946.0)) ** (1.0 / 3.0) * (prev_orbit + orbit) / 2.0
            if orbit - prev_orbit < 8.0 * mutual_hill:
                new_mass = prev_mass + mass
                new_orbit = (prev_orbit * prev_mass + orbit * mass) / new_mass
                merged[-1] = (new_orbit, new_mass)
                events.append({"event_id": f"{sid}_merger_{len(events)+1:03d}",
                               "event_type": "EMBRYO_MERGER_SCREEN",
                               "input_orbits_au": [prev_orbit, orbit],
                               "output_orbit_au": new_orbit,
                               "combined_mass_earth": new_mass})
                continue
        merged.append((orbit, mass))
    planets: list[PlanetSeed] = []
    for i, (orbit, mass) in enumerate(merged):
        # Composition-dependent mass-radius relation is deferred to the detailed interior model.
        rocky_fraction = max(0.25, min(1.0, rng.betavariate(5.0, 2.0)))
        radius = mass ** (0.27 if rocky_fraction > 0.65 else 0.30)
        pressure = max(1.0e-6, rng.lognormvariate(-0.4, 1.1) * (1.0 - 0.35 * rocky_fraction))
        heat = max(0.05, min(2.0, rng.lognormvariate(0.0, 0.35)))
        planets.append(PlanetSeed(
            planet_id=f"{sid}_planet_{i+1:02d}", mass_earth=mass,
            radius_earth=radius, orbital_au=orbit,
            atm_pressure_atm=pressure, core_heat_index=heat,
            formation_mass_fraction=min(1.0, mass / max(available_solids, 1e-9)),
            formation_stage="POST_DISK_EMBRYO_MERGER_SCREEN",
        ))
    return PlanetarySystem(
        system_id=sid, seed=seed,
        star={"mass_solar": mstar, "luminosity_solar": luminosity,
              "age_myr": age, "metallicity_dex": metallicity},
        disk={"initial_mass_solar": disk_ratio * mstar,
              "solid_mass_earth": available_solids,
              "metallicity_dex": metallicity},
        planets=tuple(planets), formation_events=tuple(events),
    )


def generate_system_population(
    *, count: int, root_seed: int, settings: dict[str, Any]
) -> list[PlanetarySystem]:
    if count < 1 or count > int(settings.get("limits", {}).get("max_systems", 10000)):
        raise ValueError("system count is outside configured limits")
    return [generate_planetary_system(root_seed=root_seed, system_index=i, settings=settings)
            for i in range(count)]
