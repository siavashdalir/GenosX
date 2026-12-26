"""Deterministic state mapping, mobility/buoyancy, and pool shader evaluators for 0B."""

from __future__ import annotations

from .models_0a import ElementPrimitive
from .models_0b import (
    MobilityBuoyancyResult,
    PoolVisualBaseline,
    RegistrySnapshot0B,
    StateOfMatterPrimitive,
)
from .validators import require_positive, require_unit_interval


def resolve_element_state_primitive(
    snapshot_0b: RegistrySnapshot0B,
    element: ElementPrimitive,
    phase_label: str,
) -> StateOfMatterPrimitive:
    """
    Map a 0A ElementPrimitive + phase ('SOLID', 'LIQUID', 'GAS', 'SUPERCRITICAL')
    to the corresponding 0B StateOfMatterPrimitive.
    """
    if phase_label == "SOLID":
        return snapshot_0b.states["SOLID_CRYSTAL"]
    if phase_label == "SUPERCRITICAL":
        return snapshot_0b.states["SUPERCRITICAL"]
    if phase_label == "GAS":
        return snapshot_0b.states["GAS_AEROSOL"]
    if phase_label == "LIQUID":
        if element.chemical_class in ("TRANSITION_METAL", "POST_TRANSITION_METAL"):
            return snapshot_0b.states["LIQUID_METALLIC"]
        if element.dielectric_constant >= 0.20:
            return snapshot_0b.states["LIQUID_POLAR"]
        return snapshot_0b.states["LIQUID_NONPOLAR"]
    raise ValueError(f"Unsupported phase_label: {phase_label}")


def compute_mobility_and_buoyancy(
    state: StateOfMatterPrimitive,
    creature_density_g_cm3: float,
    medium_density_g_cm3: float,
    streamlining_factor: float = 0.5,
) -> MobilityBuoyancyResult:
    """Compute effective drag, buoyancy support, and net locomotion efficiency."""
    c_dens = require_positive(creature_density_g_cm3, "creature_density_g_cm3")
    m_dens = require_positive(medium_density_g_cm3, "medium_density_g_cm3")
    stream = require_unit_interval(streamlining_factor, "streamlining_factor")

    effective_drag = state.mobility_drag_coeff * (1.0 - 0.55 * stream)
    density_ratio = m_dens / c_dens
    effective_buoyancy = max(
        0.0, min(1.0, state.buoyancy_support_factor * min(1.5, density_ratio))
    )
    net_efficiency = max(
        0.05, min(1.0, (1.0 - 0.70 * effective_drag) * (0.60 + 0.40 * effective_buoyancy))
    )

    return MobilityBuoyancyResult(
        state_id=state.id,
        effective_drag=round(effective_drag, 4),
        effective_buoyancy=round(effective_buoyancy, 4),
        net_locomotion_efficiency=round(net_efficiency, 4),
    )


def get_pool_visual_baseline(state: StateOfMatterPrimitive) -> PoolVisualBaseline:
    """Extract Module 5/5.5 solvent pool shader baseline properties."""
    return PoolVisualBaseline(
        state_id=state.id,
        pool_archetype=state.pool_archetype,
        refraction_index=state.shader_refraction_index,
        specular_base=state.shader_specular_base,
        turbulence_rate=state.shader_turbulence_rate,
        em_field_coupling=state.em_field_coupling,
    )
