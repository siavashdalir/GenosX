"""Deterministic companion-planet and moon architecture for five viable host worlds.

This is a downstream experiment, not a change to Module 1's core API.
"""
from __future__ import annotations

import csv
import json
import math
from dataclasses import asdict
from pathlib import Path

from module0_registry.evaluators_0a import discover_viable_chemical_backbones
from module1_world_engine import CycleTriggerInput, PlanetInput, StarInput, WorldEngine, WorldInput
from module1_scenarios import build_sample_scenarios

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "integrations" / "runs" / "five_world_systems"
OUT.mkdir(parents=True, exist_ok=True)
ENGINE = WorldEngine(data_root=ROOT / "0_registry" / "data")
assert ENGINE.module0_fallback_active is False

# SI constants for transparent orbital calculations.
G = 6.67430e-11
M_EARTH_KG = 5.9722e24
R_EARTH_M = 6.371e6
M_SUN_KG = 1.98847e30
AU_M = 1.495978707e11
HOURS_PER_DAY = 24.0

# The five host inputs exactly match the previously executed five-world notebook.
# The original Earth-like baseline remains the sample scenario (seed 42).
HOST_INPUTS = {
    "earth_like": WorldInput(
        seed=42, world_id="earth_prime",
        star=StarInput(luminosity_solar=1.0, uv_radiation=1.0, flare_activity=0.08),
        planet=PlanetInput(mass_earth=1.0, radius_earth=1.0, orbital_au=1.0,
            axial_tilt_deg=23.4, core_heat_index=1.0, atm_pressure_atm=1.0,
            element_abundances={"C":0.08,"H":0.35,"N":0.20,"O":0.30,"H2O":0.65,"N2":0.25,"O2":0.08,"CO2":0.02}),
        cycle_triggers=CycleTriggerInput(has_moon=True, moon_mass_ratio=0.0123, moon_orbit_dist=1.0, rotation_hours=24.0, geothermal_vent_density=0.45),
        unique_quota=4, require_life=False),
    "cryogenic_silane": WorldInput(
        seed=314159, world_id="cryogenic_silane",
        star=StarInput(luminosity_solar=0.30, uv_radiation=0.7, flare_activity=0.08),
        planet=PlanetInput(mass_earth=0.45, radius_earth=0.895, orbital_au=2.2,
            axial_tilt_deg=18.0, core_heat_index=0.55, atm_pressure_atm=0.45,
            element_abundances={"Si":0.35,"H":0.80,"Ti":0.08,"Fe":0.12,"CH4":0.80,"NH3":0.35,"SiH4":0.18}),
        cycle_triggers=CycleTriggerInput(has_moon=True, moon_mass_ratio=0.009, moon_orbit_dist=1.2, rotation_hours=36.0, geothermal_vent_density=0.35),
        unique_quota=4, require_life=False),
    "siloxane_dense": WorldInput(
        seed=271828, world_id="siloxane_dense",
        star=StarInput(luminosity_solar=0.85, uv_radiation=1.3, flare_activity=0.12),
        planet=PlanetInput(mass_earth=2.0, radius_earth=1.195, orbital_au=1.0,
            axial_tilt_deg=28.0, core_heat_index=1.2, atm_pressure_atm=8.0,
            element_abundances={"Si":0.55,"O":0.75,"C":0.40,"H":0.65,"Al":0.12,"Ti":0.10,"Fe":0.12,"CO2":0.65,"H2SO4":0.35}),
        cycle_triggers=CycleTriggerInput(has_moon=True, moon_mass_ratio=0.018, moon_orbit_dist=1.3, rotation_hours=30.0, geothermal_vent_density=0.55),
        unique_quota=4, require_life=False),
    "boron_nitrogen": WorldInput(
        seed=161803, world_id="boron_nitrogen",
        star=StarInput(luminosity_solar=0.55, uv_radiation=0.9, flare_activity=0.08),
        planet=PlanetInput(mass_earth=0.80, radius_earth=1.109, orbital_au=0.65,
            axial_tilt_deg=19.0, core_heat_index=0.8, atm_pressure_atm=2.5,
            element_abundances={"B":0.55,"N":0.75,"H":0.80,"Al":0.15,"Mg":0.15,"NH3":0.80,"N2H4":0.25,"HF":0.03}),
        cycle_triggers=CycleTriggerInput(has_moon=True, moon_mass_ratio=0.012, moon_orbit_dist=1.1, rotation_hours=28.0, geothermal_vent_density=0.5),
        unique_quota=4, require_life=False),
    "sulfur_chain": WorldInput(
        seed=141421, world_id="sulfur_chain",
        star=StarInput(luminosity_solar=1.0, uv_radiation=1.2, flare_activity=0.12),
        planet=PlanetInput(mass_earth=1.6, radius_earth=1.069, orbital_au=0.8,
            axial_tilt_deg=24.0, core_heat_index=1.1, atm_pressure_atm=3.5,
            element_abundances={"S":0.75,"C":0.50,"H":0.65,"Fe":0.18,"Al":0.12,"H2S":0.65,"H2SO4":0.40,"CO2":0.25}),
        cycle_triggers=CycleTriggerInput(has_moon=True, moon_mass_ratio=0.014, moon_orbit_dist=1.15, rotation_hours=32.0, geothermal_vent_density=0.65),
        unique_quota=4, require_life=False),
}

