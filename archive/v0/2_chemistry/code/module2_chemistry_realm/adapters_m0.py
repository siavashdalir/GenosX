from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
import inspect
from typing import Any

from .guardrails import assert_finite, clamp


def _import_m0_symbols() -> dict[str, Any]:
    """Import Module 0 registry and evaluators lazily so tests can inject fakes cleanly."""
    from module0_registry import Module0Registry

    try:
        from module0_registry import evaluators_0a as eval_0a
    except ImportError:
        import module0_registry as eval_0a

    try:
        from module0_registry import evaluators_0b as eval_0b
    except ImportError:
        import module0_registry as eval_0b

    return {
        "Module0Registry": Module0Registry,
        "effective_phase_temps": getattr(eval_0a, "effective_phase_temps"),
        "determine_matter_state": getattr(eval_0a, "determine_matter_state"),
        "evaluate_polymer_biomechanics": getattr(eval_0a, "evaluate_polymer_biomechanics"),
        "discover_viable_chemical_backbones": getattr(eval_0a, "discover_viable_chemical_backbones"),
        "resolve_element_state_primitive": getattr(eval_0b, "resolve_element_state_primitive"),
        "compute_mobility_and_buoyancy": getattr(eval_0b, "compute_mobility_and_buoyancy", None),
        "get_pool_visual_baseline": getattr(eval_0b, "get_pool_visual_baseline", None),
    }


def _get_attr_or_key(obj: Any, *names: str, default: Any = None) -> Any:
    if obj is None:
        return default
    for name in names:
        if isinstance(obj, Mapping) and name in obj:
            return obj[name]
        if hasattr(obj, name):
            return getattr(obj, name)
    return default


def _index_collection(collection: Any) -> dict[str, Any]:
    if collection is None:
        return {}
    if isinstance(collection, Mapping):
        return {str(k): v for k, v in collection.items()}
    indexed: dict[str, Any] = {}
    if isinstance(collection, Iterable) and not isinstance(collection, (str, bytes)):
        for item in collection:
            item_id = _get_attr_or_key(item, "id", "polymer_id", "solvent_id", "element_id", "name")
            if item_id is not None:
                indexed[str(item_id)] = item
    return indexed


def _normalize_realm_label(raw: str) -> str:
    label = str(raw).strip().upper()
    if label == "GAS":
        return "AIR"
    return label


@dataclass(frozen=True, slots=True)
class NormalizedViableCandidate:
    polymer_id: str
    solvent_id: str
    backbone_elements: tuple[str, ...]
    viability_score: float
    polymer_obj: Any
    solvent_obj: Any
    raw_result: Any


@dataclass(frozen=True, slots=True)
class NormalizedBiomechanics:
    nerve_signal_velocity_m_s: float
    em_shielding_index: float
    em_sensing_index: float
    metabolic_drag_coeff: float
    joint_rigidity_index: float
    sanitized: bool = False


@dataclass(frozen=True, slots=True)
class NormalizedStatePrimitive:
    id: str
    name: str
    state_category: str
    realm_level: str
    constituent_base_states: tuple[str, ...]
    mobility_drag_coeff: float
    buoyancy_support_factor: float
    em_field_coupling: float
    raw_obj: Any


@dataclass(frozen=True, slots=True)
class NormalizedExoticPrimitive:
    id: str
    name: str
    valid_realm_levels: tuple[str, ...]
    energy_floor: float
    entropy_tax: float
    base_range_m: float
    raw_obj: Any


