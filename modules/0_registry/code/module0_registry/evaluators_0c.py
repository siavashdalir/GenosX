"""Deterministic evaluators for 0C physical primitives & exotic thermodynamic balance laws."""

from __future__ import annotations

import hashlib
import math
import random
from typing import Mapping, Sequence

from .affinity import AFFINITY_AXES, l2_norm, l2_normalize
from .models_0c import (
    BacklashOutcome,
    PrimitiveMatch,
    ExoticActivationResult,
    ExoticPrimitive,
    PhysicalActivationResult,
    PhysicalPrimitive,
)
from .validators import require_finite, require_positive, require_unit_interval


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


# How each realm level projects onto the four medium axes. A supercritical fluid behaves as
# both gas and liquid; a generic compound is an even mix (pass a mapping to be specific).
_MEDIUM_AXES = ("AIR", "LIQUID", "SOLID", "PLASMA")
_MEDIUM_BLENDS: dict[str, tuple[float, float, float, float]] = {
    "AIR": (1.0, 0.0, 0.0, 0.0),
    "LIQUID": (0.0, 1.0, 0.0, 0.0),
    "SOLID": (0.0, 0.0, 1.0, 0.0),
    "PLASMA": (0.0, 0.0, 0.0, 1.0),
    "SUPERCRITICAL": (0.5, 0.5, 0.0, 0.0),
    "COMPOUND": (0.25, 0.25, 0.25, 0.25),
}
_ROLE_AXES = {
    "COGNITIVE": "cognitive_signal_coupling",
    "DEFENSIVE": "defensive_shell_role",
    "PREDATORY": "predatory_harvester_role",
    "MOBILITY": "mobility_locomotion_role",
}
_METABOLIC_FULL_SCALE = 200.0  # the 0D metabolic_rate soft cap


def _logistic(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-max(-60.0, min(60.0, x))))


def build_environmental_affinity_context(
    temp_K: float,
    pressure_atm: float,
    medium_state: str | Mapping[str, float],
    metabolic_rate: float,
    role_intent: str | Mapping[str, float] = "NONE",
    realm_bleed_level: float = 0.0,
) -> tuple[float, ...]:
    """
    Build an L2-normalised vector in AFFINITY_AXES order.

    medium_state: a realm level, or {realm_level: weight} for mixtures.
    metabolic_rate: 0D stat units (200 saturates).
    role_intent: 'COGNITIVE', 'DEFENSIVE', 'PREDATORY', 'MOBILITY', 'BALANCED', 'NONE',
                 or {role: weight}.
    """
    temp = require_positive(temp_K, "temp_K")
    pressure = require_positive(pressure_atm, "pressure_atm")
    metabolic = require_finite(metabolic_rate, "metabolic_rate")
    if metabolic < 0.0:
        raise ValueError("metabolic_rate must be >= 0")
    bleed = require_unit_interval(realm_bleed_level, "realm_bleed_level")

    axes = dict.fromkeys(AFFINITY_AXES, 0.0)

    cryo = _logistic((220.0 - temp) / 25.0)
    torrid = _logistic((temp - 360.0) / 25.0)
    axes["thermal_cryogenic"] = cryo
    axes["thermal_torrid"] = torrid
    axes["thermal_temperate"] = max(0.0, 1.0 - cryo - torrid)

    log_p = math.log10(pressure)
    vacuum = _logistic((math.log10(0.3) - log_p) / 0.15)
    abyssal = _logistic((log_p - math.log10(50.0)) / 0.2)
    if medium_state == "SUPERCRITICAL":
        abyssal = 1.0
        vacuum = 0.0
    axes["pressure_low_vac"] = vacuum
    axes["pressure_abyssal_supercritical"] = abyssal
    axes["pressure_ambient"] = max(0.0, 1.0 - vacuum - abyssal)

    mix = {medium_state: 1.0} if isinstance(medium_state, str) else dict(medium_state)
    if not mix or set(mix) - set(_MEDIUM_BLENDS):
        raise ValueError(f"Unknown medium_state: {medium_state!r}")
    weights = {k: require_finite(v, f"medium[{k}]") for k, v in mix.items()}
    total = sum(weights.values())
    if total <= 0.0 or min(weights.values()) < 0.0:
        raise ValueError("medium weights must be >= 0 with a positive sum")
    for realm, weight in weights.items():
        for name, share in zip(_MEDIUM_AXES, _MEDIUM_BLENDS[realm]):
            axis = AFFINITY_AXES[6 + _MEDIUM_AXES.index(name)]
            axes[axis] += share * weight / total

    axes["metabolic_coupling"] = min(1.0, metabolic / _METABOLIC_FULL_SCALE)

    if role_intent == "NONE":
        roles: dict[str, float] = {}
    elif role_intent == "BALANCED":
        roles = dict.fromkeys(_ROLE_AXES, 0.25)
    elif isinstance(role_intent, str):
        roles = {role_intent: 1.0}
    else:
        roles = dict(role_intent)
    if set(roles) - set(_ROLE_AXES):
        raise ValueError(f"Unknown role_intent: {role_intent!r}")
    for role, weight in roles.items():
        axes[_ROLE_AXES[role]] = require_unit_interval(weight, f"role[{role}]")

    axes["realm_bleed_sensitivity"] = bleed
    return l2_normalize([axes[a] for a in AFFINITY_AXES])


