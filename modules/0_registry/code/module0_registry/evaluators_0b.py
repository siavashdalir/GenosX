"""Deterministic state mapping, mobility/buoyancy, and pool shader evaluators for 0B."""

from __future__ import annotations

from .models_0a import ElementPrimitive
from .models_0b import (
    MobilityBuoyancyResult,
    PerturbationStressResult,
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


def classify_boundary_severity(snapshot, severity: float) -> str:
    """Classify an unbuffered event as NONE, PERIOD, ERA, or EON."""
    s0b = getattr(snapshot, "s0b", snapshot)
    value = require_unit_interval(severity, "severity")
    label = "NONE"
    for name in ("PERIOD", "ERA", "EON"):
        if value >= s0b.timescale.boundary_severity_thresholds[name]:
            label = name
    return label


def evaluate_perturbation_stress(
    snapshot,
    perturbation_id: str,
    severity: float,
    biome_depth_or_exposure: float,
    has_refugia: bool = False,
) -> PerturbationStressResult:
    """
    Evaluate the local impact of a geological/climatic perturbation.

    ``biome_depth_or_exposure`` uses a normalized burial-depth convention: 0 is
    fully exposed and 1 is maximally buffered depth. ``has_refugia`` applies the
    mean of the descriptor's deep-trench, subsurface, and vent survival biases;
    the caller can retain the exact descriptor mapping for a more specific
    habitat implementation downstream. Boundary severity always uses the
    unbuffered event severity.
    """
    s0b = getattr(snapshot, "s0b", snapshot)
    if perturbation_id not in s0b.perturbations:
        raise ValueError(f"Unknown perturbation_id: {perturbation_id}")
    desc = s0b.perturbations[perturbation_id]
    sev = require_unit_interval(severity, "severity")
    low, high = desc.severity_range
    if not low <= sev <= high:
        raise ValueError(f"severity {sev} outside {perturbation_id} range [{low}, {high}]")
    depth = require_unit_interval(biome_depth_or_exposure, "biome_depth_or_exposure")
    exposure = 1.0 - depth

    refuge_bias = sum(desc.refugia_survival_bias.values()) / len(desc.refugia_survival_bias)
    depth_buffer = 1.0 - desc.depth_attenuation * depth
    refuge_buffer = 1.0 - refuge_bias if has_refugia else 1.0
    effective_stress = min(1.0, sev * depth_buffer * refuge_buffer)
    survival_fraction = 1.0 - effective_stress

    connectivity_sign = {"OPEN": 1.0, "CLOSE": -1.0, "NEUTRAL": 0.0}[desc.biome_connectivity_mode]
    connectivity_delta = (
        connectivity_sign * desc.biome_connectivity_magnitude * sev * exposure
    )
    connectivity_effect = (
        "OPENS" if connectivity_delta > 0.0 else
        "CLOSES" if connectivity_delta < 0.0 else "NEUTRAL"
    )
    realm_bleed = 1.0 + (desc.realm_bleed_multiplier - 1.0) * sev * exposure

    return PerturbationStressResult(
        perturbation_id=perturbation_id,
        severity=sev,
        biome_depth_or_exposure=depth,
        has_refugia=bool(has_refugia),
        effective_stress=round(effective_stress, 6),
        survival_fraction=round(survival_fraction, 6),
        connectivity_delta=round(connectivity_delta, 6),
        connectivity_effect=connectivity_effect,
        realm_bleed_multiplier=round(realm_bleed, 6),
        boundary_class=classify_boundary_severity(s0b, sev),
        duration_myr_range=desc.duration_myr_range,
        affected_biome_strata=desc.affected_biome_strata,
    )
