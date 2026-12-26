"""Deterministic evaluators for 0C physical primitives & exotic thermodynamic balance laws."""

from __future__ import annotations

import math

from .models_0c import (
    ExoticActivationResult,
    ExoticPrimitive,
    PhysicalActivationResult,
    PhysicalPrimitive,
)
from .validators import require_positive, require_unit_interval


def evaluate_physical_primitive(
    primitive: PhysicalPrimitive,
    mass_kg: float,
    stat_value: float,
    active_realm_level: str,
    mass_reference_kg: float = 50.0,
) -> PhysicalActivationResult:
    """Evaluate potency, mass scaling, and energy cost of a 0C physical primitive."""
    mass = require_positive(mass_kg, "mass_kg")
    stat = max(0.0, float(stat_value))

    if active_realm_level not in primitive.valid_realm_levels:
        return PhysicalActivationResult(
            primitive_id=primitive.id,
            allowed=False,
            reason=f"Invalid realm_level {active_realm_level} for {primitive.id}",
            effective_energy_cost=0.0,
            effective_cooldown_s=primitive.base_cooldown_s,
            potency_multiplier=0.0,
        )

    mass_ratio = max(0.05, mass / mass_reference_kg)
    potency = max(0.1, (1.0 + 0.02 * stat) * (mass_ratio ** primitive.mass_scaling_exponent))
    energy_cost = primitive.base_energy_cost * (0.75 + 0.25 * math.sqrt(mass_ratio))
    cooldown = max(0.1, primitive.base_cooldown_s / (1.0 + 0.005 * stat))

    return PhysicalActivationResult(
        primitive_id=primitive.id,
        allowed=True,
        reason="OK",
        effective_energy_cost=round(energy_cost, 3),
        effective_cooldown_s=round(cooldown, 3),
        potency_multiplier=round(potency, 4),
    )


def evaluate_exotic_activation(
    exotic: ExoticPrimitive,
    mass_kg: float,
    complexity_tier: int,
    realm_purity: float,
    active_realm_level: str,
    available_energy: float,
    satisfied_preconditions: frozenset[str] = frozenset(),
    mass_reference_kg: float = 50.0,
) -> ExoticActivationResult:
    """
    Enforce Exotic Primitive Thermodynamic Balance Matrix:
    - Realm validity & state-specific mechanical mutation
    - Information precondition gate (NONE, LINE_OF_SIGHT, MAPPED_MEMORY, CONTACT_SCAN)
    - Energy floor + complexity-scaled entropy tax
    - Mass-to-range exponent limit (heavier bodies suffer range reduction)
    - Purity cooldown curve & biological backlash calculation
    """
    mass = require_positive(mass_kg, "mass_kg")
    tier = max(1, int(complexity_tier))
    purity = require_unit_interval(realm_purity, "realm_purity")
    energy_avail = max(0.0, float(available_energy))

    if active_realm_level not in exotic.realm_state_mutations:
        return ExoticActivationResult(
            exotic_id=exotic.id,
            allowed=False,
            denial_reason=f"Realm level {active_realm_level} unsupported by {exotic.id}",
            mutation_mode="NONE",
            mechanical_effect="",
            total_energy_cost=0.0,
            effective_range_m=0.0,
            effective_cooldown_s=exotic.purity_cooldown_curve.base_cooldown_s,
            backlash_type=exotic.biological_backlash.backlash_type,
            backlash_severity=0.0,
        )

    mutation = exotic.realm_state_mutations[active_realm_level]

    if (
        exotic.information_precondition != "NONE"
        and exotic.information_precondition not in satisfied_preconditions
    ):
        return ExoticActivationResult(
            exotic_id=exotic.id,
            allowed=False,
            denial_reason=(
                f"Missing information_precondition: {exotic.information_precondition}"
            ),
            mutation_mode=mutation.mutation_mode,
            mechanical_effect=mutation.mechanical_effect,
            total_energy_cost=0.0,
            effective_range_m=0.0,
            effective_cooldown_s=exotic.purity_cooldown_curve.base_cooldown_s,
            backlash_type=exotic.biological_backlash.backlash_type,
            backlash_severity=0.0,
        )

    total_energy = (
        exotic.energy_floor + exotic.entropy_tax * (1.0 + 0.35 * (tier - 1))
    ) * mutation.energy_multiplier

    mass_ratio = max(0.05, mass / mass_reference_kg)
    eff_range = max(
        0.5,
        exotic.base_range_m
        * mutation.range_multiplier
        * (mass_ratio ** exotic.mass_to_range_exponent),
    )

    curve = exotic.purity_cooldown_curve
    eff_cooldown = curve.min_cooldown_s + (
        curve.base_cooldown_s - curve.min_cooldown_s
    ) * math.exp(-curve.purity_decay_rate * purity)

    overload_ratio = max(0.0, (total_energy - energy_avail) / max(1.0, total_energy))
    backlash_severity = min(
        1.0,
        exotic.biological_backlash.severity_base * (1.0 - 0.30 * purity)
        + exotic.biological_backlash.overload_penalty_slope * overload_ratio,
    )

    if energy_avail < total_energy:
        return ExoticActivationResult(
            exotic_id=exotic.id,
            allowed=False,
            denial_reason=(
                f"Insufficient energy ({energy_avail:.2f} < {total_energy:.2f})"
            ),
            mutation_mode=mutation.mutation_mode,
            mechanical_effect=mutation.mechanical_effect,
            total_energy_cost=round(total_energy, 3),
            effective_range_m=round(eff_range, 3),
            effective_cooldown_s=round(eff_cooldown, 3),
            backlash_type=exotic.biological_backlash.backlash_type,
            backlash_severity=round(backlash_severity, 4),
        )

    return ExoticActivationResult(
        exotic_id=exotic.id,
        allowed=True,
        denial_reason="",
        mutation_mode=mutation.mutation_mode,
        mechanical_effect=mutation.mechanical_effect,
        total_energy_cost=round(total_energy, 3),
        effective_range_m=round(eff_range, 3),
        effective_cooldown_s=round(eff_cooldown, 3),
        backlash_type=exotic.biological_backlash.backlash_type,
        backlash_severity=round(backlash_severity, 4),
    )