def score_and_sample_primitives(
    snapshot_or_context=None,
    context_vector: Sequence[float] | None = None,
    candidate_ids: Sequence[str] | None = None,
    pool_type: str = "ALL",
    temperature: float = 0.45,
    already_selected_ids: Sequence[str] = (),
    diversity_penalty: float = 0.35,
    seed: int = 0,
    k: int = 1,
    active_realm_level: str | None = None,
    *,
    snapshot=None,
) -> list[PrimitiveMatch]:
    """
    Cosine affinity plus seeded softmax sampling without replacement.

    adjusted = affinity - diversity_penalty * (times the id appears in already_selected_ids).
    active_realm_level, when given, removes primitives that cannot act in that realm.
    probability is the chance of each match on the draw that selected it.
    Raises ValueError instead of substituting a default when nothing is eligible.
    """
    # Accept both published calling conventions:
    #   score_and_sample_primitives(snapshot, context_vector, ...)
    #   score_and_sample_primitives(context_vector, ..., snapshot=snapshot)
    if snapshot is None:
        snapshot = snapshot_or_context
        if snapshot is None or context_vector is None:
            raise ValueError("snapshot and context_vector are required")
    elif snapshot_or_context is None:
        if context_vector is None:
            raise ValueError("context_vector is required")
    else:
        if context_vector is not None:
            raise ValueError("Do not pass context_vector twice")
        context_vector = snapshot_or_context
    s0c = getattr(snapshot, "s0c", snapshot)
    if pool_type not in ("ALL", "PHYSICAL", "EXOTIC"):
        raise ValueError(f"Unknown pool_type: {pool_type}")
    temp = require_positive(temperature, "temperature")
    penalty = require_finite(diversity_penalty, "diversity_penalty")
    if penalty < 0.0:
        raise ValueError("diversity_penalty must be >= 0")
    if k < 1:
        raise ValueError("k must be >= 1")

    context = tuple(require_finite(v, "context_vector") for v in context_vector)
    if len(context) != len(AFFINITY_AXES):
        raise ValueError(f"context_vector must have {len(AFFINITY_AXES)} entries")
    norm = l2_norm(context)
    if norm <= 0.0:
        raise ValueError("context_vector must be non-zero")

    pool: dict[str, tuple[str, object]] = {}
    if pool_type in ("ALL", "PHYSICAL"):
        pool.update({i: ("PHYSICAL", p) for i, p in s0c.physical_primitives.items()})
    if pool_type in ("ALL", "EXOTIC"):
        pool.update({i: ("EXOTIC", p) for i, p in s0c.exotic_primitives.items()})
    if candidate_ids is not None:
        unknown = set(candidate_ids) - set(pool)
        if unknown:
            raise ValueError(f"Unknown candidate_ids for pool {pool_type}: {sorted(unknown)}")
        pool = {i: pool[i] for i in set(candidate_ids)}
    if active_realm_level is not None:
        pool = {i: v for i, v in pool.items() if active_realm_level in v[1].valid_realm_levels}
    if not pool:
        raise ValueError("No eligible primitives to sample")

    scored = []
    for pid in sorted(pool):
        kind, prim = pool[pid]
        affinity = sum(a * b for a, b in zip(context, prim.affinity_vector)) / norm
        adjusted = affinity - penalty * list(already_selected_ids).count(pid)
        scored.append((pid, kind, prim, affinity, adjusted))

    rng = random.Random(seed)
    matches: list[PrimitiveMatch] = []
    while scored and len(matches) < k:
        top = max(row[4] for row in scored)
        weights = [math.exp((row[4] - top) / temp) for row in scored]
        total = sum(weights)
        index = rng.choices(range(len(scored)), weights=weights)[0]
        pid, kind, prim, affinity, adjusted = scored.pop(index)
        matches.append(
            PrimitiveMatch(
                primitive_id=pid,
                pool=kind,
                rank=len(matches) + 1,
                affinity=round(affinity, 6),
                adjusted_score=round(adjusted, 6),
                probability=round(weights[index] / total, 6),
                valid_realm_levels=tuple(sorted(prim.valid_realm_levels)),
                survival_domain_role=prim.survival_domain_role,
            )
        )
    return matches


