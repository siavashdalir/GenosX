"""Pytest verification suite for Module 0C (physical & exotic primitives)."""

from __future__ import annotations

from pathlib import Path

from module0_registry.evaluators_0c import (
    evaluate_exotic_activation,
    evaluate_physical_primitive,
)
from module0_registry.loader_0b import Module0Registry0B
from module0_registry.loader_0c import Module0Registry0C

ROOT_DATA = Path(__file__).resolve().parents[2] / "modules" / "0_registry" / "data"


def test_load_production_0c_with_0b_cross_refs() -> None:
    snap_0b = Module0Registry0B(ROOT_DATA / "0b").load(strict=True)
    snap_0c = Module0Registry0C(
        ROOT_DATA / "0c", valid_0b_state_ids=set(snap_0b.states.keys())
    ).load(strict=True)

    assert not snap_0c.is_fallback
    assert len(snap_0c.physical_primitives) == 14
    assert len(snap_0c.exotic_primitives) == 11
    assert "PHASE_PERTURBATION" in snap_0c.physical_primitives
    assert "SPATIAL_DISCONTINUITY" in snap_0c.exotic_primitives


def test_teleport_requires_mapped_memory_and_scales_with_mass_and_purity() -> None:
    snap_0c = Module0Registry0C(ROOT_DATA / "0c").load(strict=True)
    tp = snap_0c.exotic_primitives["SPATIAL_DISCONTINUITY"]

    # Blocked without MAPPED_MEMORY
    denied = evaluate_exotic_activation(
        tp,
        mass_kg=50.0,
        complexity_tier=3,
        realm_purity=0.5,
        active_realm_level="AIR",
        available_energy=200.0,
        satisfied_preconditions=frozenset({"LINE_OF_SIGHT"}),
    )
    assert not denied.allowed
    assert "MAPPED_MEMORY" in denied.denial_reason

    # Allowed with MAPPED_MEMORY; heavier mass has shorter range, higher purity has shorter cooldown
    light_pure = evaluate_exotic_activation(
        tp,
        mass_kg=25.0,
        complexity_tier=3,
        realm_purity=0.9,
        active_realm_level="LIQUID",
        available_energy=200.0,
        satisfied_preconditions=frozenset({"MAPPED_MEMORY"}),
    )
    heavy_impure = evaluate_exotic_activation(
        tp,
        mass_kg=400.0,
        complexity_tier=3,
        realm_purity=0.1,
        active_realm_level="LIQUID",
        available_energy=200.0,
        satisfied_preconditions=frozenset({"MAPPED_MEMORY"}),
    )
    assert light_pure.allowed and heavy_impure.allowed
    assert light_pure.mutation_mode == "CAVITATION_WARP"
    assert light_pure.effective_range_m > heavy_impure.effective_range_m
    assert light_pure.effective_cooldown_s < heavy_impure.effective_cooldown_s


def test_physical_primitive_realm_gate_and_phase_perturbation() -> None:
    snap_0c = Module0Registry0C(ROOT_DATA / "0c").load(strict=True)
    phase_p = snap_0c.physical_primitives["PHASE_PERTURBATION"]

    ok = evaluate_physical_primitive(phase_p, mass_kg=40.0, stat_value=50.0, active_realm_level="LIQUID")
    blocked = evaluate_physical_primitive(phase_p, mass_kg=40.0, stat_value=50.0, active_realm_level="PLASMA")

    assert ok.allowed and ok.effective_energy_cost > 0.0
    assert not blocked.allowed
