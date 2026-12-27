"""Generate a compact sky catalogue without invoking full world generation."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from typing import Any

from .system_generation import generate_system_population


def _period_days(semimajor_axis_au: float, stellar_mass_solar: float) -> float:
    # Kepler's third law in solar/Earth units; planet mass is negligible here.
    return math.sqrt(semimajor_axis_au ** 3 / stellar_mass_solar) * 365.256


def build_sky_catalogue(
    *, count: int, root_seed: int, formation_settings: dict[str, Any]
) -> dict[str, Any]:
    systems = generate_system_population(
        count=count, root_seed=root_seed, settings=formation_settings
    )
    rows = []
    for system in systems:
        planets = [
            {
                "planet_id": p.planet_id,
                "mass_earth": p.mass_earth,
                "radius_earth": p.radius_earth,
                "orbital_au": p.orbital_au,
                "orbital_period_days": _period_days(
                    p.orbital_au, system.star["mass_solar"]
                ),
            }
            for p in system.planets
        ]
        rows.append({
            "system_id": system.system_id,
            "seed": system.seed,
            "star": system.star,
            "disk_summary": {
                "initial_mass_solar": system.disk["initial_mass_solar"],
                "solid_mass_earth": system.disk["solid_mass_earth"],
                "metallicity_dex": system.disk["metallicity_dex"],
                "lifetime_myr": system.disk["lifetime_myr"],
                "characteristic_radius_au": system.disk["characteristic_radius_au"],
            },
            "planet_count": len(planets),
            "planets": planets,
            "catalogue_role": "lightweight_observable_sky_system",
            "full_world_generated": False,
            "limitations": [
                "Mass-radius values are provisional formation-model proxies.",
                "Orbital periods use Keplerian two-body approximation.",
                "No full planetary surface, climate, chemistry, biosphere or history is generated.",
            ],
        })
    payload = {
        "schema_version": "1.0",
        "catalogue_type": "GenosX lightweight sky catalogue",
        "formation_model": "reduced_order_disk_growth_v2",
        "root_seed": root_seed,
        "system_count": count,
        "full_world_generation_count": 0,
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
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\\n", encoding="utf-8")


if __name__ == "__main__":
    main()
