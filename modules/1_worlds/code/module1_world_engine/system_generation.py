"""Seeded reduced-order stellar-disk evolution and emergent planet population.

Planet count is an outcome of disk material, growth time, migration and merger
screening. This is a population-synthesis approximation, not an N-body or
hydrodynamic disk simulation. Numerical annuli are resolution elements, not
preselected planets.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
import hashlib
import json
import math
import random
from typing import Any


SOLAR_TO_EARTH_MASS = 332946.0
EARTH_PER_AU2_TO_G_CM2 = 0.0267
MAX_BOUNDED_POPULATION_PREVIEW_SYSTEMS = 50
MAX_FORMATION_BINS = 256


@dataclass(frozen=True)
class PlanetSeed:
    planet_id: str
    mass_earth: float
    radius_earth: float
    radius_mass_exponent: float
    orbital_au: float
    atm_pressure_atm: float
    atmosphere_pressure_factor: float
    core_heat_index: float
    core_heat_random_component: float
    formation_mass_fraction: float
    formation_stage: str
    formation_cluster_id: str = ""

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
    mstar = rng.uniform(mstar_min, mstar_max)
    # Main-sequence scaling; evolved-star luminosity evolution is not modelled here.
    luminosity = mstar ** float(star_cfg.get("mass_luminosity_exponent", 3.5))
    age_min = float(star_cfg.get("age_myr_min", 1000.0))
    age_max = float(star_cfg.get("age_myr_max", 10000.0))
    if age_min <= 0 or age_max < age_min:
        raise ValueError("stellar age bounds must satisfy 0 < min <= max")
    age = rng.uniform(age_min, age_max)

    ratio_min = float(disk_cfg.get("mass_ratio_min", 0.005))
    ratio_max = float(disk_cfg.get("mass_ratio_max", 0.10))
    disk_ratio = _log_uniform(rng, ratio_min, ratio_max)
    disk_mass_solar = disk_ratio * mstar
    disk_mass_earth = disk_mass_solar * SOLAR_TO_EARTH_MASS
    metallicity = rng.gauss(
        float(disk_cfg.get("metallicity_mean_dex", 0.0)),
        float(disk_cfg.get("metallicity_sigma_dex", 0.2)),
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
    exponent = float(disk_cfg.get("surface_density_exponent", 1.0))
    if inner <= 0 or outer <= inner or not 0.0 < exponent < 2.0:
        raise ValueError("disk radial bounds or surface_density_exponent are invalid")
    # The reporting ledger mesh and embryo-formation mesh are independent.
    # Formation cells use their own stable spacing; radial_resolution_log only
    # controls the annulus ledger resolution used for inventory auditing.
    resolution = float(disk_cfg.get("radial_resolution_log", 0.14))
    formation_resolution = float(disk_cfg.get("formation_resolution_log", 0.14))
    if not math.isfinite(resolution) or resolution <= 0:
        raise ValueError("disk.radial_resolution_log must be finite and positive")
    if not math.isfinite(formation_resolution) or formation_resolution <= 0:
        raise ValueError("disk.formation_resolution_log must be finite and positive")
    log_span = math.log(outer / inner)
    annulus_count = max(12, min(256, math.ceil(log_span / resolution)))
    formation_count = max(12, min(MAX_FORMATION_BINS, math.ceil(log_span / formation_resolution)))
    inventory_quadrature_log_step = 0.002
    micro_count = max(4096, math.ceil(log_span / inventory_quadrature_log_step))
    if micro_count > 20000:
        raise ValueError("disk radial domain exceeds the bounded inventory quadrature limit")
    micro_edges = [
        inner * math.exp(log_span * index / micro_count)
        for index in range(micro_count + 1)
    ]
    snow_line = 2.7 * math.sqrt(max(luminosity, 1e-8))
    snow_line_enhancement = float(disk_cfg.get("snow_line_solid_enhancement", 2.0))
    if not math.isfinite(snow_line_enhancement) or snow_line_enhancement <= 0:
        raise ValueError("disk.snow_line_solid_enhancement must be finite and positive")
    micro_weights = _annulus_weights(micro_edges, exponent, characteristic_radius)
    enhanced = [
        weight * (
            snow_line_enhancement
            if math.sqrt(lo * hi) >= snow_line else 1.0
        )
        for weight, lo, hi in zip(micro_weights, micro_edges[:-1], micro_edges[1:])
    ]
    enhanced_total = sum(enhanced)
    micro_weights = [weight / enhanced_total for weight in enhanced]
    micro_masses = [solid_mass * weight for weight in micro_weights]

    def _grid_boundaries(bin_count: int) -> list[int]:
        return [round(index * micro_count / bin_count) for index in range(bin_count + 1)]

    ledger_boundaries = _grid_boundaries(annulus_count)
    formation_boundaries = _grid_boundaries(formation_count)
    edges = [micro_edges[index] for index in ledger_boundaries]
    formation_edges = [micro_edges[index] for index in formation_boundaries]

    minimum_embryo = float(disk_cfg.get("minimum_embryo_mass_earth", 0.03))
    max_embryos = int(disk_cfg.get("max_embryos", 192))
    if not math.isfinite(minimum_embryo) or minimum_embryo <= 0 or not 1 <= max_embryos <= 512:
        raise ValueError("disk embryo resolution limits are invalid")

    events: list[dict[str, Any]] = []
    annulus_ledger: list[dict[str, Any]] = []
    embryos: list[tuple[str, float, float]] = []
    micro_embryo_masses = [0.0] * micro_count
    micro_unaccreted_masses = [0.0] * micro_count
    micro_unresolved_masses = [0.0] * micro_count
    resolution_cap_reached = False
    first_unprocessed_formation_bin: int | None = None
    migration_sigma = float(population_cfg.get("migration_log_sigma", 0.08))
    if migration_sigma < 0:
        raise ValueError("population.migration_log_sigma cannot be negative")

    # Embryos are seeded on the fixed formation mesh, never on the variable
    # reporting/ledger annuli. Each fine inventory cell is apportioned to its
    # parent formation bin, then later aggregated onto the requested ledger grid.
    for formation_index, (atom_start, atom_stop) in enumerate(
        zip(formation_boundaries[:-1], formation_boundaries[1:])
    ):
        lo, hi = formation_edges[formation_index:formation_index + 2]
        formation_mass = sum(micro_masses[atom_start:atom_stop])
        midpoint = math.sqrt(lo * hi)
        area_au2 = math.pi * (hi * hi - lo * lo)
        sigma_solid = formation_mass / max(area_au2, 1e-12) * EARTH_PER_AU2_TO_G_CM2
        growth_time = (
            0.10 * (midpoint ** 1.5) / math.sqrt(mstar)
            * math.sqrt(10.0 / max(sigma_solid, 1e-4))
        )
        growth_efficiency = 1.0 - math.exp(-disk_lifetime / max(growth_time, 1e-6))
        embryo_mass = formation_mass * growth_efficiency
        if embryo_mass < minimum_embryo:
            for atom_index in range(atom_start, atom_stop):
                micro_unaccreted_masses[atom_index] = micro_masses[atom_index]
            continue

        embryo_id = f"{sid}_embryo_{len(embryos) + 1:03d}"
        embryos.append((embryo_id, midpoint, embryo_mass))
        for atom_index in range(atom_start, atom_stop):
            local_embryo_mass = micro_masses[atom_index] * growth_efficiency
            micro_embryo_masses[atom_index] = local_embryo_mass
            micro_unaccreted_masses[atom_index] = (
                micro_masses[atom_index] - local_embryo_mass
            )
        events.append({
            "event_id": f"{embryo_id}_growth",
            "event_type": "LOCAL_ANNULUS_EMBRYO_GROWTH",
            "embryo_id": embryo_id,
            "formation_bin_index": formation_index,
            "formation_bin_source_mass_earth": formation_mass,
            "embryo_mass_earth": embryo_mass,
            "unaccreted_local_solids_earth": formation_mass - embryo_mass,
            "initial_orbit_au": midpoint,
            "growth_efficiency": growth_efficiency,
        })
        if len(embryos) >= max_embryos and formation_index < formation_count - 1:
            resolution_cap_reached = True
            first_unprocessed_formation_bin = formation_index + 1
            events.append({
                "event_id": f"{sid}_resolution_cap",
                "event_type": "EMBRYO_RESOLUTION_CAP_REACHED",
                "max_embryos": max_embryos,
                "first_unprocessed_formation_bin_index": first_unprocessed_formation_bin,
                "note": "Numerical formation-bin cap; remaining disk inventory is recorded as unresolved.",
            })
            for remaining_start, remaining_stop in zip(
                formation_boundaries[first_unprocessed_formation_bin:-1],
                formation_boundaries[first_unprocessed_formation_bin + 1:],
            ):
                for atom_index in range(remaining_start, remaining_stop):
                    micro_unresolved_masses[atom_index] = micro_masses[atom_index]
            break

    # Aggregate the fine, fixed inventory quadrature into the independently
    # configurable ledger annuli. Repartitioning this ledger cannot alter seeds.
    for ledger_index, (atom_start, atom_stop) in enumerate(
        zip(ledger_boundaries[:-1], ledger_boundaries[1:])
    ):
        source_mass = sum(micro_masses[atom_start:atom_stop])
        embryo_mass = sum(micro_embryo_masses[atom_start:atom_stop])
        unaccreted_mass = sum(micro_unaccreted_masses[atom_start:atom_stop])
        unresolved_mass = sum(micro_unresolved_masses[atom_start:atom_stop])
        midpoint = math.sqrt(edges[ledger_index] * edges[ledger_index + 1])
        if unresolved_mass > max(1e-12, source_mass * 1e-12):
            status = (
                "MIXED_WITH_RESOLUTION_CAP"
                if embryo_mass > 0.0 or unaccreted_mass > 0.0
                else "UNPROCESSED_AFTER_RESOLUTION_CAP"
            )
        elif embryo_mass > 0.0:
            status = "EMBRYO_GROWN"
        else:
            status = "BELOW_EMBRYO_THRESHOLD"
        annulus_ledger.append({
            "event_id": f"{sid}_annulus_ledger_{ledger_index:03d}",
            "event_type": "ANNULUS_MASS_ACCOUNTING",
            "annulus_index": ledger_index,
            "annulus_solid_mass_earth": source_mass,
            "annulus_midpoint_au": midpoint,
            "embryo_mass_earth": embryo_mass,
            "unaccreted_local_solids_earth": unaccreted_mass,
            "unprocessed_or_unresolved_solids_earth": unresolved_mass,
            "accounting_status": status,
        })

    # Migration strength increases with time spent in the gas disk. Each embryo has
    # its own deterministic draw from this system's seeded random stream.
    migrated: list[dict[str, Any]] = []
    for index, (embryo_id, orbit, mass) in enumerate(embryos):
        sigma = migration_sigma * math.sqrt(max(0.1, disk_lifetime / 3.0))
        factor = math.exp(rng.gauss(0.0, sigma))
        migrated_orbit = _clip(orbit * factor, inner, outer)
        migrated.append({
            "cluster_id": embryo_id,
            "orbit": migrated_orbit,
            "mass": mass,
            "embryo_ids": (embryo_id,),
        })
        events.append({
            "event_id": f"{sid}_migration_{index + 1:03d}",
            "event_type": "REDUCED_ORDER_DISK_MIGRATION",
            "embryo_id": embryo_id,
            "cluster_id": embryo_id,
            "initial_orbit_au": orbit,
            "final_orbit_au": migrated_orbit,
            "orbital_factor": migrated_orbit / orbit,
            "model_sigma": sigma,
        })

    # Conservative adjacent mutual-Hill screening. This merges close neighbours;
    # it does not claim to solve scattering, ejection or long-term N-body stability.
    pairs = sorted(migrated, key=lambda item: item["orbit"])
    merged: list[dict[str, Any]] = []
    merger_count = 0
    for cluster in pairs:
        # Push the next migrated cluster, then repeatedly coalesce the last two
        # until the entire surviving prefix again satisfies the spacing rule.
        # A mass-weighted child can move inward far enough to violate the gap to
        # the *previous* neighbour, so one-pass pair screening is insufficient.
        merged.append(cluster)
        while len(merged) >= 2:
            left, right = merged[-2], merged[-1]
            left_orbit, left_mass = left["orbit"], left["mass"]
            right_orbit, right_mass = right["orbit"], right["mass"]
            mutual_hill = (
                (left_mass + right_mass) / (3.0 * mstar * SOLAR_TO_EARTH_MASS)
            ) ** (1.0 / 3.0) * (left_orbit + right_orbit) / 2.0
            if right_orbit - left_orbit >= 8.0 * mutual_hill:
                break

            combined_mass = left_mass + right_mass
            combined_orbit = (
                left_orbit * left_mass + right_orbit * right_mass
            ) / combined_mass
            merger_count += 1
            child_id = f"{sid}_cluster_{merger_count:03d}"
            events.append({
                "event_id": f"{sid}_merger_{merger_count:03d}",
                "event_type": "EMBRYO_MERGER_SCREEN",
                "parent_cluster_ids": [left["cluster_id"], right["cluster_id"]],
                "output_cluster_id": child_id,
                "input_orbits_au": [left_orbit, right_orbit],
                "output_orbit_au": combined_orbit,
                "combined_mass_earth": combined_mass,
            })
            merged.pop()
            merged.pop()
            merged.append({
                "cluster_id": child_id,
                "orbit": combined_orbit,
                "mass": combined_mass,
                "embryo_ids": tuple(sorted(left["embryo_ids"] + right["embryo_ids"])),
            })

    planets: list[PlanetSeed] = []
    for index, cluster in enumerate(merged):
        orbit, mass = cluster["orbit"], cluster["mass"]
        if mass < minimum_embryo:
            continue
        rocky_fraction = max(0.25, min(1.0, rng.betavariate(5.0, 2.0)))
        radius_mass_exponent = 0.27 if rocky_fraction > 0.65 else 0.30
        radius = max(0.05, mass ** radius_mass_exponent)
        # These are explicitly provisional atmosphere/interior proxies, not a
        # coupled volatile-retention or thermal-evolution solution. Persist the
        # random factors so the independent EV-02 audit can recompute outputs.
        pressure_factor = rng.lognormvariate(-0.4, 1.1)
        pressure = _clip(
            pressure_factor * (mass ** 0.25)
            / max(0.5, math.sqrt(luminosity) * orbit ** 0.25),
            1e-6, 1000.0,
        )
        core_heat_component = rng.lognormvariate(-1.2, 0.45)
        heat = _clip(
            0.25 + 0.30 * math.log1p(mass) + core_heat_component,
            0.05, 2.0,
        )
        planets.append(PlanetSeed(
            planet_id=f"{sid}_planet_{len(planets) + 1:02d}",
            mass_earth=mass,
            radius_earth=radius,
            radius_mass_exponent=radius_mass_exponent,
            orbital_au=orbit,
            atm_pressure_atm=pressure,
            atmosphere_pressure_factor=pressure_factor,
            core_heat_index=heat,
            core_heat_random_component=core_heat_component,
            formation_mass_fraction=min(1.0, mass / max(solid_mass, 1e-12)),
            formation_stage="POST_DISK_GROWTH_AND_HILL_MERGER_SCREEN",
            formation_cluster_id=cluster["cluster_id"],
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
        "inner_edge_au": inner,
        "outer_edge_au": outer,
        "surface_density_exponent": exponent,
        "radial_resolution_log": resolution,
        "formation_resolution_log": formation_resolution,
        "inventory_quadrature_log_step": inventory_quadrature_log_step,
        "formation_bin_count": formation_count,
        "minimum_embryo_mass_earth": minimum_embryo,
        "max_embryos": max_embryos,
        "migration_log_sigma": migration_sigma,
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
            "radial_resolution_log": resolution,
            "formation_resolution_log": formation_resolution,
            "inventory_quadrature_log_step": inventory_quadrature_log_step,
            "formation_bin_count": formation_count,
            "minimum_embryo_mass_earth": minimum_embryo,
            "max_embryos": max_embryos,
            "migration_log_sigma": migration_sigma,
            "annulus_count": annulus_count,
            "embryo_count": len(embryos),
            "surviving_planet_count": len(planets),
        },
        planets=tuple(planets),
        formation_events=tuple(events),
    )


def generate_system_population(
    *, count: int, root_seed: int, settings: dict[str, Any],
    production_approval: dict[str, Any] | None = None,
    expected_commit_sha: str | None = None,
) -> list[PlanetarySystem]:
    """Generate an in-memory population.

    Counts up to the explicitly bounded preview ceiling are diagnostics only.
    Larger populations require a signed approval bound to the executing checkout.
    """
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise ValueError("system count must be a positive integer")
    configured_maximum = settings.get("limits", {}).get("max_systems", 10000)
    if isinstance(configured_maximum, bool) or not isinstance(configured_maximum, int) or configured_maximum < 1:
        raise ValueError("settings.limits.max_systems must be a positive integer")
    if count > configured_maximum:
        raise ValueError("system count exceeds configured limits")
    if count > MAX_BOUNDED_POPULATION_PREVIEW_SYSTEMS:
        from genosx_core.executor import verify_production_readiness_approval
        verify_production_readiness_approval(
            production_approval, expected_commit_sha
        )
    return [
        generate_planetary_system(
            root_seed=root_seed, system_index=index, settings=settings
        )
        for index in range(count)
    ]
