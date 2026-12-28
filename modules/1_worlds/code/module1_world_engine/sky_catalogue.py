"""Generate a compact, reproducible synthetic sky catalogue.

The catalogue contains no full planetary surfaces. Position and photometry
are transparent presentation proxies, not a calibrated Milky Way population.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from pathlib import Path
from typing import Any

from .system_generation import generate_planetary_system


def _period_days(semimajor_axis_au: float, stellar_mass_solar: float) -> float:
    # Kepler's third law in solar/Earth units; planet mass is negligible here.
    return math.sqrt(semimajor_axis_au ** 3 / stellar_mass_solar) * 365.256


def _sky_observables(system: Any, settings: dict[str, Any]) -> dict[str, Any]:
    """Assign deterministic isotropic positions and approximate V-band observables."""
    minimum = float(settings.get("distance_pc_min", 10.0))
    maximum = float(settings.get("distance_pc_max", 5000.0))
    extinction_per_kpc = float(settings.get("visual_extinction_mag_per_kpc", 0.7))
    if minimum <= 0 or maximum <= minimum or extinction_per_kpc < 0:
        raise ValueError("sky catalogue distance/extinction settings are invalid")
    rng = random.Random(int(system.seed) ^ 0x5A17C0DE)
    # Uniform-in-volume radial prior and isotropic direction.
    distance = (minimum**3 + rng.random() * (maximum**3 - minimum**3)) ** (1.0 / 3.0)
    cos_theta = rng.uniform(-1.0, 1.0)
    azimuth = rng.uniform(0.0, 2.0 * math.pi)
    sin_theta = math.sqrt(max(0.0, 1.0 - cos_theta**2))
    x = distance * sin_theta * math.cos(azimuth)
    y = distance * sin_theta * math.sin(azimuth)
    z = distance * cos_theta

    mass = float(system.star["mass_solar"])
    luminosity = float(system.star["luminosity_solar"])
    if mass <= 0 or luminosity <= 0:
        raise ValueError("sky photometry requires positive stellar mass and luminosity")
    effective_temperature = 5772.0 * mass**0.5
    absolute_v = 4.83 - 2.5 * math.log10(luminosity)
    extinction_v = extinction_per_kpc * distance / 1000.0
    apparent_v = absolute_v + 5.0 * math.log10(distance) - 5.0 + extinction_v
    color_bv = max(-0.3, min(2.5, 14.551 - 3.6844 * math.log10(effective_temperature)))
    return {
        "distance_pc": distance,
        "sky_position_pc": {"x": x, "y": y, "z": z},
        "parallax_mas": 1000.0 / distance,
        "effective_temperature_K_proxy": effective_temperature,
        "absolute_magnitude_v_proxy": absolute_v,
        "apparent_magnitude_v_proxy": apparent_v,
        "color_index_bv_proxy": color_bv,
        "visual_extinction_mag_proxy": extinction_v,
    }


def build_sky_catalogue(
    *, count: int, root_seed: int, formation_settings: dict[str, Any]
) -> dict[str, Any]:
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise ValueError("sky catalogue count must be a positive integer")
    settings = dict(formation_settings)
    sky_settings = dict(settings.pop("sky_catalogue", {}))
    limits = settings.get("limits", {})
    maximum = limits.get("max_systems", 10000)
    if isinstance(maximum, bool) or not isinstance(maximum, int) or maximum < 1:
        raise ValueError("sky catalogue limits.max_systems must be a positive integer")
    if count > maximum:
        raise ValueError(
            f"sky catalogue count {count} exceeds configured maximum {maximum}"
        )
    # This is an EV-01 lightweight catalogue path: it builds stellar/disk and
    # compact orbital summaries only, never invoking full planetary-world
    # generation. It is therefore separate from the EV-02 full-world gate and
    # from the EV-03 50-system diagnostic preview ceiling.
    systems = [
        generate_planetary_system(
            root_seed=root_seed, system_index=index, settings=settings
        )
        for index in range(count)
    ]
    rows = []
    for system in systems:
        sky_id = f"sky_{system.system_id}"
        planets = [
            {
                "planet_id": f"{sky_id}_planet_{index:02d}",
                "source_planet_id": p.planet_id,
                "mass_earth": p.mass_earth,
                "radius_earth": p.radius_earth,
                "orbital_au": p.orbital_au,
                "orbital_period_days": _period_days(
                    p.orbital_au, system.star["mass_solar"]
                ),
            }
            for index, p in enumerate(system.planets, start=1)
        ]
        observables = _sky_observables(system, sky_settings)
        rows.append({
            "system_id": sky_id,
            "source_system_id": system.system_id,
            "seed": system.seed,
            "star": system.star,
            "sky_observables": observables,
            "disk_summary": {
                "initial_mass_solar": system.disk["initial_mass_solar"],
                "solid_mass_earth": system.disk["solid_mass_earth"],
                "metallicity_dex": system.disk["metallicity_dex"],
                "lifetime_myr": system.disk["lifetime_myr"],
                "characteristic_radius_au": system.disk["characteristic_radius_au"],
                "snow_line_au": system.disk["snow_line_au"],
                "snow_line_solid_enhancement": system.disk["snow_line_solid_enhancement"],
            },
            "planet_count": len(planets),
            "planets": planets,
            "catalogue_role": "lightweight_observable_sky_system",
            "full_world_generated": False,
            "limitations": [
                "Mass-radius values are provisional formation-model proxies.",
                "Orbital periods use Keplerian two-body approximation.",
                "Sky positions use an isotropic uniform-in-volume prior, not a Galactic structure model.",
                "Photometry uses a main-sequence mass-temperature and bolometric-luminosity proxy.",
                "No full planetary surface, climate, chemistry, biosphere or history is generated.",
            ],
        })
    payload = {
        "schema_version": "1.1",
        "catalogue_type": "GenosX lightweight sky catalogue",
        "formation_model": "reduced_order_disk_growth_v2",
        "root_seed": root_seed,
        "system_count": count,
        "full_world_generation_count": 0,
        "execution_profile": "bounded_diagnostic_preview",
        "production_generation": False,
        "spatial_model": {
            "radial_prior": "uniform_in_volume",
            "angular_prior": "isotropic",
            "distance_pc_min": float(sky_settings.get("distance_pc_min", 10.0)),
            "distance_pc_max": float(sky_settings.get("distance_pc_max", 5000.0)),
            "visual_extinction_mag_per_kpc": float(sky_settings.get("visual_extinction_mag_per_kpc", 0.7)),
        },
        "systems": rows,
        "provenance": {
            "generator": "module1_world_engine.sky_catalogue",
            "reproducible": True,
        },
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    payload["catalogue_sha256"] = hashlib.sha256(canonical).hexdigest()
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, required=True)
    parser.add_argument("--seed", type=int, default=12345)
    parser.add_argument("--formation-json", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    settings = json.loads(args.formation_json.read_text(encoding="utf-8"))
    result = build_sky_catalogue(
        count=args.count, root_seed=args.seed, formation_settings=settings
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
