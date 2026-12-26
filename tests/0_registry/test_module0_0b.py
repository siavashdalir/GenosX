"""Pytest verification suite for Module 0B (state_of_matter_primitives)."""

from __future__ import annotations

from pathlib import Path

import pytest

from module0_registry import RegistryLoadError
from module0_registry.evaluators_0b import (
    compute_mobility_and_buoyancy,
    get_pool_visual_baseline,
    resolve_element_state_primitive,
)
from module0_registry.loader_0a import Module0Registry0A
from module0_registry.loader_0b import Module0Registry0B

ROOT_DATA = Path(__file__).resolve().parents[2] / "modules" / "0_registry" / "data"


def test_load_production_0b_states_cleanly() -> None:
    snap = Module0Registry0B(ROOT_DATA / "0b").load(strict=True)
    assert not snap.is_fallback
    assert len(snap.states) == 11
    assert snap.quarantine_reasons == ()
    assert snap.states["MAGNETIC_FERROFLUID"].state_category == "COMPOUND"
    assert snap.states["FIELD_PLASMA_CONDENSATE"].realm_level == "PLASMA"


def test_resolve_0a_elements_to_0b_states_and_shaders() -> None:
    snap_0a = Module0Registry0A(ROOT_DATA / "0a").load(strict=True)
    snap_0b = Module0Registry0B(ROOT_DATA / "0b").load(strict=True)

    h2o_state = resolve_element_state_primitive(snap_0b, snap_0a.elements["H2O"], "LIQUID")
    hg_state = resolve_element_state_primitive(snap_0b, snap_0a.elements["Hg"], "LIQUID")
    ch4_state = resolve_element_state_primitive(snap_0b, snap_0a.elements["CH4"], "LIQUID")

    assert h2o_state.id == "LIQUID_POLAR"
    assert hg_state.id == "LIQUID_METALLIC"
    assert ch4_state.id == "LIQUID_NONPOLAR"

    shader = get_pool_visual_baseline(hg_state)
    assert shader.pool_archetype == "VISCOUS_POOL"
    assert shader.em_field_coupling > 0.9


def test_mobility_and_buoyancy_physics() -> None:
    snap_0b = Module0Registry0B(ROOT_DATA / "0b").load(strict=True)
    liquid = snap_0b.states["LIQUID_POLAR"]
    gas = snap_0b.states["GAS_AEROSOL"]

    swim = compute_mobility_and_buoyancy(liquid, 1.05, 1.0, streamlining_factor=0.8)
    fly = compute_mobility_and_buoyancy(gas, 0.40, 0.0012, streamlining_factor=0.8)

    assert swim.effective_buoyancy > fly.effective_buoyancy
    assert fly.effective_drag < swim.effective_drag


def test_missing_columns_raises_without_0b_fallback(tmp_path: Path) -> None:
    (tmp_path / "state_of_matter_primitives.csv").write_text("id,name\nX,Bad\n", encoding="utf-8")
    with pytest.raises(RegistryLoadError):
        Module0Registry0B(tmp_path).load(strict=False)
