"""Exotic realm pool allocator and unique_quota isolated micro-pocket generator."""

from __future__ import annotations

import random

from module1_world_engine.guards import MAX_KELVIN, MIN_KELVIN, clamp_finite
from module1_world_engine.models import (
    CommonExoticPool,
    CycleDriver,
    PlanetaryGlobals,
    SolventPool,
    UniquePocket,
    WorldInput,
)
from module1_world_engine.topography_engine import BiomeTopoTemplate

_REALM_BY_ARCHETYPE: dict[str, tuple[str, str]] = {
    "DEEP_TRENCH_BASIN": ("LIQUID", "SHIELDED_BASIN_CAVE"),
    "LOWLAND_COAST": ("COMPOUND", "TIDAL_GEODE_POOL"),
    "MID_PLATEAU": ("SOLID", "SUBSURFACE_GEODE"),
    "MOUNTAIN_RIDGE": ("SOLID", "MAGNETIC_VENT"),
    "ALPINE_PEAK": ("AIR", "CRYO_SHADOW_CREVASSE"),
    "UPPER_ATM_CANOPY": ("PLASMA", "AEROSOL_VORTEX"),
}


def allocate_common_exotic_pools(
    world_input: WorldInput,
    topo: BiomeTopoTemplate,
    pools: tuple[SolventPool, ...],
    cycle: CycleDriver,
) -> tuple[CommonExoticPool, ...]:
    """Allocate exotic energy/material pools across AIR, LIQUID, SOLID, PLASMA, SUPERCRITICAL, COMPOUND."""
    wi = world_input.clamped()
    trace_candidates = sorted(wi.planet.element_abundances.keys())[:4]
    trace_tuple = tuple(trace_candidates) if trace_candidates else ("Fe", "Si")
    exotic_pools: list[CommonExoticPool] = []

    raw_phases_present = {p.raw_phase for p in pools}

    if "LIQUID" in raw_phases_present or topo.relief_archetype == "DEEP_TRENCH_BASIN":
        exotic_pools.append(
            CommonExoticPool(
                pool_id=f"{topo.biome_id}_ex_liquid",
                realm_level="LIQUID",
                energy_leak_flux=clamp_finite(0.3 * cycle.geothermal_pulse + 0.2 * cycle.tidal_amplitude, 0.0, 2.0, 0.1),
                trace_catalysts=trace_tuple,
            )
        )
    if "SUPERCRITICAL" in raw_phases_present or topo.microclimate.local_pressure_atm >= 5.0:
        exotic_pools.append(
            CommonExoticPool(
                pool_id=f"{topo.biome_id}_ex_sc",
                realm_level="SUPERCRITICAL",
                energy_leak_flux=clamp_finite(0.5 * cycle.geothermal_pulse + 0.25, 0.0, 2.5, 0.25),
                trace_catalysts=trace_tuple,
            )
        )
    if topo.relief_archetype == "UPPER_ATM_CANOPY" or cycle.em_pulse_flux >= 0.45:
        exotic_pools.append(
            CommonExoticPool(
                pool_id=f"{topo.biome_id}_ex_plasma",
                realm_level="PLASMA",
                energy_leak_flux=clamp_finite(0.6 * cycle.em_pulse_flux, 0.0, 3.0, 0.2),
                trace_catalysts=trace_tuple,
            )
        )
    if topo.microclimate.local_pressure_atm >= 0.01:
        exotic_pools.append(
            CommonExoticPool(
                pool_id=f"{topo.biome_id}_ex_air",
                realm_level="AIR",
                energy_leak_flux=clamp_finite(0.25 * cycle.thermal_swing_amplitude + 0.15 * cycle.em_pulse_flux, 0.0, 2.0, 0.1),
                trace_catalysts=trace_tuple,
            )
        )

    exotic_pools.append(
        CommonExoticPool(
            pool_id=f"{topo.biome_id}_ex_solid",
            realm_level="SOLID",
            energy_leak_flux=clamp_finite(0.2 * cycle.geothermal_pulse, 0.0, 1.5, 0.05),
            trace_catalysts=trace_tuple,
        )
    )
    if len(raw_phases_present) >= 2:
        exotic_pools.append(
            CommonExoticPool(
                pool_id=f"{topo.biome_id}_ex_compound",
                realm_level="COMPOUND",
                energy_leak_flux=clamp_finite(0.35 * cycle.energy_ceiling, 0.0, 2.0, 0.1),
                trace_catalysts=trace_tuple,
            )
        )

    return tuple(exotic_pools)


