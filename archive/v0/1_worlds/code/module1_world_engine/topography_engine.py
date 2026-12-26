"""Macro-topography, shadows, adiabatic lapse cooling, and adjacency graph solver."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from module1_world_engine.guards import (
    MAX_KELVIN,
    MAX_PRESSURE_ATM,
    MIN_KELVIN,
    MIN_PRESSURE_ATM,
    clamp_finite,
)
from module1_world_engine.models import (
    BiomeAdjacencyEdge,
    BiomeCoordinates,
    Microclimate,
    PlanetaryGlobals,
    WorldInput,
)


@dataclass(frozen=True)
class BiomeTopoTemplate:
    biome_id: str
    relief_archetype: str
    coordinates: BiomeCoordinates
    microclimate: Microclimate
    basin_trapping_factor: float


_ARCHETYPE_SPECS: tuple[tuple[str, float, float, float], ...] = (
    # (relief_archetype, base_elev_m, elev_jitter_m, shadow_receptivity)
    ("DEEP_TRENCH_BASIN", -4200.0, 1400.0, 0.85),
    ("LOWLAND_COAST", 120.0, 200.0, 0.45),
    ("MID_PLATEAU", 1600.0, 600.0, 0.15),
    ("MOUNTAIN_RIDGE", 4800.0, 900.0, 0.05),
    ("ALPINE_PEAK", 7900.0, 1100.0, 0.02),
    ("UPPER_ATM_CANOPY", 14500.0, 2200.0, 0.00),
)


def _compute_day_night_hours(
    lat_deg: float,
    axial_tilt_deg: float,
    rotation_hours: float,
) -> tuple[float, float]:
    """Compute representative seasonal day/night duration from latitude and tilt."""
    lat_rad = math.radians(clamp_finite(lat_deg, -89.5, 89.5, 0.0))
    decl_rad = math.radians(clamp_finite(axial_tilt_deg * 0.5, 0.0, 45.0, 11.7))
    cos_h0 = clamp_finite(-math.tan(lat_rad) * math.tan(decl_rad), -0.98, 0.98, 0.0)
    day_fraction = math.acos(cos_h0) / math.pi
    day_hours = clamp_finite(rotation_hours * day_fraction, 0.5, rotation_hours - 0.5, rotation_hours * 0.5)
    night_hours = max(0.5, rotation_hours - day_hours)
    return day_hours, night_hours


def generate_biome_topography(
    world_input: WorldInput,
    globals_data: PlanetaryGlobals,
) -> list[BiomeTopoTemplate]:
    """Generate 6 diverse biomes across relief archetypes with lapse cooling and shadows."""
    wi = world_input.clamped()
    rng = random.Random(wi.seed ^ 0x5A17)

    # Atmospheric greenhouse warming scales logarithmically with pressure
    greenhouse_k = 0.0
    if globals_data.base_surface_pressure_atm > 0.01:
        greenhouse_k = clamp_finite(
            33.0 * math.log1p(globals_data.base_surface_pressure_atm * 1.4),
            0.0,
            260.0,
            0.0,
        )

    # Scale height in meters: ~8500 m on Earth
    scale_height_m = clamp_finite(
        8500.0 * (globals_data.radiative_eq_temp_K / 255.0) / max(globals_data.gravity_g, 0.05),
        1200.0,
        90000.0,
        8500.0,
    )

    # Adiabatic lapse rate (K/km) only meaningful with appreciable atmosphere
    atm_coupling = clamp_finite(math.log10(max(globals_data.base_surface_pressure_atm, 1e-4) + 1.0) * 1.8, 0.0, 1.0, 0.5)
    lapse_k_per_km = clamp_finite(6.5 * globals_data.gravity_g * atm_coupling, 0.0, 22.0, 6.5)

    # Mountain ridge relief height drives directional shadow intensity
    ridge_relief_norm = clamp_finite(0.55 + 0.35 * rng.random(), 0.2, 1.0, 0.7)

    base_lat_bands = (-18.0, 12.0, 28.0, 42.0, 56.0, 5.0)
    templates: list[BiomeTopoTemplate] = []

    for idx, (archetype, base_elev, jitter, shadow_receptivity) in enumerate(_ARCHETYPE_SPECS):
        elev_m = round(base_elev + (rng.random() - 0.5) * 2.0 * jitter, 2)
        lat_deg = round(clamp_finite(base_lat_bands[idx] + (rng.random() - 0.5) * 16.0, -85.0, 85.0, 0.0), 4)
        lon_deg = round((idx * 58.0 + rng.uniform(-14.0, 14.0)) % 360.0 - 180.0, 4)

        local_pressure_atm = clamp_finite(
            globals_data.base_surface_pressure_atm * math.exp(-elev_m / scale_height_m),
            MIN_PRESSURE_ATM,
            MAX_PRESSURE_ATM,
            globals_data.base_surface_pressure_atm,
        )

        # Altitude cooling (trench warms modestly via compression, peaks cool via lapse rate)
        elev_km = elev_m / 1000.0
        altitude_temp_delta = -lapse_k_per_km * elev_km
        # Geothermal floor bonus inside deep trench basins
        trench_geo_bonus = (
            6.0 * wi.planet.core_heat_index * wi.cycle_triggers.geothermal_vent_density
            if archetype == "DEEP_TRENCH_BASIN"
            else 0.0
        )

        # Latitude cooling toward poles
        lat_factor = math.cos(math.radians(lat_deg)) ** 0.35
        mean_temp_k = clamp_finite(
            (globals_data.radiative_eq_temp_K + greenhouse_k) * (0.72 + 0.28 * lat_factor)
            + altitude_temp_delta
            + trench_geo_bonus,
            MIN_KELVIN,
            MAX_KELVIN,
            255.0,
        )

        # Mountain shadowing shields neighboring valleys/coasts
        mountain_shadow_factor = clamp_finite(
            shadow_receptivity * ridge_relief_norm * (0.85 + 0.3 * rng.random()),
            0.0,
            0.95,
            0.0,
        )
        uv_shielding_factor = clamp_finite(
            mountain_shadow_factor * 0.55
            + clamp_finite(local_pressure_atm / (local_pressure_atm + 0.6), 0.0, 0.8, 0.3) * 0.35
            + clamp_finite(globals_data.magnetosphere_strength * 0.15, 0.0, 0.35, 0.1),
            0.0,
            0.98,
            0.2,
        )

        day_hours, night_hours = _compute_day_night_hours(
            lat_deg,
            globals_data.axial_tilt_deg,
            globals_data.rotation_hours,
        )

        # Diurnal temperature swing dampened by atmospheric thermal inertia and shadows
        thermal_inertia = clamp_finite(local_pressure_atm / (local_pressure_atm + 0.35), 0.02, 0.92, 0.5)
        rot_factor = clamp_finite(math.sqrt(globals_data.rotation_hours / 24.0), 0.4, 4.5, 1.0)
        diurnal_half_amp = clamp_finite(
            (1.0 - thermal_inertia) * 65.0 * rot_factor * (1.0 - 0.55 * mountain_shadow_factor) + 4.5,
            2.0,
            240.0,
            10.0,
        )

        temp_day_peak_k = clamp_finite(
            mean_temp_k + diurnal_half_amp * (1.0 - 0.35 * mountain_shadow_factor),
            MIN_KELVIN,
            MAX_KELVIN,
            mean_temp_k,
        )
        temp_night_min_k = clamp_finite(
            mean_temp_k - diurnal_half_amp,
            MIN_KELVIN,
            temp_day_peak_k,
            mean_temp_k,
        )
        temp_seasonal_swing_k = clamp_finite(
            (globals_data.axial_tilt_deg / 23.4) * (12.0 + 18.0 * abs(lat_deg) / 90.0) * (1.0 - 0.4 * thermal_inertia),
            0.5,
            140.0,
            10.0,
        )

        # High-altitude adiabatic condensation index
        condensation_window = math.exp(-((mean_temp_k - 265.0) / 140.0) ** 2)
        alt_boost = clamp_finite((elev_km + 1.0) / 10.0, 0.05, 1.0, 0.2)
        pressure_vapor_ok = clamp_finite(local_pressure_atm / (local_pressure_atm + 0.08), 0.0, 1.0, 0.4)
        cloud_condensation_index = clamp_finite(
            condensation_window * alt_boost * pressure_vapor_ok * (0.7 + 0.3 * (1.0 - mountain_shadow_factor)),
            0.0,
            1.0,
            0.0,
        )

        basin_trapping_factor = 1.0 if archetype == "DEEP_TRENCH_BASIN" else (0.45 if archetype == "LOWLAND_COAST" else 0.1)

        templates.append(
            BiomeTopoTemplate(
                biome_id=f"{wi.world_id}_b{idx + 1:02d}_{archetype.lower()}",
                relief_archetype=archetype,
                coordinates=BiomeCoordinates(
                    lat_deg=lat_deg,
                    lon_deg=lon_deg,
                    elevation_m=elev_m,
                ),
                microclimate=Microclimate(
                    local_pressure_atm=local_pressure_atm,
                    day_length_hours=day_hours,
                    night_length_hours=night_hours,
                    temp_day_peak_K=temp_day_peak_k,
                    temp_night_min_K=temp_night_min_k,
                    temp_seasonal_swing_K=temp_seasonal_swing_k,
                    mountain_shadow_factor=mountain_shadow_factor,
                    uv_shielding_factor=uv_shielding_factor,
                    cloud_condensation_index=cloud_condensation_index,
                ),
                basin_trapping_factor=basin_trapping_factor,
            )
        )

    return templates


def build_biome_adjacency(
    world_id: str,
    templates: list[BiomeTopoTemplate],
) -> tuple[BiomeAdjacencyEdge, ...]:
    """Construct migration & adaptation graph connecting elevation-adjacent and coastal biomes."""
    edges: list[BiomeAdjacencyEdge] = []
    # Connect sequential relief chain + trench-to-plateau and canopy-to-ridge cross-links
    pairs: list[tuple[int, int]] = [(i, i + 1) for i in range(len(templates) - 1)]
    if len(templates) >= 4:
        pairs.append((0, 2))
    if len(templates) >= 6:
        pairs.append((3, 5))

    for idx_a, idx_b in pairs:
        b_a = templates[idx_a]
        b_b = templates[idx_b]
        for src, dst in ((b_a, b_b), (b_b, b_a)):
            elev_delta = dst.coordinates.elevation_m - src.coordinates.elevation_m
            mean_src_t = 0.5 * (src.microclimate.temp_day_peak_K + src.microclimate.temp_night_min_K)
            mean_dst_t = 0.5 * (dst.microclimate.temp_day_peak_K + dst.microclimate.temp_night_min_K)
            temp_delta = mean_dst_t - mean_src_t
            press_delta = dst.microclimate.local_pressure_atm - src.microclimate.local_pressure_atm

            elev_cost = min(1.0, abs(elev_delta) / 12000.0)
            temp_cost = min(1.0, abs(temp_delta) / 150.0)
            press_ratio = max(src.microclimate.local_pressure_atm, dst.microclimate.local_pressure_atm) / max(
                min(src.microclimate.local_pressure_atm, dst.microclimate.local_pressure_atm),
                MIN_PRESSURE_ATM,
            )
            press_cost = min(1.0, math.log10(max(1.0, press_ratio)) / 3.0)
            barrier = clamp_finite(0.45 * elev_cost + 0.35 * temp_cost + 0.20 * press_cost, 0.0, 1.0, 0.5)

            if dst.relief_archetype == "UPPER_ATM_CANOPY" or src.relief_archetype == "UPPER_ATM_CANOPY":
                corridor = "AERIAL_UPDRAFT"
            elif abs(elev_delta) > 3500.0:
                corridor = "STEEP_OROGENIC_PASS"
            elif src.microclimate.mountain_shadow_factor > 0.4 or dst.microclimate.mountain_shadow_factor > 0.4:
                corridor = "SHADOWED_VALLEY_CORRIDOR"
            else:
                corridor = "COASTAL_GRADIENT"

            edges.append(
                BiomeAdjacencyEdge(
                    world_id=world_id,
                    from_biome_id=src.biome_id,
                    to_biome_id=dst.biome_id,
                    elevation_delta_m=round(elev_delta, 2),
                    temp_delta_K=round(temp_delta, 4),
                    pressure_delta_atm=round(press_delta, 8),
                    barrier_difficulty_norm=round(barrier, 6),
                    migration_corridor_type=corridor,
                )
            )
    return tuple(edges)