# Nearby planet abundance recipes. These are explicit input recipes, not claims
# that the planets are viable; Module 1 decides each candidate's outcome.
RECIPES = {
    "organic": {"C":0.12,"H":0.35,"N":0.20,"O":0.30,"P":0.08,"H2O":0.65,"NH3":0.08,"N2":0.25,"CO2":0.05},
    "silane": {"Si":0.40,"H":0.85,"Ti":0.08,"Fe":0.12,"CH4":0.80,"NH3":0.35,"SiH4":0.20},
    "siloxane": {"Si":0.55,"O":0.75,"C":0.40,"H":0.65,"Al":0.12,"Ti":0.10,"Fe":0.12,"CO2":0.65,"H2SO4":0.35,"CH4":0.08},
    "boron_nitrogen": {"B":0.55,"N":0.75,"H":0.80,"Al":0.15,"Mg":0.15,"NH3":0.80,"N2H4":0.25,"HF":0.03},
    "sulfur": {"S":0.75,"C":0.50,"H":0.65,"Fe":0.18,"Al":0.12,"H2S":0.65,"H2SO4":0.40,"CO2":0.25},
}
HOST_RECIPE = {
    "earth_like":"organic", "cryogenic_silane":"silane", "siloxane_dense":"siloxane",
    "boron_nitrogen":"boron_nitrogen", "sulfur_chain":"sulfur",
}

# Stellar mass is not an input in Module 1. For system-stability estimates only,
# use the approximate main-sequence relation M_star/M_sun ~= L_star^0.25.
def estimated_stellar_mass_solar(luminosity: float) -> float:
    return max(0.15, luminosity ** 0.25)


def hill_radius_m(planet_mass_earth: float, stellar_mass_solar: float, orbital_au: float) -> float:
    return orbital_au * AU_M * ((planet_mass_earth * M_EARTH_KG) / (3.0 * stellar_mass_solar * M_SUN_KG)) ** (1.0 / 3.0)


def orbital_period_days(semimajor_axis_au: float, stellar_mass_solar: float) -> float:
    a = semimajor_axis_au * AU_M
    return 2.0 * math.pi * math.sqrt(a**3 / (G * stellar_mass_solar * M_SUN_KG)) / 86400.0