def allocate_unique_pockets(
    world_input: WorldInput,
    globals_data: PlanetaryGlobals,
    topos: list[BiomeTopoTemplate],
    cycles: list[CycleDriver],
    pools_by_biome: list[tuple[SolventPool, ...]],
) -> tuple[UniquePocket, ...]:
    """Generate up to unique_quota isolated micro-pockets with deterministic subdivision."""
    wi = world_input.clamped()
    quota = wi.unique_quota
    if quota <= 0 or not topos:
        return ()

    rng = random.Random(wi.seed ^ 0x9E37)
    elements = sorted(wi.planet.element_abundances.keys())
    trace_pipe = "|".join(elements[:4]) if elements else "Fe|Si|C"

    # Rank biomes by isolation potential (shadows, trench trapping, geothermal activity)
    ranked_indices = sorted(
        range(len(topos)),
        key=lambda i: (
            topos[i].microclimate.mountain_shadow_factor
            + topos[i].basin_trapping_factor
            + 0.3 * cycles[i].geothermal_pulse
        ),
        reverse=True,
    )

    pockets: list[UniquePocket] = []
    for p_idx in range(quota):
        b_idx = ranked_indices[p_idx % len(ranked_indices)]
        subdivision = p_idx // len(ranked_indices)
        topo = topos[b_idx]
        cycle = cycles[b_idx]
        b_pools = pools_by_biome[b_idx]

        default_realm, default_geom = _REALM_BY_ARCHETYPE.get(
            topo.relief_archetype,
            ("LIQUID", "SUBSURFACE_GEODE"),
        )
        if any(p.raw_phase == "SUPERCRITICAL" for p in b_pools) and subdivision % 2 == 1:
            realm_hint = "SUPERCRITICAL"
            geom_hint = "SUPERCRITICAL_CHIMNEY"
        else:
            realm_hint = default_realm
            geom_hint = default_geom

        local_temp_k = clamp_finite(
            0.5 * (topo.microclimate.temp_day_peak_K + topo.microclimate.temp_night_min_K)
            + (rng.random() - 0.5) * 18.0
            + (12.0 if geom_hint in ("MAGNETIC_VENT", "SUPERCRITICAL_CHIMNEY") else -6.0 * subdivision),
            MIN_KELVIN,
            MAX_KELVIN,
            280.0,
        )
        local_press = clamp_finite(
            topo.microclimate.local_pressure_atm * (1.25 + 0.3 * subdivision if topo.basin_trapping_factor > 0.4 else 1.05),
            1e-9,
            1e6,
            topo.microclimate.local_pressure_atm,
        )
        em_flux = clamp_finite(
            cycle.em_pulse_flux * (1.0 - 0.5 * topo.microclimate.uv_shielding_factor) + 0.05 * globals_data.magnetosphere_strength,
            0.0,
            3.0,
            0.05,
        )
        isolation_score = clamp_finite(
            0.45 * topo.microclimate.uv_shielding_factor
            + 0.35 * topo.microclimate.mountain_shadow_factor
            + 0.20 * min(1.0, topo.basin_trapping_factor + 0.1 * subdivision),
            0.15,
            0.99,
            0.5,
        )

        pockets.append(
            UniquePocket(
                world_id=wi.world_id,
                pocket_id=f"{wi.world_id}_pocket_{p_idx + 1:03d}",
                biome_id=topo.biome_id,
                realm_level_hint=realm_hint,
                local_temp_K=round(local_temp_k, 4),
                local_pressure_atm=round(local_press, 8),
                em_flux=round(em_flux, 6),
                trace_elements_pipe=trace_pipe,
                habitat_geometry_hint=geom_hint,
                isolation_shield_score=round(isolation_score, 6),
            )
        )

    return tuple(pockets)
