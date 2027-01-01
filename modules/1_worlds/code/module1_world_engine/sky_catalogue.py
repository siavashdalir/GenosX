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

MAX_LIGHTWEIGHT_SKY_CATALOGUE_SYSTEMS = 138


def _positive_finite(value: Any, field: str, *, allow_zero: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be numeric")
    number = float(value)
    if not math.isfinite(number) or number < 0 or (number == 0 and not allow_zero):
        qualifier = "non-negative" if allow_zero else "positive"
        raise ValueError(f"{field} must be finite and {qualifier}")
    return number


def _period_days(semimajor_axis_au: float, stellar_mass_solar: float) -> float:
    # Kepler's third law in solar/Earth units; planet mass is negligible here.
    orbit = _positive_finite(semimajor_axis_au, "semimajor_axis_au")
    stellar_mass = _positive_finite(stellar_mass_solar, "stellar_mass_solar")
    return math.sqrt(orbit ** 3 / stellar_mass) * 365.256


def _sky_observables(system: Any, settings: dict[str, Any]) -> dict[str, Any]:
    """Assign deterministic isotropic positions and approximate V-band observables."""
    if not isinstance(settings, dict):
        raise ValueError("sky catalogue settings must be an object")
    minimum = _positive_finite(settings.get("distance_pc_min", 10.0), "distance_pc_min")
    maximum = _positive_finite(settings.get("distance_pc_max", 5000.0), "distance_pc_max")
    extinction_per_kpc = _positive_finite(
        settings.get("visual_extinction_mag_per_kpc", 0.7),
        "visual_extinction_mag_per_kpc", allow_zero=True,
    )
    if maximum <= minimum:
        raise ValueError("sky catalogue distance_pc_max must exceed distance_pc_min")
    rng = random.Random(int(system.seed) ^ 0x5A17C0DE)
    # Uniform-in-volume radial prior and isotropic direction.
    distance = (minimum**3 + rng.random() * (maximum**3 - minimum**3)) ** (1.0 / 3.0)
    cos_theta = rng.uniform(-1.0, 1.0)
    azimuth = rng.uniform(0.0, 2.0 * math.pi)
    sin_theta = math.sqrt(max(0.0, 1.0 - cos_theta**2))
    x = distance * sin_theta * math.cos(azimuth)
    y = distance * sin_theta * math.sin(azimuth)
    z = distance * cos_theta

    mass = _positive_finite(system.star["mass_solar"], "star.mass_solar")
    luminosity = _positive_finite(system.star["luminosity_solar"], "star.luminosity_solar")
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
    if isinstance(root_seed, bool) or not isinstance(root_seed, int):
        raise ValueError("sky catalogue root_seed must be an integer")
    if not isinstance(formation_settings, dict):
        raise ValueError("formation_settings must be an object")
    settings = dict(formation_settings)
    sky_settings = settings.pop("sky_catalogue", {})
    if not isinstance(sky_settings, dict):
        raise ValueError("formation_settings.sky_catalogue must be an object")
    limits = settings.get("limits", {})
    if not isinstance(limits, dict):
        raise ValueError("formation_settings.limits must be an object")
    maximum = limits.get("max_systems", 10000)
    if isinstance(maximum, bool) or not isinstance(maximum, int) or maximum < 1:
        raise ValueError("sky catalogue limits.max_systems must be a positive integer")
    if count > maximum:
        raise ValueError(
            f"sky catalogue count {count} exceeds configured maximum {maximum}"
        )
    if count > MAX_LIGHTWEIGHT_SKY_CATALOGUE_SYSTEMS:
        raise ValueError(
            "EV-01 lightweight sky catalogue is bounded to "
            f"{MAX_LIGHTWEIGHT_SKY_CATALOGUE_SYSTEMS} entries; increase the reviewed "
            "catalogue contract deliberately rather than using this as a population-production route."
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



def query_sky_field(
    catalogue: dict[str, Any],
    *,
    center_direction: tuple[float, float, float],
    angular_radius_deg: float,
    limiting_magnitude_v: float,
) -> dict[str, Any]:
    """Select catalogue stars inside a circular field and report visible density.

    center_direction is a direction vector in the catalogue's Cartesian sky
    frame, not a position in parsecs. The field is a spherical cap; its solid
    angle is exact for the requested angular radius. Magnitudes are apparent-V
    proxies, so this is a presentation estimate, not a calibrated survey model.
    """
    if not isinstance(catalogue, dict) or not isinstance(catalogue.get("systems"), list):
        raise ValueError("catalogue must contain a systems array")
    if not isinstance(center_direction, (tuple, list)) or len(center_direction) != 3:
        raise ValueError("center_direction must contain three finite components")
    direction = [
        _finite_number(value, f"center_direction[{index}]")
        for index, value in enumerate(center_direction)
    ]
    norm = math.sqrt(sum(value * value for value in direction))
    if norm <= 0.0:
        raise ValueError("center_direction must be non-zero")
    direction = [value / norm for value in direction]

    radius = _positive_finite(angular_radius_deg, "angular_radius_deg", allow_zero=True)
    if radius <= 0.0 or radius > 180.0:
        raise ValueError("angular_radius_deg must be in (0, 180]")
    limiting_magnitude = _finite_number(limiting_magnitude_v, "limiting_magnitude_v")

    cosine_limit = math.cos(math.radians(radius))
    selected: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for index, row in enumerate(catalogue["systems"]):
        if not isinstance(row, dict):
            raise ValueError(f"catalogue systems[{index}] must be an object")
        system_id = row.get("system_id")
        if not isinstance(system_id, str) or not system_id:
            raise ValueError(f"catalogue systems[{index}].system_id must be non-empty")
        if system_id in seen_ids:
            raise ValueError(f"duplicate sky catalogue system_id: {system_id}")
        seen_ids.add(system_id)
        observables = row.get("sky_observables")
        if not isinstance(observables, dict):
            raise ValueError(f"catalogue system {system_id} lacks sky_observables")
        position = observables.get("sky_position_pc")
        if not isinstance(position, dict):
            raise ValueError(f"catalogue system {system_id} lacks sky_position_pc")
        vector = [
            _finite_number(position.get(axis), f"{system_id}.sky_position_pc.{axis}")
            for axis in ("x", "y", "z")
        ]
        vector_norm = math.sqrt(sum(value * value for value in vector))
        if vector_norm <= 0.0:
            raise ValueError(f"catalogue system {system_id} has zero sky position")
        apparent_magnitude = _finite_number(
            observables.get("apparent_magnitude_v_proxy"),
            f"{system_id}.apparent_magnitude_v_proxy",
        )
        cosine_separation = sum(
            left * right / vector_norm for left, right in zip(direction, vector)
        )
        if cosine_separation >= cosine_limit - 1e-12 and apparent_magnitude <= limiting_magnitude:
            selected.append(row)

    selected.sort(
        key=lambda row: (
            float(row["sky_observables"]["apparent_magnitude_v_proxy"]),
            row["system_id"],
        )
    )
    solid_angle_sr = 2.0 * math.pi * (1.0 - math.cos(math.radians(radius)))
    area_deg2 = solid_angle_sr * (180.0 / math.pi) ** 2
    return {
        "schema_version": "1.0",
        "query_type": "circular_sky_field",
        "source_catalogue_sha256": catalogue.get("catalogue_sha256"),
        "center_direction_unit_vector": direction,
        "angular_radius_deg": radius,
        "limiting_magnitude_v_proxy": limiting_magnitude,
        "field_solid_angle_sr": solid_angle_sr,
        "field_area_deg2": area_deg2,
        "catalogue_system_count": len(catalogue["systems"]),
        "visible_system_count": len(selected),
        "visible_system_density_per_deg2": len(selected) / area_deg2,
        "visible_systems": selected,
        "calibration_status": "uncalibrated_presentation_proxy",
        "limitations": [
            "The catalogue positions are synthetic isotropic draws, not a Galactic structure model.",
            "Apparent magnitudes are approximate V-band proxies and do not model instrument response, crowding or completeness.",
            "The density is for this finite catalogue sample and is not an estimate of real-sky stellar density.",
        ],
    }


def _finite_number(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be numeric")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{field} must be finite")
    return number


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
    from .pipeline import resolve_external_output_path
    repository_root = Path(__file__).resolve().parents[4]
    destination = resolve_external_output_path(repository_root, args.output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