def moon_record(host_name: str, host: WorldInput, stellar_mass: float, label: str, seed: int,
                mass_ratio: float, orbit_radii: float) -> dict:
    pm = host.planet.mass_earth
    pr = host.planet.radius_earth
    moon_mass = pm * mass_ratio
    # A modest icy/rocky moon density assumption, expressed relative to Earth's mean density.
    moon_density_rel_earth = 0.85
    moon_radius = (moon_mass / moon_density_rel_earth) ** (1.0 / 3.0)
    host_density_rel_earth = pm / (pr ** 3)
    roche_radii = 2.44 * (host_density_rel_earth / moon_density_rel_earth) ** (1.0 / 3.0)
    semimajor_m = orbit_radii * pr * R_EARTH_M
    host_mass_kg = pm * M_EARTH_KG
    period_h = 2.0 * math.pi * math.sqrt(semimajor_m**3 / (G * host_mass_kg)) / 3600.0
    hill_m = hill_radius_m(pm, stellar_mass, host.planet.orbital_au)
    hill_fraction = semimajor_m / hill_m
    return {
        "system": host_name, "parent_planet": host.world_id, "body_id": f"{host_name}_{label}",
        "body_type": "moon", "seed": seed, "mass_earth": round(moon_mass, 7),
        "radius_earth": round(moon_radius, 5), "mass_ratio_to_parent": mass_ratio,
        "semimajor_axis_parent_radii": orbit_radii,
        "orbital_period_hours": round(period_h, 3),
        "roche_limit_parent_radii": round(roche_radii, 3),
        "roche_clearance": round(orbit_radii / roche_radii, 3),
        "host_hill_radius_parent_radii": round(hill_m / (pr * R_EARTH_M), 3),
        "fraction_of_host_hill_radius": round(hill_fraction, 5),
        "within_prograde_0.3_hill_limit": bool(hill_fraction < 0.3),
        "orbit_note": "Analytic two-body estimate; moon climate/tides are not solved by current Module 1.",
    }


def distinct_backbone_details(earth_bundle, earth_input):
    ctx = ENGINE._ctx
    rows = []
    for biome in earth_bundle.world_state.biomes:
        mc = biome.microclimate
        for phase_window, temp in (("DAY_PEAK", mc.temp_day_peak_K), ("NIGHT_MIN", mc.temp_night_min_K)):
            found = discover_viable_chemical_backbones(
                ctx.s0a, temp_K=temp, atm_pressure=mc.local_pressure_atm,
                available_element_abundances=earth_input.planet.element_abundances,
                min_viability=0.25,
            )
            for item in found:
                rows.append({
                    "world_id": earth_bundle.world_state.world_id,
                    "biome": biome.relief_archetype,
                    "phase_window": phase_window,
                    "temperature_K": round(temp, 3),
                    "local_pressure_atm": round(mc.local_pressure_atm, 6),
                    "polymer_id": item.polymer_id,
                    "solvent_id": item.solvent_id,
                    "solvent_phase": item.solvent_phase,
                    "viability_score": item.viability_score,
                })
    return rows


def write_csv(path: Path, rows: list[dict]):
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)

# Re-run the five hosts from their exact inputs, and keep the returned bundles.
host_bundles = {}
for key, wi in HOST_INPUTS.items():
    host_bundles[key] = ENGINE.generate(wi, output_dir=OUT / key / "host")

# 1) Full Earth-like backbone detail: Module 1 stores count + single top hint;
#    this table exposes all Module 0 polymer/solvent hits behind that count.
earth_details = distinct_backbone_details(host_bundles["earth_like"], HOST_INPUTS["earth_like"])
write_csv(OUT / "earth_like_backbone_candidates.csv", earth_details)

# 2) Two nearby planets + two moons around each viable host planet.
moon_rows: list[dict] = []
neighbor_rows: list[dict] = []
planetary_orbit_rows: list[dict] = []
all_world_runs = []

