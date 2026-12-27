"""Explicit, auditable world-generation biases and latest-state landscape assessment.

These are selection/presentation policies, not substitutions for physical formation
models. Earth-analogue selection never changes a generated planet's mass, radius,
orbit, host star or pressure. The selected profile only narrows uncertain climate/
spin priors after a physically compatible candidate has been found.
"""
from __future__ import annotations

from typing import Any


def _get(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def select_earth_analogue(systems: list[Any], policy: dict[str, Any] | None = None) -> dict[str, Any]:
    """Select the closest physically eligible Earth-like candidate deterministically."""
    policy = dict(policy or {})
    if not policy.get("enabled", False):
        if policy.get("required", False):
            raise ValueError("Earth-analogue bias cannot be both disabled and required")
        return {"status": "disabled", "selected": None, "candidate_count": 0}
    limits = {
        "stellar_mass_solar": (0.90, 1.10),
        "incident_flux_earth": (0.85, 1.15),
        "planet_mass_earth": (0.75, 1.25),
        "planet_radius_earth": (0.85, 1.15),
        "surface_pressure_atm": (0.70, 1.30),
    }
    configured = policy.get("limits", {})
    for key, bounds in configured.items():
        if key not in limits or not isinstance(bounds, (list, tuple)) or len(bounds) != 2:
            raise ValueError(f"invalid Earth-analogue limit: {key}")
        lo, hi = float(bounds[0]), float(bounds[1])
        if lo <= 0 or hi < lo:
            raise ValueError(f"Earth-analogue limit {key} must satisfy 0 < min <= max")
        limits[key] = (lo, hi)

    candidates: list[dict[str, Any]] = []
    for system in systems:
        star = _get(system, "star", {}) or {}
        mass_star = float(_get(star, "mass_solar", 0.0))
        luminosity = float(_get(star, "luminosity_solar", 0.0))
        if mass_star <= 0 or luminosity <= 0:
            continue
        for planet in (_get(system, "planets", ()) or ()):
            orbit = float(_get(planet, "orbital_au", 0.0))
            mass = float(_get(planet, "mass_earth", 0.0))
            radius = float(_get(planet, "radius_earth", 0.0))
            pressure = float(_get(planet, "atm_pressure_atm", 0.0))
            if orbit <= 0 or min(mass, radius, pressure) <= 0:
                continue
            flux = luminosity / (orbit * orbit)
            values = {
                "stellar_mass_solar": mass_star,
                "incident_flux_earth": flux,
                "planet_mass_earth": mass,
                "planet_radius_earth": radius,
                "surface_pressure_atm": pressure,
            }
            if not all(limits[key][0] <= value <= limits[key][1] for key, value in values.items()):
                continue
            centers = {
                "stellar_mass_solar": 1.0, "incident_flux_earth": 1.0,
                "planet_mass_earth": 1.0, "planet_radius_earth": 1.0,
                "surface_pressure_atm": 1.0,
            }
            scales = {
                "stellar_mass_solar": 0.10, "incident_flux_earth": 0.15,
                "planet_mass_earth": 0.25, "planet_radius_earth": 0.15,
                "surface_pressure_atm": 0.30,
            }
            score = sum(
                max(0.0, 1.0 - abs(values[key] - centers[key]) / scales[key])
                for key in limits
            ) / len(limits)
            candidates.append({
                "system_id": str(_get(system, "system_id", "")),
                "planet_id": str(_get(planet, "planet_id", "")),
                "score": round(score, 6),
                "criteria": values,
            })
    candidates.sort(key=lambda item: (-item["score"], item["system_id"], item["planet_id"]))
    selected = candidates[0] if candidates else None
    required = bool(policy.get("required", False))
    status = "selected" if selected else ("unmet" if required else "no_eligible_candidate")
    return {
        "status": status,
        "required": required,
        "selected": selected,
        "candidate_count": len(candidates),
        "selection_method": "highest_weighted_proximity_within_physical_limits",
        "limits": {key: list(value) for key, value in limits.items()},
        "limitations": [
            "This selects a physically compatible Earth-like candidate; it does not assert liquid water, oxygen, life or an Earth-identical biosphere.",
            "The formation model remains reduced order; selection is conditional on the generated population.",
        ],
    }


def assess_final_iteration_landscapes(biomes: list[dict[str, Any]], world_viability: str) -> dict[str, Any]:
    """Classify scenic and dangerous surface places from the latest generated state only."""
    surface = [b for b in biomes if str(b.get("vertical_layer", "SURFACE")) == "SURFACE"]
    scored: list[dict[str, Any]] = []
    beautiful_archetypes = {"LOWLAND_COAST", "MOUNTAIN_RIDGE", "ALPINE_PEAK"}
    dangerous_archetypes = {"DEEP_TRENCH_BASIN", "ALPINE_PEAK"}
    for biome in surface:
        archetype = str(biome.get("relief_archetype", ""))
        solvent = bool(biome.get("solvent_id"))
        cloud = float(biome.get("cloud_condensation_index", 0.0) or 0.0)
        geothermal = float(biome.get("geothermal_flux", 0.0) or 0.0)
        radiation = float(biome.get("radiation_flux", 0.0) or 0.0)
        wind = float(biome.get("wind_shear", 0.0) or 0.0)
        temp = float(biome.get("temp_mean_K", 0.0) or 0.0)
        depth = float(biome.get("solvent_depth_ratio", 0.0) or 0.0)
        beauty = (
            (0.35 if archetype in beautiful_archetypes else 0.0)
            + (0.25 if solvent else 0.0)
            + min(0.20, max(0.0, cloud) * 0.20)
            + (0.20 if archetype == "ALPINE_PEAK" else 0.0)
        )
        danger = (
            (0.35 if archetype in dangerous_archetypes else 0.0)
            + min(0.25, max(0.0, geothermal) * 0.25)
            + min(0.20, max(0.0, radiation) * 0.10)
            + min(0.10, max(0.0, wind) * 0.10)
            + (0.20 if temp < 180.0 or temp > 360.0 else 0.0)
            + (0.10 if depth > 0.8 else 0.0)
        )
        scored.append({
            "biome_id": str(biome.get("biome_id", "")),
            "relief_archetype": archetype,
            "beauty_score": round(min(1.0, beauty), 4),
            "danger_score": round(min(1.0, danger), 4),
            "beautiful_candidate": beauty >= 0.35,
            "terrifying_candidate": danger >= 0.35,
            "evidence": {
                "solvent_present": solvent, "cloud_condensation_index": cloud,
                "geothermal_flux": geothermal, "radiation_flux": radiation,
                "wind_shear": wind, "mean_temperature_K": temp,
                "solvent_depth_ratio": depth,
            },
        })
    beautiful = [x for x in scored if x["beautiful_candidate"]]
    terrifying = [x for x in scored if x["terrifying_candidate"]]
    eligible = world_viability in {"VIABLE_LIFE", "NUDGED_VIABLE"}
    both = bool(beautiful and terrifying)
    return {
        "scope": "latest_generated_world_state_only",
        "applies_to_previous_eons": False,
        "source": "final_world_state_biome_physics",
        "environmentally_eligible_world": eligible,
        "both_landscape_types_present": both,
        "status": "passed" if (not eligible or both) else "needs_generation_review",
        "beautiful_places": sorted(beautiful, key=lambda x: (-x["beauty_score"], x["biome_id"])),
        "terrifying_places": sorted(terrifying, key=lambda x: (-x["danger_score"], x["biome_id"])),
        "surface_biome_count_assessed": len(surface),
        "limitations": [
            "Scores are transparent procedural landscape descriptors, not objective aesthetic measurements.",
            "A terrifying landscape is a visual/environmental hazard candidate, not necessarily biologically uninhabitable.",
            "Module 1 does not generate organisms; life and animal ecology remain downstream.",
        ],
    }


def assess_earth_analogue_environment(
    world_state: dict[str, Any],
    limits: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate the generated world's water coverage and broad temperate envelope."""
    limits = dict(limits or {})
    defaults = {
        "surface_water_coverage_fraction": (0.45, 0.85),
        "global_surface_mean_temperature_K": (250.0, 315.0),
    }
    normalized: dict[str, tuple[float, float]] = {}
    for key, default in defaults.items():
        bounds = limits.get(key, default)
        if not isinstance(bounds, (list, tuple)) or len(bounds) != 2:
            raise ValueError(f"Earth-analogue environment limit {key} must contain [min, max]")
        low, high = float(bounds[0]), float(bounds[1])
        if low < 0 or high < low:
            raise ValueError(f"Earth-analogue environment limit {key} must satisfy 0 <= min <= max")
        normalized[key] = (low, high)

    surface = [
        biome for biome in world_state.get("biomes", [])
        if biome.get("vertical_layer") == "SURFACE"
    ]
    surface_area = sum(max(0.0, float(biome.get("area_km2", 0.0))) for biome in surface)
    if surface_area > 0:
        mean_temperature = sum(
            float(biome.get("temp_mean_K", 0.0)) * max(0.0, float(biome.get("area_km2", 0.0)))
            for biome in surface
        ) / surface_area
    else:
        mean_temperature = None
    shape = world_state.get("world_shape_spec", {}) or {}
    water_coverage = float(shape.get("hydrologic_coverage_fraction", 0.0))
    water_biomes = [
        biome for biome in surface
        if biome.get("solvent_id") == "H2O"
        and float(biome.get("solvent_depth_ratio", 0.0)) > 0.0
    ]
    reasons = []
    water_low, water_high = normalized["surface_water_coverage_fraction"]
    temp_low, temp_high = normalized["global_surface_mean_temperature_K"]
    if not water_biomes:
        reasons.append("no stable surface H2O biome")
    if not water_low <= water_coverage <= water_high:
        reasons.append("surface water coverage is outside the configured Earth-like range")
    if mean_temperature is None or not temp_low <= mean_temperature <= temp_high:
        reasons.append("global surface mean temperature is outside the configured temperate range")
    return {
        "status": "passed" if not reasons else "unmet",
        "surface_h2o_biome_count": len(water_biomes),
        "surface_water_coverage_fraction": round(water_coverage, 6),
        "global_surface_mean_temperature_K": (
            round(mean_temperature, 4) if mean_temperature is not None else None
        ),
        "surface_area_km2": round(surface_area, 4),
        "limits": {key: list(value) for key, value in normalized.items()},
        "reasons": reasons,
        "scope": "generated_latest_world_state",
        "limitations": [
            "This is a broad environmental familiarity envelope, not a reconstruction of Earth's continents, oceans, atmospheric chemistry or biosphere.",
            "Hydrologic coverage is the Module 1 solvent-mask fraction; H2O identity is separately verified from surface biome records.",
        ],
    }
