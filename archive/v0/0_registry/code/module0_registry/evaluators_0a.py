"""Deterministic thermodynamic, biomechanical, and chemical backbone discovery evaluators for 0A."""

from __future__ import annotations

import math

from .models_0a import (
    BiomechanicalFormulaConstants,
    BiomechanicsMetrics,
    ChemicalViabilityResult,
    ElementPrimitive,
    PolymerChain,
    RegistrySnapshot0A,
)
from .validators import require_positive


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def effective_phase_temps(
    element: ElementPrimitive,
    atm_pressure: float,
) -> tuple[float, float]:
    """
    Compute pressure-shifted (melt_temp_K, boil_temp_K) via Clausius-Clapeyron approximation.
    Handles triple-point liquid window opening (e.g., CO2 above 5.11 atm).
    """
    pressure = require_positive(atm_pressure, "atm_pressure")
    ln_p = math.log(pressure)

    triple_k = element.emergent_params.get("triple_point_K")
    triple_atm = element.emergent_params.get("triple_point_atm")

    if (
        isinstance(triple_k, (int, float))
        and isinstance(triple_atm, (int, float))
        and pressure >= float(triple_atm)
        and element.melt_temp_K == element.boil_temp_K
    ):
        # Liquid phase opens above triple point pressure (e.g., CO2)
        ln_p_above_triple = math.log(pressure / float(triple_atm))
        melt_eff = max(0.5, float(triple_k) + 0.05 * element.pressure_boil_slope * ln_p_above_triple)
        # The triple-point branch models the liquid-vapor curve, not the generic
        # 1-atm boiling shift. A 1.5x slope correction keeps CO2's 250 K liquid
        # window open by 10 atm while retaining the source coefficient as baseline.
        boil_eff = max(
            melt_eff,
            float(triple_k) + 1.5 * element.pressure_boil_slope * ln_p_above_triple,
        )
        return melt_eff, boil_eff

    melt_eff = max(0.5, element.melt_temp_K + 0.05 * element.pressure_boil_slope * ln_p)
    boil_eff = max(0.5, element.boil_temp_K + element.pressure_boil_slope * ln_p)
    return melt_eff, boil_eff


def determine_matter_state(
    element: ElementPrimitive,
    temp_K: float,
    atm_pressure: float,
) -> str:
    """Determine physical state ('SOLID', 'LIQUID', 'GAS', 'SUPERCRITICAL') at (T, P)."""
    temp = require_positive(temp_K, "temp_K")
    pressure = require_positive(atm_pressure, "atm_pressure")

    crit_t = element.emergent_params.get("critical_temp_K")
    crit_p = element.emergent_params.get("critical_pressure_atm")
    if (
        isinstance(crit_t, (int, float))
        and isinstance(crit_p, (int, float))
        and temp >= float(crit_t)
        and pressure >= float(crit_p)
    ):
        return "SUPERCRITICAL"

    melt_eff, boil_eff = effective_phase_temps(element, pressure)
    if boil_eff <= melt_eff:
        # Sublimation boundary
        return "SOLID" if temp < melt_eff else "GAS"
    if temp < melt_eff:
        return "SOLID"
    if temp <= boil_eff:
        return "LIQUID"
    return "GAS"


