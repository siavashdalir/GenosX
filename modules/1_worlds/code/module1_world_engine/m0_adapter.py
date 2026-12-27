"""Defensive adapter over Module 0 (module0_registry) snapshot and evaluators."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from module0_registry.evaluators_0a import (
    determine_matter_state,
    discover_viable_chemical_backbones,
    effective_phase_temps,
)
from module0_registry.evaluators_0b import (
    get_pool_visual_baseline,
    resolve_element_state_primitive,
)
from module0_registry.registry import Module0Registry


@dataclass
class Module0Context:
    registry: Any
    snapshot: Any
    s0a: Any
    s0b: Any
    fallback_active: bool
    elements_by_id: dict[str, Any]
    elements_by_symbol: dict[str, Any]
    states_by_id: dict[str, Any]


def _extract_collection(snapshot_part: Any, candidate_attrs: tuple[str, ...]) -> list[Any]:
    if snapshot_part is None:
        return []
    for attr in candidate_attrs:
        obj = getattr(snapshot_part, attr, None)
        if obj is not None:
            if isinstance(obj, Mapping):
                return list(obj.values())
            if isinstance(obj, (list, tuple, set)):
                return list(obj)
    if isinstance(snapshot_part, Mapping):
        return list(snapshot_part.values())
    return []


def load_module0_context(
    data_root: str | Path | None = None,
    snapshot: Any | None = None,
) -> Module0Context:
    """Load Module0Snapshot via Module0Registry or wrap an existing snapshot."""
    registry = None
    if snapshot is None:
        if data_root is None:
            raise ValueError("module0_data_dir is required for strict live Module 0 bootstrap.")
        snapshot = Module0Registry.require_live_snapshot(data_root)
        registry = None
    elif (getattr(snapshot, "state", None) != "ready_immutable"
          or bool(getattr(snapshot, "any_fallback", True))
          or tuple(getattr(snapshot, "cross_ref_warnings", ()))):
        raise ValueError("Injected Module 0 snapshots are accepted only when immutable, fallback-free, and warning-free.")

    s0a = getattr(snapshot, "s0a", None)
    s0b = getattr(snapshot, "s0b", None)
    fallback_active = bool(getattr(snapshot, "any_fallback", False))

    elements = _extract_collection(
        s0a,
        ("elements", "elements_by_id", "element_primitives", "items", "records"),
    )
    states = _extract_collection(
        s0b,
        ("states", "states_by_id", "state_primitives", "primitives", "items", "records"),
    )

    elements_by_id: dict[str, Any] = {}
    elements_by_symbol: dict[str, Any] = {}
    for el in elements:
        eid = str(getattr(el, "id", ""))
        sym = str(getattr(el, "symbol_or_formula", eid))
        if eid:
            elements_by_id[eid] = el
        if sym:
            elements_by_symbol[sym] = el

    states_by_id: dict[str, Any] = {}
    for st in states:
        sid = str(getattr(st, "id", ""))
        if sid:
            states_by_id[sid] = st

    return Module0Context(
        registry=registry,
        snapshot=snapshot,
        s0a=s0a,
        s0b=s0b,
        fallback_active=fallback_active,
        elements_by_id=elements_by_id,
        elements_by_symbol=elements_by_symbol,
        states_by_id=states_by_id,
    )


def lookup_element(ctx: Module0Context, key: str) -> Any | None:
    """Resolve element by ID or symbol_or_formula."""
    return ctx.elements_by_id.get(key) or ctx.elements_by_symbol.get(key)


def get_element_emergent(el: Any) -> dict[str, Any]:
    raw = getattr(el, "emergent_params", None)
    return dict(raw) if raw else {}


def get_state_emergent(st: Any) -> dict[str, Any]:
    raw = getattr(st, "emergent_params", None)
    return dict(raw) if raw else {}


def safe_effective_phase_temps(el: Any, pressure_atm: float) -> tuple[float, float]:
    melt_k, boil_k = effective_phase_temps(el, pressure_atm)
    return float(melt_k), float(boil_k)


def safe_determine_matter_state(el: Any, temp_k: float, pressure_atm: float) -> str:
    phase = determine_matter_state(el, temp_k, pressure_atm)
    return str(phase).upper()


def safe_resolve_state_primitive(ctx: Module0Context, el: Any, phase_label: str) -> Any:
    return resolve_element_state_primitive(ctx.s0b, el, phase_label)


def safe_visual_baseline_ref(state_prim: Any) -> str:
    baseline = get_pool_visual_baseline(state_prim)
    for attr in ("baseline_ref", "ref", "id", "baseline_id", "pool_archetype", "state_id"):
        val = getattr(baseline, attr, None)
        if val:
            return str(val)
    if isinstance(baseline, str):
        return baseline
    arch = getattr(state_prim, "pool_archetype", None) or getattr(state_prim, "id", "STANDARD_POOL")
    return str(arch)


def safe_discover_backbones(
    ctx: Module0Context,
    temp_k: float,
    pressure_atm: float,
    abundances: dict[str, float],
    min_viability: float = 0.25,
) -> list[Any]:
    results = discover_viable_chemical_backbones(
        ctx.s0a,
        temp_k,
        pressure_atm,
        abundances,
        min_viability=min_viability,
    )
    return list(results or [])


def extract_backbone_name_and_score(item: Any) -> tuple[str, float]:
    name = "NONE"
    for attr in ("polymer_id", "backbone_id", "id", "name", "polymer_name"):
        val = getattr(item, attr, None)
        if val:
            name = str(val)
            break
    score = 0.0
    for attr in ("viability_score", "score", "viability"):
        val = getattr(item, attr, None)
        if val is not None:
            score = float(val)
            break
    return name, score