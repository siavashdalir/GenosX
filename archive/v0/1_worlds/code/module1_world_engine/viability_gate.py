"""Sterile world gate and bounded require_life constraint-nudge solver."""

from __future__ import annotations

from dataclasses import replace

from module1_world_engine.guards import clamp_finite
from module1_world_engine.m0_adapter import (
    Module0Context,
    extract_backbone_name_and_score,
    safe_discover_backbones,
)
from module1_world_engine.models import (
    ChemicalViabilityPrecheck,
    CycleDriver,
    WorldInput,
)
from module1_world_engine.topography_engine import BiomeTopoTemplate

MAX_NUDGE_ITERATIONS = 16


def evaluate_biome_viability(
    ctx: Module0Context,
    world_input: WorldInput,
    topo: BiomeTopoTemplate,
    cycle: CycleDriver,
) -> tuple[ChemicalViabilityPrecheck, bool]:
    """Evaluate Module 0 chemical backbone viability at day/night extremes + cycle gate."""
    mc = topo.microclimate
    abundances = world_input.planet.element_abundances

    day_res = safe_discover_backbones(ctx, mc.temp_day_peak_K, mc.local_pressure_atm, abundances, min_viability=0.25)
    night_res = safe_discover_backbones(ctx, mc.temp_night_min_K, mc.local_pressure_atm, abundances, min_viability=0.25)

    seen: dict[str, float] = {}
    for item in day_res + night_res:
        name, score = extract_backbone_name_and_score(item)
        if name not in seen or score > seen[name]:
            seen[name] = score

    viable_count = len(seen)
    top_hint = max(seen.items(), key=lambda kv: (kv[1], kv[0]))[0] if seen else "NONE"
    cycle_active = cycle.energy_ceiling >= 0.05 and cycle.stability_index >= 0.05
    is_biome_viable = viable_count > 0 and cycle_active

    return ChemicalViabilityPrecheck(
        viable_backbone_count=viable_count,
        top_backbone_hint=top_hint,
    ), is_biome_viable


def nudge_world_input(world_input: WorldInput, iteration: int) -> WorldInput:
    """Deterministically nudge orbital_au, atm_pressure_atm, and core_heat_index within safe bounds."""
    wi = world_input.clamped()
    p = wi.planet
    star = wi.star

    # Target habitable radiative zone ~ sqrt(luminosity_solar)
    target_au = clamp_finite(star.luminosity_solar ** 0.5, 0.1, 20.0, 1.0)
    blend = 0.28 + 0.03 * min(iteration, 10)
    new_orbital_au = clamp_finite(
        p.orbital_au + (target_au - p.orbital_au) * blend,
        0.05,
        40.0,
        target_au,
    )

    # Nudge atmosphere toward 0.35 - 2.5 atm range
    if p.atm_pressure_atm < 0.35:
        new_pressure = clamp_finite(max(p.atm_pressure_atm * 2.2, 0.05 + 0.08 * iteration), 0.01, 5.0, 0.5)
    elif p.atm_pressure_atm > 8.0:
        new_pressure = clamp_finite(p.atm_pressure_atm * 0.65, 0.5, 100.0, 2.0)
    else:
        new_pressure = p.atm_pressure_atm

    # Boost core heat modestly to sustain geothermal cycles if needed
    new_core_heat = clamp_finite(max(p.core_heat_index, 0.35 + 0.05 * iteration), 0.2, 3.0, 0.8)

    # Ensure minimal starter CHON+solvent trace only if abundances are completely empty
    abundances = dict(p.element_abundances)
    if not abundances:
        abundances = {"C": 0.12, "H": 0.35, "O": 0.35, "N": 0.18}

    nudged_planet = replace(
        p,
        orbital_au=new_orbital_au,
        atm_pressure_atm=new_pressure,
        core_heat_index=new_core_heat,
        element_abundances=abundances,
    )
    return replace(wi, planet=nudged_planet)