def resolve_contextual_backlash(
    snapshot,
    primitive_id: str,
    polymer_id: str,
    solvent_id: str,
    medium_state: str,
    intensity: float = 1.0,
    seed: int = 0,
) -> BacklashOutcome:
    """Pick a backlash family for this primitive in this host and medium, then scale it."""
    s0c = getattr(snapshot, "s0c", snapshot)
    primitive = s0c.physical_primitives.get(primitive_id) or s0c.exotic_primitives.get(primitive_id)
    if primitive is None:
        raise ValueError(f"Unknown primitive_id: {primitive_id}")
    for value, table, label in (
        (polymer_id, s0c.polymer_modifiers, "polymer_id"),
        (solvent_id, s0c.solvent_modifiers, "solvent_id"),
        (medium_state, s0c.medium_modifiers, "medium_state"),
    ):
        if value not in table:
            raise ValueError(f"Unknown {label}: {value}")
    strength = require_finite(intensity, "intensity")
    if strength < 0.0:
        raise ValueError("intensity must be >= 0")

    modulation: dict[str, float] = {}
    for family_id in primitive.backlash_candidates:
        i = s0c.family_order.index(family_id)
        modulation[family_id] = (
            s0c.polymer_modifiers[polymer_id][i]
            * s0c.solvent_modifiers[solvent_id][i]
            * s0c.medium_modifiers[medium_state][i]
        )
    families = sorted(modulation)
    weights = [primitive.backlash_candidates[f] * modulation[f] for f in families]
    total = sum(weights)

    key = f"{seed}|{primitive_id}|{polymer_id}|{solvent_id}|{medium_state}".encode("utf-8")
    rng = random.Random(int.from_bytes(hashlib.sha256(key).digest()[:8], "big"))
    chosen = rng.choices(families, weights=weights)[0]

    family = s0c.backlash_families[chosen]
    scale = strength * math.sqrt(max(0.25, min(1.75, modulation[chosen])))
    return BacklashOutcome(
        primitive_id=primitive_id,
        polymer_id=polymer_id,
        solvent_id=solvent_id,
        medium_state=medium_state,
        family_id=chosen,
        severity=round(min(1.0, family.base_severity * scale), 4),
        recovery_time_s=round(family.recovery_time_s * scale, 3),
        recovery_energy_cost=round(family.recovery_energy_cost * scale, 3),
        intensity=strength,
        candidate_probabilities=tuple(
            (f, round(w / total, 6)) for f, w in zip(families, weights)
        ),
        recovery_cooldown_s=round(family.recovery_cooldown_s * scale, 3),
    )
