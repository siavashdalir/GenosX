"""Module 0 phase/state solvent pool resolver and terrain physics calculator."""

from __future__ import annotations

from module1_world_engine.guards import clamp_finite
from module1_world_engine.m0_adapter import (
    Module0Context,
    get_element_emergent,
    get_state_emergent,
    lookup_element,
    safe_determine_matter_state,
    safe_effective_phase_temps,
    safe_resolve_state_primitive,
    safe_visual_baseline_ref,
)
from module1_world_engine.models import (
    PlanetaryGlobals,
    SolventPool,
    TerrainPhysics,
    WorldInput,
)
from module1_world_engine.topography_engine import BiomeTopoTemplate


def resolve_biome_pools_and_terrain(
    ctx: Module0Context,
    world_input: WorldInput,
    globals_data: PlanetaryGlobals,
    topo: BiomeTopoTemplate,
) -> tuple[tuple[SolventPool, ...], TerrainPhysics]:
    """Resolve 5-state solvent pools via Module 0 evaluators and compute terrain physics."""
    wi = world_input.clamped()
    mc = topo.microclimate
    abundances = wi.planet.element_abundances

    pools: list[SolventPool] = []
    liquid_or_sc_densities: list[tuple[float, float]] = []
    gas_pressure_factor = clamp_finite(mc.local_pressure_atm / (mc.local_pressure_atm + 0.5), 0.0, 1.0, 0.3)

    for elem_key, base_abundance in sorted(abundances.items()):
        el = lookup_element(ctx, elem_key)
        if el is None:
            continue

        elem_id = str(getattr(el, "id", elem_key))
        el_density = clamp_finite(getattr(el, "density_g_cm3", 1.0), 1e-4, 30.0, 1.0)
        el_em = get_element_emergent(el)

        # Ensure Module 0 effective phase temps are evaluated cleanly
        _melt_k, _boil_k = safe_effective_phase_temps(el, mc.local_pressure_atm)
        phase_day = safe_determine_matter_state(el, mc.temp_day_peak_K, mc.local_pressure_atm)
        phase_night = safe_determine_matter_state(el, mc.temp_night_min_K, mc.local_pressure_atm)

        if phase_day == phase_night:
            candidates = [("CONTINUOUS", phase_day)]
        else:
            candidates = [("DAY_PEAK", phase_day), ("NIGHT_MIN", phase_night)]

        # Basin trapping amplifies heavy gases, liquid metals, and supercritical fluids in trenches
        is_liquid_metal = bool(el_em.get("liquid_metal_solvent", False))
        trapping_boost = 1.0 + topo.basin_trapping_factor * (
            0.55 if (is_liquid_metal or el_density >= 2.0) else 0.2
        )

        for window_label, raw_phase in candidates:
            state_prim = safe_resolve_state_primitive(ctx, el, raw_phase)
            state_prim_id = str(getattr(state_prim, "id", f"STATE_{raw_phase}"))
            visual_ref = safe_visual_baseline_ref(state_prim)
            st_em = get_state_emergent(state_prim)

            flags: list[str] = []
            if el_em.get("sublimation_at_1atm"):
                flags.append("sublimation_at_1atm")
            lambda_k = el_em.get("superfluid_lambda_K")
            if isinstance(lambda_k, (int, float)) and mc.temp_night_min_K <= float(lambda_k):
                flags.append("superfluid_lambda_K")
            if is_liquid_metal:
                flags.append("liquid_metal_solvent")
            if el_em.get("amalgam_capable"):
                flags.append("amalgam_capable")
            if el_em.get("pyrophoric_in_O2") and ("O2" in abundances or "O" in abundances):
                flags.append("pyrophoric_in_O2")
            if el_em.get("hydrogen_bond_network"):
                flags.append("hydrogen_bond_network")

            if st_em.get("zero_surface_tension"):
                flags.append("zero_surface_tension")
            if st_em.get("rosensweig_instability_spikes"):
                flags.append("rosensweig_instability_spikes")
            if st_em.get("dusty_plasma_lattice_capable"):
                flags.append("dusty_plasma_lattice_capable")

            # Supercritical trapping boost in deep basins
            sc_boost = 1.25 if (raw_phase == "SUPERCRITICAL" and topo.basin_trapping_factor > 0.5) else 1.0
            pool_abundance = clamp_finite(base_abundance * trapping_boost * sc_boost, 0.0, 1.0, base_abundance)

            if raw_phase in ("LIQUID", "SUPERCRITICAL"):
                liquid_or_sc_densities.append((el_density, pool_abundance))

            pools.append(
                SolventPool(
                    element_id=elem_id,
                    phase_window=window_label,
                    raw_phase=raw_phase,
                    state_primitive_id=state_prim_id,
                    pool_abundance=pool_abundance,
                    special_flags=tuple(sorted(set(flags))),
                    visual_baseline_ref=visual_ref,
                )
            )

    if liquid_or_sc_densities:
        total_w = sum(w for _, w in liquid_or_sc_densities)
        dominant_density = (
            sum(d * w for d, w in liquid_or_sc_densities) / total_w
            if total_w > 0.0
            else 1.0
        )
    else:
        dominant_density = 0.0

    # Terrain physics: wind shear driven by rotation + pressure + altitude exposure
    alt_exposure = clamp_finite((topo.coordinates.elevation_m + 5000.0) / 20000.0, 0.05, 1.0, 0.4)
    rot_wind = clamp_finite(24.0 / globals_data.rotation_hours, 0.1, 2.5, 1.0)
    wind_shear = clamp_finite(
        gas_pressure_factor * rot_wind * alt_exposure * (1.0 - 0.55 * mc.mountain_shadow_factor),
        0.0,
        1.0,
        0.2,
    )

    fluid_erosion = clamp_finite(sum(w for _, w in liquid_or_sc_densities) * 0.65, 0.0, 1.0, 0.0)
    erosion_rate = clamp_finite(0.55 * fluid_erosion + 0.45 * wind_shear, 0.0, 1.0, 0.1)

    # Spire formation peaks under wind shear, lower gravity, and condensation/precipitating terrain
    spire_formation_index = clamp_finite(
        (0.45 * wind_shear + 0.35 * mc.cloud_condensation_index + 0.20 * (1.0 / max(globals_data.gravity_g, 0.3)))
        * (0.4 + 0.6 * alt_exposure),
        0.0,
        1.0,
        0.1,
    )

    terrain = TerrainPhysics(
        erosion_rate=erosion_rate,
        wind_shear=wind_shear,
        dominant_surface_fluid_density=clamp_finite(dominant_density, 0.0, 30.0, 0.0),
        spire_formation_index=spire_formation_index,
    )
    return tuple(pools), terrain