for system_index, (key, host) in enumerate(HOST_INPUTS.items()):
    host_bundle = host_bundles[key]
    if host_bundle.world_state.world_viability not in ("VIABLE_LIFE", "NUDGED_VIABLE"):
        continue
    star_mass = estimated_stellar_mass_solar(host.star.luminosity_solar)
    host_mass = host.planet.mass_earth
    host_a = host.planet.orbital_au
    host_radius = host.planet.radius_earth
    recipe_key = HOST_RECIPE[key]

    planetary_orbit_rows.append({
        "system": key, "body_id": host.world_id, "body_type": "host_planet", "seed": host.seed,
        "mass_earth": host_mass, "radius_earth": host_radius, "orbital_au": host_a,
        "orbital_period_days_est": round(orbital_period_days(host_a, star_mass), 4),
    })

    # Two moons around each host. Distances are in host-planet radii.
    for moon_label, ratio, orbit_radii, offset in (
        ("moon_a", 0.00035, 9.0, 301), ("moon_b", 0.0025, 18.0, 302)
    ):
        moon = moon_record(key, host, star_mass, moon_label, host.seed + offset, ratio, orbit_radii)
        moon_rows.append(moon)
        assert moon["roche_clearance"] > 1.0, moon
        assert moon["within_prograde_0.3_hill_limit"], moon

    # Two nearby planets. Their orbital ratios (0.80 and 1.25) leave broad spacing.
    neighbor_specs = [
        ("inner_neighbor", 0.80, 0.34, 0.92, 0.78, 101),
        ("outer_neighbor", 1.25, 0.58, 1.12, 0.62, 102),
    ]
    for label, orbital_ratio, mass_factor, radius_factor, pressure_factor, seed_offset in neighbor_specs:
        orbit = host_a * orbital_ratio
        mass = max(0.08, host_mass * mass_factor)
        radius = max(0.35, mass ** 0.28 * radius_factor)
        pressure = max(0.08, min(30.0, host.planet.atm_pressure_atm * pressure_factor))
        # Use the host's chemistry recipe for a controlled local-family comparison.
        abundances = dict(RECIPES[recipe_key])
        candidate = WorldInput(
            seed=host.seed + seed_offset,
            world_id=f"{key}_{label}",
            star=host.star,
            planet=PlanetInput(
                mass_earth=mass, radius_earth=radius, orbital_au=orbit,
                axial_tilt_deg=12.0 + 7.0 * seed_offset % 31,
                core_heat_index=max(0.25, host.planet.core_heat_index * (0.85 if label == "inner_neighbor" else 0.65)),
                atm_pressure_atm=pressure, element_abundances=abundances,
            ),
            cycle_triggers=CycleTriggerInput(
                has_moon=False, moon_mass_ratio=0.0, moon_orbit_dist=0.0,
                rotation_hours=38.0 if label == "inner_neighbor" else 72.0,
                geothermal_vent_density=max(0.15, host.cycle_triggers.geothermal_vent_density * 0.7),
            ),
            unique_quota=3, require_life=False,
        )
        out_dir = OUT / key / label
        bundle = ENGINE.generate(candidate, output_dir=out_dir)
        all_world_runs.append(bundle)
        viable_biomes = [b for b in bundle.world_state.biomes if b.chemical_viability_precheck.viable_backbone_count > 0]
        families = sorted({b.chemical_viability_precheck.top_backbone_hint for b in viable_biomes if b.chemical_viability_precheck.top_backbone_hint != "NONE"})
        neighbor = {
            "system": key, "body_id": candidate.world_id, "body_type": label,
            "seed": candidate.seed, "mass_earth": round(mass, 4), "radius_earth": round(radius, 4),
            "gravity_g": round(mass / radius**2, 4), "orbital_au": round(orbit, 5),
            "orbital_period_days_est": round(orbital_period_days(orbit, star_mass), 4),
            "surface_pressure_input_atm": round(pressure, 4),
            "classification": bundle.world_state.world_viability,
            "biomes_with_backbone": len(viable_biomes),
            "backbone_families_top_hint": ",".join(families) if families else "NONE",
            "module0_fallback": bundle.world_state.module0_fallback_active,
            "output_folder": str(out_dir.relative_to(ROOT)),
        }
        neighbor_rows.append(neighbor)
        planetary_orbit_rows.append({
            "system": key, "body_id": candidate.world_id, "body_type": label, "seed": candidate.seed,
            "mass_earth": mass, "radius_earth": radius, "orbital_au": orbit,
            "orbital_period_days_est": orbital_period_days(orbit, star_mass),
        })

# 3) Mutual-Hill separation check for the 3 planets in each stellar system.
spacing_rows = []
for key, host in HOST_INPUTS.items():
    star_mass = estimated_stellar_mass_solar(host.star.luminosity_solar)
    bodies = [r for r in planetary_orbit_rows if r["system"] == key]
    bodies.sort(key=lambda r: r["orbital_au"])
    for left, right in zip(bodies, bodies[1:]):
        a1, a2 = left["orbital_au"], right["orbital_au"]
        m1, m2 = left["mass_earth"], right["mass_earth"]
        mutual_hill_au = ((m1 + m2) * M_EARTH_KG / (3.0 * star_mass * M_SUN_KG)) ** (1.0/3.0) * ((a1+a2)/2.0)
        separation = (a2-a1) / mutual_hill_au
        spacing_rows.append({
            "system": key, "inner_body": left["body_id"], "outer_body": right["body_id"],
            "separation_mutual_hill_radii": round(separation, 3),
            "passes_8_hill_radius_screen": separation >= 8.0,
            "screen_note": "Simplified circular, coplanar spacing screen; not an N-body stability proof.",
        })