class Module0Adapter:
    """
    Defensive wrapper around Module0Registry and Module 0A/0B/0C evaluators.
    Never duplicates physical constants or reads raw Module 0 CSV/JSON files directly.
    """

    def __init__(
        self,
        snapshot: Any | None = None,
        *,
        data_dir: str = "data",
        strict: bool = False,
        evaluators: Mapping[str, Any] | None = None,
    ) -> None:
        if evaluators is not None:
            self._eval = dict(evaluators)
        else:
            self._eval = _import_m0_symbols()

        if snapshot is not None:
            self.snapshot = snapshot
        else:
            registry_cls = self._eval["Module0Registry"]
            self.snapshot = registry_cls(data_dir).load(strict=strict)

        self.s0a = getattr(self.snapshot, "s0a")
        self.s0b = getattr(self.snapshot, "s0b")
        self.s0c = getattr(self.snapshot, "s0c")
        self.any_fallback = bool(getattr(self.snapshot, "any_fallback", False))
        self.cross_ref_warnings = tuple(getattr(self.snapshot, "cross_ref_warnings", ()) or ())

        self.elements = _index_collection(_get_attr_or_key(self.s0a, "elements", "element_table"))
        self.polymers = _index_collection(_get_attr_or_key(self.s0a, "polymers", "polymer_chains", "backbones"))
        self.solvents = _index_collection(_get_attr_or_key(self.s0a, "solvents", "solvent_table"))
        self.states_by_id = _index_collection(_get_attr_or_key(self.s0b, "states", "state_primitives"))
        self.exotics_by_id = _index_collection(_get_attr_or_key(self.s0c, "exotic_primitives", "primitives"))

    def get_element(self, element_id: str) -> Any | None:
        if element_id in self.elements:
            return self.elements[element_id]
        upper = element_id.upper()
        for k, v in self.elements.items():
            if k.upper() == upper:
                return v
        return None

    def get_polymer(self, polymer_id: str) -> Any | None:
        return self.polymers.get(polymer_id)

    def get_solvent(self, solvent_id: str) -> Any | None:
        # In Module 0A, solvents are represented by ElementPrimitive records;
        # some older snapshots expose a dedicated solvent mapping, others do not.
        return self.solvents.get(solvent_id) or self.get_element(solvent_id)

    def list_element_ids(self) -> tuple[str, ...]:
        return tuple(sorted(self.elements.keys()))

    def list_state_primitives(self) -> tuple[NormalizedStatePrimitive, ...]:
        out: list[NormalizedStatePrimitive] = []
        for state_id in sorted(self.states_by_id.keys()):
            st = self.states_by_id[state_id]
            constituents_raw = _get_attr_or_key(st, "constituent_base_states", default=()) or ()
            if isinstance(constituents_raw, str):
                constituents = tuple(x.strip() for x in constituents_raw.replace("|", ",").split(",") if x.strip())
            else:
                constituents = tuple(str(x) for x in constituents_raw)
            out.append(
                NormalizedStatePrimitive(
                    id=str(_get_attr_or_key(st, "id", default=state_id)),
                    name=str(_get_attr_or_key(st, "name", default=state_id)),
                    state_category=str(_get_attr_or_key(st, "state_category", default="BASE")).upper(),
                    realm_level=_normalize_realm_label(str(_get_attr_or_key(st, "realm_level", default="LIQUID"))),
                    constituent_base_states=constituents,
                    mobility_drag_coeff=self._safe_finite(_get_attr_or_key(st, "mobility_drag_coeff", default=0.5), 0.5),
                    buoyancy_support_factor=self._safe_finite(_get_attr_or_key(st, "buoyancy_support_factor", default=0.5), 0.5),
                    em_field_coupling=self._safe_finite(_get_attr_or_key(st, "em_field_coupling", default=0.1), 0.1),
                    raw_obj=st,
                )
            )
        return tuple(out)

    def list_exotic_primitives(self) -> tuple[NormalizedExoticPrimitive, ...]:
        out: list[NormalizedExoticPrimitive] = []
        for ex_id in sorted(self.exotics_by_id.keys()):
            ex = self.exotics_by_id[ex_id]
            realms_raw = _get_attr_or_key(ex, "valid_realm_levels", default=()) or ()
            if isinstance(realms_raw, str):
                realms = tuple(_normalize_realm_label(r) for r in realms_raw.replace("|", ",").split(",") if r.strip())
            else:
                realms = tuple(_normalize_realm_label(str(r)) for r in realms_raw)
            out.append(
                NormalizedExoticPrimitive(
                    id=str(_get_attr_or_key(ex, "id", default=ex_id)),
                    name=str(_get_attr_or_key(ex, "name", default=ex_id)),
                    valid_realm_levels=realms,
                    energy_floor=max(0.0, self._safe_finite(_get_attr_or_key(ex, "energy_floor", default=0.0), 0.0)),
                    entropy_tax=max(0.0, self._safe_finite(_get_attr_or_key(ex, "entropy_tax", default=0.1), 0.1)),
                    base_range_m=max(0.0, self._safe_finite(_get_attr_or_key(ex, "base_range_m", default=1.0), 1.0)),
                    raw_obj=ex,
                )
            )
        return tuple(out)

    def discover_viable_backbones(
        self,
        temp_K: float,
        atm_pressure: float,
        *,
        abundances: Mapping[str, float] | None = None,
        min_viability: float = 0.25,
    ) -> list[NormalizedViableCandidate]:
        fn = self._eval["discover_viable_chemical_backbones"]
        abundance_arg = dict(abundances) if abundances else None
        # Module 0's current public implementation names this parameter
        # ``available_element_abundances``; injected adapters in tests and
        # older compatible builds may expose ``abundances`` instead.
        try:
            parameters = inspect.signature(fn).parameters
        except (TypeError, ValueError):
            parameters = {}
        abundance_kw = (
            "available_element_abundances"
            if "available_element_abundances" in parameters
            else "abundances"
        )
        raw_results = fn(
            self.s0a,
            float(temp_K),
            float(atm_pressure),
            **{abundance_kw: abundance_arg},
            min_viability=float(min_viability),
        )
        normalized: list[NormalizedViableCandidate] = []
        for res in raw_results or ():
            polymer_val = _get_attr_or_key(res, "polymer", "polymer_obj")
            polymer_id = str(
                _get_attr_or_key(res, "polymer_id")
                or _get_attr_or_key(polymer_val, "id", "polymer_id")
                or ""
            )
            solvent_val = _get_attr_or_key(res, "solvent", "solvent_obj")
            solvent_id = str(
                _get_attr_or_key(res, "solvent_id")
                or _get_attr_or_key(solvent_val, "id", "solvent_id")
                or ""
            )
            if not polymer_id or not solvent_id:
                continue

            polymer_obj = polymer_val if polymer_val is not None and not isinstance(polymer_val, str) else self.get_polymer(polymer_id)
            solvent_obj = solvent_val if solvent_val is not None and not isinstance(solvent_val, str) else self.get_solvent(solvent_id)

            raw_elements = (
                _get_attr_or_key(res, "backbone_elements")
                or _get_attr_or_key(polymer_obj, "backbone_elements", "elements", "constituent_elements")
                or ()
            )
            if isinstance(raw_elements, str):
                backbone_elements = tuple(x.strip() for x in raw_elements.replace("|", ",").split(",") if x.strip())
            else:
                backbone_elements = tuple(str(x) for x in raw_elements)

            raw_score = _get_attr_or_key(res, "viability_score", "score", "viability", default=0.0)
            try:
                viability_score = clamp(float(raw_score), 0.0, 1.0)
            except Exception:
                continue

            normalized.append(
                NormalizedViableCandidate(
                    polymer_id=polymer_id,
                    solvent_id=solvent_id,
                    backbone_elements=backbone_elements,
                    viability_score=viability_score,
                    polymer_obj=polymer_obj if polymer_obj is not None else polymer_id,
                    solvent_obj=solvent_obj if solvent_obj is not None else solvent_id,
                    raw_result=res,
                )
            )
        return normalized

    def evaluate_biomechanics(
        self,
        candidate: NormalizedViableCandidate,
        temp_K: float,
    ) -> NormalizedBiomechanics:
        fn = self._eval["evaluate_polymer_biomechanics"]
        elements_arg = [
            element
            for element_id in candidate.backbone_elements
            if (element := self.get_element(str(element_id))) is not None
        ]
        if not elements_arg:
            # Preserve a valid ElementPrimitive argument rather than passing
            # an element symbol string into Module 0's biomechanics evaluator.
            fallback_element = self.get_element("C")
            if fallback_element is not None:
                elements_arg = [fallback_element]
        try:
            metrics = fn(candidate.polymer_obj, candidate.solvent_obj, elements_arg, float(temp_K))
        except (TypeError, AttributeError):
            metrics = fn(candidate.polymer_id, candidate.solvent_id, elements_arg, float(temp_K))

        sanitized = False

        def _extract_metric(names: tuple[str, ...], fallback: float, low: float, high: float) -> float:
            nonlocal sanitized
            raw = _get_attr_or_key(metrics, *names, default=fallback)
            try:
                val = assert_finite(float(raw), names[0])
                return max(low, min(high, val))
            except Exception:
                sanitized = True
                return fallback

        return NormalizedBiomechanics(
            nerve_signal_velocity_m_s=_extract_metric(
                ("nerve_signal_velocity_m_s", "nerve_signal_velocity", "signal_velocity_m_s"),
                fallback=12.0,
                low=0.01,
                high=5000.0,
            ),
            em_shielding_index=_extract_metric(
                ("em_shielding_index", "em_shielding", "shielding_index"),
                fallback=0.25,
                low=0.0,
                high=1.0,
            ),
            em_sensing_index=_extract_metric(
                ("em_sensing_index", "em_sensing", "sensing_index"),
                fallback=0.25,
                low=0.0,
                high=1.0,
            ),
            metabolic_drag_coeff=_extract_metric(
                ("metabolic_drag_coeff", "metabolic_drag", "drag_coeff"),
                fallback=0.35,
                low=0.0,
                high=10.0,
            ),
            joint_rigidity_index=_extract_metric(
                ("joint_rigidity_index", "joint_rigidity", "rigidity_index"),
                fallback=0.45,
                low=0.0,
                high=1.0,
            ),
            sanitized=sanitized,
        )

    def effective_phase_temps(self, element_or_solvent_id: str, atm_pressure: float) -> tuple[float, float]:
        fn = self._eval["effective_phase_temps"]
        elem = self.get_element(element_or_solvent_id)
        solv = self.get_solvent(element_or_solvent_id)
        target = elem if elem is not None else solv
        if target is not None:
            try:
                melt_k, boil_k = fn(target, float(atm_pressure))
                return assert_finite(melt_k, "melt_K"), max(assert_finite(melt_k, "melt_K") + 1.0, assert_finite(boil_k, "boil_K"))
            except Exception:
                pass
        if solv is not None:
            melt = self._safe_finite(_get_attr_or_key(solv, "melt_K", "melting_point_K", "t_min_K", default=200.0), 200.0)
            boil = self._safe_finite(_get_attr_or_key(solv, "boil_K", "boiling_point_K", "t_max_K", default=400.0), 400.0)
            return melt, max(melt + 1.0, boil)
        return 150.0, 400.0

    def determine_matter_state(self, element_or_solvent_id: str, temp_K: float, atm_pressure: float) -> str:
        fn = self._eval["determine_matter_state"]
        elem = self.get_element(element_or_solvent_id)
        solv = self.get_solvent(element_or_solvent_id)
        target = elem if elem is not None else solv
        if target is not None:
            try:
                state_str = str(fn(target, float(temp_K), float(atm_pressure))).strip().upper()
                if state_str in {"SOLID", "LIQUID", "GAS", "AIR", "SUPERCRITICAL"}:
                    return state_str
            except Exception:
                pass
        melt_k, boil_k = self.effective_phase_temps(element_or_solvent_id, atm_pressure)
        if atm_pressure >= 100.0 and temp_K >= boil_k:
            return "SUPERCRITICAL"
        if temp_K < melt_k:
            return "SOLID"
        if temp_K <= boil_k:
            return "LIQUID"
        return "GAS"

    def resolve_state_primitive_id(
        self,
        element_or_solvent_id: str,
        phase_label: str,
    ) -> str:
        fn = self._eval["resolve_element_state_primitive"]
        elem = self.get_element(element_or_solvent_id) or self.get_solvent(element_or_solvent_id) or element_or_solvent_id
        candidate_phases = [phase_label.upper()]
        if phase_label.upper() == "GAS":
            candidate_phases.append("AIR")
        elif phase_label.upper() == "AIR":
            candidate_phases.append("GAS")

        for ph in candidate_phases:
            for target in (elem, element_or_solvent_id):
                try:
                    prim = fn(self.s0b, target, ph)
                    prim_id = _get_attr_or_key(prim, "id", "state_primitive_id")
                    if prim_id:
                        return str(prim_id)
                except Exception:
                    continue

        # Fallback: select first matching 0B state primitive for realm_level
        norm_realm = _normalize_realm_label(phase_label)
        for st in self.list_state_primitives():
            if st.realm_level == norm_realm:
                return st.id
        states = self.list_state_primitives()
        return states[0].id if states else "LIQUID_STANDARD"

    @staticmethod
    def _safe_finite(raw: Any, fallback: float) -> float:
        try:
            return assert_finite(float(raw), "safe_finite")
        except Exception:
            return fallback
