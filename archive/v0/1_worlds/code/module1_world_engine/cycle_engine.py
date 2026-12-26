"""Repetition and planetary cycle driver engine."""

from __future__ import annotations

from module1_world_engine.guards import clamp_finite
from module1_world_engine.models import (
    CycleDriver,
    PlanetaryGlobals,
    SolventPool,
    WorldInput,
)
from module1_world_engine.topography_engine import BiomeTopoTemplate


def compute_cycle_driver(
    world_input: WorldInput,
    globals_data: PlanetaryGlobals,
    topo: BiomeTopoTemplate,
    pools: tuple[SolventPool, ...],
) -> CycleDriver:
    """Quantify tidal, thermal, geothermal, and EM repetition cycles for a biome."""
    wi = world_input.clamped()
    trig = wi.cycle_triggers
    mc = topo.microclimate

    has_liquid = any(p.raw_phase in ("LIQUID", "SUPERCRITICAL") for p in pools)
    liquid_factor = 1.0 if has_liquid else 0.12

    # 1. Tidal amplitude (safe division: trig.clamped() guarantees moon_orbit_dist >= 1e-4 if has_moon)
    if trig.has_moon and trig.moon_orbit_dist >= 1e-4:
        raw_tidal = (trig.moon_mass_ratio / 0.0123) / (trig.moon_orbit_dist ** 3)
        tidal_amplitude = clamp_finite(0.45 * raw_tidal * liquid_factor, 0.0, 2.5, 0.0)
    else:
        tidal_amplitude = 0.0

    # 2. Thermal swing amplitude
    diurnal_ratio = (mc.temp_day_peak_K - mc.temp_night_min_K) / max(mc.temp_day_peak_K, 1.0)
    seasonal_ratio = mc.temp_seasonal_swing_K / max(mc.temp_day_peak_K, 1.0)
    thermal_swing_amplitude = clamp_finite(diurnal_ratio * 1.4 + seasonal_ratio * 0.5, 0.0, 2.0, 0.1)

    # 3. Geothermal pulse (strongest in trenches and volcanically active worlds)
    depth_amp = 1.45 if topo.relief_archetype == "DEEP_TRENCH_BASIN" else (
        1.1 if topo.relief_archetype == "LOWLAND_COAST" else 0.65
    )
    geothermal_pulse = clamp_finite(
        wi.planet.core_heat_index * trig.geothermal_vent_density * depth_amp * 0.55,
        0.0,
        2.5,
        0.0,
    )

    # 4. Electromagnetic pulse flux (flare/UV moderated by magnetosphere & UV shielding, boosted in upper atm)
    canopy_amp = 1.6 if topo.relief_archetype == "UPPER_ATM_CANOPY" else 1.0
    mag_shield = clamp_finite(1.0 - globals_data.magnetosphere_strength * 0.25, 0.25, 1.0, 0.7)
    em_pulse_flux = clamp_finite(
        (wi.star.flare_activity * 1.2 + wi.star.uv_radiation * 0.22)
        * (1.0 - 0.55 * mc.uv_shielding_factor)
        * mag_shield
        * canopy_amp,
        0.0,
        3.0,
        0.05,
    )

    mechanisms = {
        "TIDAL": tidal_amplitude,
        "THERMAL": thermal_swing_amplitude,
        "GEOTHERMAL": geothermal_pulse,
        "ELECTROMAGNETIC": em_pulse_flux,
    }
    dominant_mechanism = max(sorted(mechanisms.keys()), key=lambda k: mechanisms[k])

    # Normalized cycle frequency (higher on fast-spinning worlds and active vents/flares)
    rot_hz_norm = clamp_finite(24.0 / globals_data.rotation_hours, 0.05, 1.0, 0.5)
    cycle_frequency_hz_norm = clamp_finite(
        0.5 * rot_hz_norm + 0.3 * min(1.0, mechanisms[dominant_mechanism]) + 0.2 * min(1.0, geothermal_pulse),
        0.0,
        1.0,
        0.2,
    )

    energy_ceiling = clamp_finite(
        0.4 * max(mechanisms.values()) + 0.25 * (tidal_amplitude + thermal_swing_amplitude + geothermal_pulse),
        0.0,
        2.0,
        0.1,
    )

    # Stability drops under extreme flare spikes or violent diurnal swings
    extremity_penalty = clamp_finite(
        0.35 * max(0.0, em_pulse_flux - 0.8) + 0.35 * max(0.0, thermal_swing_amplitude - 0.65),
        0.0,
        0.85,
        0.0,
    )
    stability_index = clamp_finite(
        (0.55 + 0.25 * mc.mountain_shadow_factor + 0.20 * min(1.0, globals_data.magnetosphere_strength))
        * (1.0 - extremity_penalty),
        0.0,
        1.0,
        0.5,
    )

    return CycleDriver(
        dominant_mechanism=dominant_mechanism,
        tidal_amplitude=tidal_amplitude,
        thermal_swing_amplitude=thermal_swing_amplitude,
        geothermal_pulse=geothermal_pulse,
        em_pulse_flux=em_pulse_flux,
        cycle_frequency_hz_norm=cycle_frequency_hz_norm,
        energy_ceiling=energy_ceiling,
        stability_index=stability_index,
    )