write_csv(OUT / "moon_orbits.csv", moon_rows)
write_csv(OUT / "neighbor_planets_summary.csv", neighbor_rows)
write_csv(OUT / "planetary_orbits.csv", planetary_orbit_rows)
write_csv(OUT / "mutual_hill_spacing.csv", spacing_rows)

manifest = {
    "experiment": "five_viable_hosts_with_moons_and_neighbor_planets",
    "module0_fallback_active": ENGINE.module0_fallback_active,
    "host_seed_ledger": {k: v.seed for k, v in HOST_INPUTS.items()},
    "companion_seed_rule": "host_seed + 101 (inner), +102 (outer), +301 (moon_a), +302 (moon_b)",
    "companions_per_host": {"neighbor_planets": 2, "moons": 2},
    "total_hosts": len(HOST_INPUTS), "total_neighbor_planets": len(neighbor_rows), "total_moons": len(moon_rows),
    "stellar_mass_assumption": "M_star/M_sun ~= L_star^0.25; used only for orbital estimates because Module 1 StarInput has luminosity but no stellar mass.",
    "moon_assumptions": "Moon densities set to 0.85 Earth mean density; circular two-body Kepler periods; orbital radii 9 and 18 host radii.",
    "planet_spacing_assumption": "Inner/outer neighbors at 0.80 and 1.25 times host semimajor axis; mutual-Hill screen >=8, not an N-body proof.",
    "scope_limit": "Current Module 1 has no hierarchical moon/host thermal-tide solver. Moons are orbit-checked but not independently climate/chemistry-evaluated. Neighbor planets are run through Module 1.",
}
(OUT / "system_experiment_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

# Export full host + companion outcomes.
all_summary = []
for key, bundle in host_bundles.items():
    viable = [b for b in bundle.world_state.biomes if b.chemical_viability_precheck.viable_backbone_count > 0]
    all_summary.append({"system":key,"body_id":bundle.world_state.world_id,"body_type":"host_planet","seed":bundle.world_state.seed,"classification":bundle.world_state.world_viability,"viable_biomes":len(viable),"top_hints":",".join(sorted({b.chemical_viability_precheck.top_backbone_hint for b in viable}))})
for row in neighbor_rows:
    all_summary.append({"system":row["system"],"body_id":row["body_id"],"body_type":row["body_type"],"seed":row["seed"],"classification":row["classification"],"viable_biomes":row["biomes_with_backbone"],"top_hints":row["backbone_families_top_hint"]})
write_csv(OUT / "all_planet_world_engine_results.csv", all_summary)

assert len(moon_rows) == 10
assert len(neighbor_rows) == 10
assert len(spacing_rows) == 10
assert all(r["passes_8_hill_radius_screen"] for r in spacing_rows), spacing_rows
assert all(not r["module0_fallback"] for r in neighbor_rows)
assert all(b.world_state.world_viability in ("VIABLE_LIFE", "NUDGED_VIABLE") for b in host_bundles.values())

print("HOST BACKBONE DETAIL — EARTH-LIKE")
for biome in sorted({r["biome"] for r in earth_details}):
    families = sorted({r["polymer_id"] for r in earth_details if r["biome"] == biome})
    print(f"  {biome}: {', '.join(families)}")
print("\nSYSTEM COUNTS:", manifest["total_hosts"], "hosts,", len(neighbor_rows), "neighbor planets,", len(moon_rows), "moons")
print("\nNEIGHBOR PLANET MODULE 1 RESULTS:")
for r in neighbor_rows:
    print(f"  {r['body_id']}: seed={r['seed']} {r['classification']} gravity={r['gravity_g']}g pressure={r['surface_pressure_input_atm']}atm viable_biomes={r['biomes_with_backbone']}/6 hints={r['backbone_families_top_hint']}")
print("\nMOON ORBIT CHECKS:", sum(r["within_prograde_0.3_hill_limit"] and r["roche_clearance"] > 1 for r in moon_rows), "/", len(moon_rows), "passed")
print("MUTUAL-HILL SPACING:", min(r["separation_mutual_hill_radii"] for r in spacing_rows), "minimum mutual Hill radii; all >= 8")
print("OUTPUT:", OUT)