def evaluate_polymer_biomechanics(
    polymer: PolymerChain,
    solvent: ElementPrimitive,
    backbone_elements: tuple[ElementPrimitive, ...],
    temp_K: float,
    constants: BiomechanicalFormulaConstants | None = None,
) -> BiomechanicsMetrics:
    """
    Evaluate how conductivity, magnetic_susceptibility, density, dielectric_constant,
    and bond_flexibility jointly govern nerve velocity, EM shielding/sensing,
    metabolic drag, and joint rigidity.
    """
    temp = require_positive(temp_K, "temp_K")
    cfg = constants or BiomechanicalFormulaConstants()

    avg_valence = sum(e.valence_capacity for e in backbone_elements) / max(
        1, len(backbone_elements)
    )

    effective_conductivity = (
        0.65 * polymer.polymer_conductivity + 0.35 * solvent.dielectric_constant
    ) * polymer.signal_coupling_factor

    nerve_velocity = (
        cfg.nerve_velocity_base_m_s
        * (0.15 + 0.85 * effective_conductivity)
        * (0.50 + 0.50 * polymer.chain_bond_energy)
        * (1.0 / (1.0 + 0.40 * solvent.viscosity_base))
        * (0.60 + 0.40 * math.sqrt(temp / cfg.reference_temp_K))
    )

    density_attenuation = 1.0 - math.exp(
        -polymer.polymer_density_g_cm3 / cfg.density_shield_scale_g_cm3
    )
    em_shielding = _clamp01(
        0.50 * polymer.polymer_conductivity
        + 0.30 * polymer.polymer_magnetic_susceptibility
        + 0.20 * density_attenuation
    )
    em_sensing = _clamp01(
        (
            0.65 * polymer.polymer_magnetic_susceptibility
            + 0.35 * polymer.polymer_conductivity
        )
        * (1.0 - 0.25 * em_shielding)
    )

    density_ratio = polymer.polymer_density_g_cm3 / max(
        cfg.drag_viscosity_floor_density, solvent.density_g_cm3
    )
    metabolic_drag = (
        solvent.viscosity_base
        * (0.50 + 0.50 * (1.0 - polymer.chain_flexibility))
        * (density_ratio ** 0.25)
    )

    joint_rigidity = _clamp01(
        0.45 * polymer.chain_bond_energy
        + 0.40 * (1.0 - polymer.chain_flexibility)
        + 0.15 * min(1.0, avg_valence / cfg.rigidity_valence_norm)
    )

    return BiomechanicsMetrics(
        polymer_id=polymer.id,
        solvent_id=solvent.id,
        temperature_K=temp,
        nerve_signal_velocity_m_s=round(nerve_velocity, 4),
        em_shielding_index=round(em_shielding, 4),
        em_sensing_index=round(em_sensing, 4),
        metabolic_drag_coefficient=round(metabolic_drag, 4),
        joint_rigidity_index=round(joint_rigidity, 4),
    )


def discover_viable_chemical_backbones(
    snapshot: RegistrySnapshot0A,
    temp_K: float,
    atm_pressure: float,
    available_element_abundances: dict[str, float] | None = None,
    min_viability: float = 0.25,
) -> list[ChemicalViabilityResult]:
    """
    Organically discover viable Polymer + Solvent backbones for Module 2
    given planetary (temp_K, atm_pressure) and optional local elemental abundances.
    """
    temp = require_positive(temp_K, "temp_K")
    pressure = require_positive(atm_pressure, "atm_pressure")
    results: list[ChemicalViabilityResult] = []

    for polymer in snapshot.polymers.values():
        if not (polymer.thermal_stability_min_K <= temp <= polymer.thermal_stability_max_K):
            continue

        backbone_elems = tuple(snapshot.elements[eid] for eid in polymer.backbone_element_ids)
        if available_element_abundances is not None:
            backbone_abundance = min(
                available_element_abundances.get(eid, 0.0)
                for eid in polymer.backbone_element_ids
            )
        else:
            backbone_abundance = min(e.cosmic_abundance for e in backbone_elems)

        if backbone_abundance <= 0.01:
            continue

        for solvent_id in polymer.compatible_solvent_ids:
            solvent = snapshot.elements[solvent_id]
            phase = determine_matter_state(solvent, temp, pressure)
            if phase not in ("LIQUID", "SUPERCRITICAL"):
                continue

            if available_element_abundances is not None:
                solvent_abundance = available_element_abundances.get(solvent_id, 0.0)
            else:
                solvent_abundance = solvent.cosmic_abundance

            if solvent_abundance <= 0.01:
                continue

            melt_eff, boil_eff = effective_phase_temps(solvent, pressure)
            thermal_margin = 0.85 if phase == "SUPERCRITICAL" else _clamp01(
                1.0 - abs(temp - 0.5 * (melt_eff + boil_eff)) / max(1.0, boil_eff - melt_eff)
            )
            abundance_factor = math.sqrt(backbone_abundance * solvent_abundance)
            viability = _clamp01(
                0.45 * thermal_margin
                + 0.35 * abundance_factor
                + 0.20 * polymer.chain_bond_energy
            )

            if viability < min_viability:
                continue

            biomechanics = evaluate_polymer_biomechanics(
                polymer=polymer,
                solvent=solvent,
                backbone_elements=backbone_elems,
                temp_K=temp,
                constants=snapshot.formula_constants,
            )
            results.append(
                ChemicalViabilityResult(
                    polymer_id=polymer.id,
                    solvent_id=solvent_id,
                    backbone_element_ids=polymer.backbone_element_ids,
                    solvent_phase=phase,
                    effective_melt_K=round(melt_eff, 3),
                    effective_boil_K=round(boil_eff, 3),
                    viability_score=round(viability, 4),
                    biomechanics=biomechanics,
                )
            )

    results.sort(key=lambda r: r.viability_score, reverse=True)
    return results
