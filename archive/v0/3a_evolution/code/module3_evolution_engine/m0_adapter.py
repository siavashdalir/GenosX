"""Defensive Module 0 adapter isolating s0c/s0d/s0e dataclasses and evaluator calls."""

from __future__ import annotations

import importlib
import inspect
import pkgutil
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, is_dataclass
from typing import Any

from module3_evolution_engine.constants import (
    DEFAULT_TRACKED_STATS,
    HUMAN_TARGET_VULNERABILITIES,
    PURITY_AXES,
    UNIVERSAL_FUNCTIONAL_NODES,
)
from module3_evolution_engine.guards import clamp, ensure_finite, safe_div


def _to_mapping(obj: Any) -> dict[str, Any]:
    """Convert dataclass/object/mapping safely into a flat attribute dict."""
    if obj is None:
        return {}
    if isinstance(obj, Mapping):
        return dict(obj)
    if is_dataclass(obj):
        return asdict(obj)
    if hasattr(obj, "__dict__"):
        return {k: v for k, v in vars(obj).items() if not k.startswith("_")}
    return {}


def _extract_attr(obj: Any, aliases: Sequence[str], default: Any = None) -> Any:
    """Safely extract the first present attribute or mapping key among aliases."""
    if obj is None:
        return default
    if isinstance(obj, Mapping):
        for name in aliases:
            if name in obj and obj[name] is not None:
                return obj[name]
        return default
    for name in aliases:
        if hasattr(obj, name):
            val = getattr(obj, name)
            if val is not None:
                return val
    return default


def _item_id(item: Any, fallback: str) -> str:
    """Extract canonical identifier from Module 0 primitive/stat/rule/template objects."""
    val = _extract_attr(
        item,
        (
            "id",
            "primitive_id",
            "exotic_id",
            "stat_id",
            "rule_id",
            "template_id",
            "trait_id",
            "macro_trait_id",
            "node_id",
            "axis_id",
            "hero_archetype_id",
            "name",
        ),
    )
    return str(val) if val is not None else fallback


def _normalize_collection(collection: Any, prefix: str) -> dict[str, Any]:
    """Normalize dict/list/tuple of Module 0 records into {id: record}."""
    if collection is None:
        return {}
    if isinstance(collection, Mapping):
        return {str(k): v for k, v in collection.items()}
    if isinstance(collection, Sequence) and not isinstance(collection, (str, bytes)):
        out: dict[str, Any] = {}
        for idx, item in enumerate(collection):
            key = item if isinstance(item, str) else _item_id(item, f"{prefix}_{idx}")
            out[str(key)] = item
        return out
    return {}


class Module0Adapter:
    """Defensive adapter wrapping Module 0 snapshot and 0C/0D/0E evaluators."""

    def __init__(
        self,
        snapshot: Any | None = None,
        data_dir: str = "data",
        evaluators: Mapping[str, Callable[..., Any]] | None = None,
        allow_standalone_contract_fallback: bool = True,
    ) -> None:
        self._m0_pkg: Any | None = None
        self._allow_fallback = allow_standalone_contract_fallback
        self._custom_evaluators = dict(evaluators or {})

        if snapshot is None:
            try:
                self._m0_pkg = importlib.import_module("module0_registry")
                registry_cls = getattr(self._m0_pkg, "Module0Registry")
                snapshot = registry_cls(data_dir).load(strict=False)
            except ImportError:
                if not allow_standalone_contract_fallback:
                    raise
                snapshot = self._build_minimal_contract_snapshot()
        else:
            try:
                self._m0_pkg = importlib.import_module("module0_registry")
            except ImportError:
                self._m0_pkg = None

        self.snapshot = snapshot
        self.s0c = _extract_attr(snapshot, ("s0c",), {})
        self.s0d = _extract_attr(snapshot, ("s0d",), {})
        self.s0e = _extract_attr(snapshot, ("s0e",), {})

        self.physical_primitives = _normalize_collection(
            _extract_attr(self.s0c, ("physical_primitives",), {}), "PHY"
        )
        self.exotic_primitives = _normalize_collection(
            _extract_attr(self.s0c, ("exotic_primitives",), {}), "EXO"
        )
        self.mass_reference_kg = ensure_finite(
            _extract_attr(self.s0c, ("mass_reference_kg",), 50.0),
            "mass_reference_kg",
            default=50.0,
        )

        self.stats = _normalize_collection(_extract_attr(self.s0d, ("stats",), {}), "STAT")
        if not self.stats:
            self.stats = {s: {"id": s, "dependencies": (), "metabolic_cost_weight": 0.05} for s in DEFAULT_TRACKED_STATS}

        raw_topo = _extract_attr(self.s0d, ("topological_order",), ())
        self.topological_order: tuple[str, ...] = tuple(str(x) for x in raw_topo) if raw_topo else tuple(self.stats.keys())
        self.tier_compounding = _extract_attr(self.s0d, ("tier_compounding",), {})
        self.macro_traits = _normalize_collection(_extract_attr(self.s0d, ("macro_traits",), {}), "MT")
        self.vulnerability_axes = tuple(
            str(x if isinstance(x, str) else _item_id(x, f"VULN_{i}"))
            for i, x in enumerate(_extract_attr(self.s0d, ("vulnerability_axes",), HUMAN_TARGET_VULNERABILITIES + ("Thermal_Vulnerability",)))
        )
        self.purity_axes = tuple(
            str(x if isinstance(x, str) else _item_id(x, f"PUR_{i}"))
            for i, x in enumerate(_extract_attr(self.s0d, ("purity_axes",), PURITY_AXES))
        )
        self.ecological_rules = _normalize_collection(
            _extract_attr(self.s0d, ("ecological_rules",), {}), "RULE"
        )
        self.minigame_templates = _normalize_collection(
            _extract_attr(self.s0d, ("minigame_templates",), {}), "MG"
        )

        self.universal_functional_nodes = _normalize_collection(
            _extract_attr(self.s0e, ("universal_functional_nodes",), UNIVERSAL_FUNCTIONAL_NODES),
            "UFN",
        )
        self.hero_archetypes = _normalize_collection(
            _extract_attr(self.s0e, ("hero_archetypes",), {}), "HERO"
        )
        self.human_host_archetype = _to_mapping(
            _extract_attr(self.s0e, ("human_host_archetype",), {})
        )
        self.bias_profiles = _normalize_collection(
            _extract_attr(self.s0e, ("bias_profiles",), {}), "BIAS"
        )

        self._fn_cache: dict[str, Callable[..., Any] | None] = {}

    @staticmethod
    def _build_minimal_contract_snapshot() -> dict[str, Any]:
        """Minimal structural contract fallback ONLY used when module0_registry is absent."""
        return {
            "any_fallback": True,
            "s0c": {
                "mass_reference_kg": 50.0,
                "physical_primitives": {
                    "KINETIC_STRIKE": {"id": "KINETIC_STRIKE", "base_magnitude": 1.0, "base_energy_cost": 0.12},
                    "THERMAL_EXCHANGE": {"id": "THERMAL_EXCHANGE", "base_magnitude": 0.9, "base_energy_cost": 0.15},
                    "PHASE_PERTURBATION": {"id": "PHASE_PERTURBATION", "base_magnitude": 0.85, "base_energy_cost": 0.28},
                    "BARRIER_SHELL": {"id": "BARRIER_SHELL", "base_magnitude": 1.1, "base_energy_cost": 0.14},
                    "CHEMICAL_SECRETION": {"id": "CHEMICAL_SECRETION", "base_magnitude": 0.95, "base_energy_cost": 0.16},
                    "PROPULSION_BURST": {"id": "PROPULSION_BURST", "base_magnitude": 1.05, "base_energy_cost": 0.18},
                },
                "exotic_primitives": {
                    "COHESION_MEMORY": {"id": "COHESION_MEMORY", "base_magnitude": 1.0, "base_energy_cost": 0.22},
                    "PHASE_SHIFT_PULSE": {"id": "PHASE_SHIFT_PULSE", "base_magnitude": 1.2, "base_energy_cost": 0.30},
                    "RESONANT_TETHER": {"id": "RESONANT_TETHER", "base_magnitude": 1.1, "base_energy_cost": 0.24},
                    "ENTROPIC_SIPHON": {"id": "ENTROPIC_SIPHON", "base_magnitude": 1.15, "base_energy_cost": 0.26},
                },
            },
            "s0d": {
                "stats": {
                    s: {
                        "id": s,
                        "dependencies": (),
                        "metabolic_cost_weight": 0.12 if s in ("intelligence", "tech_potential", "metabolic_rate") else 0.03,
                    }
                    for s in DEFAULT_TRACKED_STATS
                },
                "topological_order": DEFAULT_TRACKED_STATS,
                "tier_compounding": {"tier_multipliers": {1: 1.0, 2: 1.25, 3: 1.55, 4: 1.9}},
                "macro_traits": {
                    "MT_APEX_HUNTER": {"id": "MT_APEX_HUNTER", "macro_trait_thresholds": {"strength": 0.65, "reaction_time": 0.60}},
                    "MT_NEURAL_ARCHITECT": {"id": "MT_NEURAL_ARCHITECT", "macro_trait_thresholds": {"intelligence": 0.68, "tech_potential": 0.62}},
                    "MT_REALM_CONDUIT": {"id": "MT_REALM_CONDUIT", "macro_trait_thresholds": {"realm_resonance": 0.65}},
                    "MT_SWARM_MATRIX": {"id": "MT_SWARM_MATRIX", "macro_trait_thresholds": {"charisma_social": 0.60, "deception": 0.50}},
                    "MT_ARMORED_FORTRESS": {"id": "MT_ARMORED_FORTRESS", "macro_trait_thresholds": {"structural_integrity": 0.70}},
                },
                "vulnerability_axes": ("Perception", "Reaction_Time", "Stamina", "Strength", "Charisma", "Thermal_Vulnerability"),
                "purity_axes": PURITY_AXES,
                "ecological_rules": {
                    "PREDATION": {"id": "PREDATION", "mode": "PREDATION", "weight": 1.0},
                    "ENDOSYMBIOSIS": {"id": "ENDOSYMBIOSIS", "mode": "ENDOSYMBIOSIS", "weight": 0.7},
                    "MUTUALISM_COEXISTENCE": {"id": "MUTUALISM_COEXISTENCE", "mode": "MUTUALISM_COEXISTENCE", "weight": 0.8},
                    "PARASITISM_LEECHING": {"id": "PARASITISM_LEECHING", "mode": "PARASITISM_LEECHING", "weight": 0.75},
                    "TAMING_SOCIAL": {"id": "TAMING_SOCIAL", "mode": "TAMING_SOCIAL", "weight": 0.65},
                    "COMPETITIVE_DISPLACEMENT": {"id": "COMPETITIVE_DISPLACEMENT", "mode": "PREDATION", "weight": 0.55},
                },
                "minigame_templates": {
                    f"MG_{axis.upper()}": {"id": f"MG_{axis.upper()}", "axis": axis, "base_window": 1.0}
                    for axis in ("Perception", "Reaction_Time", "Stamina", "Strength", "Charisma", "Thermal_Vulnerability")
                },
            },
            "s0e": {
                "universal_functional_nodes": UNIVERSAL_FUNCTIONAL_NODES,
                "hero_archetypes": {"HERO_SCOUT": {"hero_archetype_id": "HERO_SCOUT"}},
                "human_host_archetype": {
                    "hero_archetype_id": "HUMAN_HOST_DEFAULT",
                    "predator_seed_enabled": True,
                    "baseline_stats": {
                        "Perception": 0.55,
                        "Reaction_Time": 0.52,
                        "Stamina": 0.60,
                        "Strength": 0.48,
                        "Charisma": 0.58,
                        "intelligence": 0.78,
                        "locomotion_speed": 0.45,
                    },
                },
                "bias_profiles": {
                    "EARTH_STRICT": {"id": "EARTH_STRICT", "target_cohesion": 0.7},
                    "RELATABLE_ALIEN": {"id": "RELATABLE_ALIEN", "target_cohesion": 0.5},
                    "UNBIASED_ALIEN": {"id": "UNBIASED_ALIEN", "target_cohesion": 0.3},
                },
            },
        }

    def _resolve_callable(self, fn_name: str) -> Callable[..., Any] | None:
        """Locate Module 0 evaluator across custom overrides, module0_registry, submodules, and snapshot."""
        if fn_name in self._custom_evaluators:
            return self._custom_evaluators[fn_name]
        if fn_name in self._fn_cache:
            return self._fn_cache[fn_name]

        found: Callable[..., Any] | None = None
        for container in (self.snapshot, self.s0c, self.s0d, self.s0e):
            cand = getattr(container, fn_name, None)
            if callable(cand):
                found = cand
                break

        if found is None and self._m0_pkg is not None:
            cand = getattr(self._m0_pkg, fn_name, None)
            if callable(cand):
                found = cand
            elif hasattr(self._m0_pkg, "__path__"):
                for _, mod_name, _ in pkgutil.walk_packages(
                    self._m0_pkg.__path__, self._m0_pkg.__name__ + "."
                ):
                    try:
                        mod = importlib.import_module(mod_name)
                    except ImportError:
                        continue
                    cand = getattr(mod, fn_name, None)
                    if callable(cand):
                        found = cand
                        break

        self._fn_cache[fn_name] = found
        return found

    @staticmethod
    def _invoke_signature_safe(
        fn: Callable[..., Any],
        ordered_candidates: Sequence[tuple[tuple[str, ...], Any]],
    ) -> Any:
        """Bind arguments cleanly against fn's actual parameter signature."""
        sig = inspect.signature(fn)
        params = sig.parameters
        has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())

        kwargs: dict[str, Any] = {}
        positional_values: list[Any] = []
        used_params: set[str] = set()

        for aliases, value in ordered_candidates:
            positional_values.append(value)
            for alias in aliases:
                if alias in params and alias not in used_params:
                    kwargs[alias] = value
                    used_params.add(alias)
                    break
            else:
                if has_var_kw and aliases:
                    kwargs[aliases[0]] = value

        # Check if all positional parameters can be satisfied via kwargs
        required_pos_only = [
            p
            for p in params.values()
            if p.kind == inspect.Parameter.POSITIONAL_ONLY
        ]
        if required_pos_only:
            return fn(*positional_values[: len(params)])

        missing_required = [
            p.name
            for p in params.values()
            if p.default is inspect.Parameter.empty
            and p.kind in (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY)
            and p.name not in kwargs
        ]
        if not missing_required:
            return fn(**kwargs)

        # Fallback to positional binding when exact parameter names differ
        max_pos = len(
            [
                p
                for p in params.values()
                if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
            ]
        )
        return fn(*positional_values[:max_pos])

    def validate_stat_dag(self) -> tuple[str, ...]:
        """Call validate_stat_dag_topological(s0d.stats) cleanly."""
        fn = self._resolve_callable("validate_stat_dag_topological")
        if fn is not None:
            raw_stats = _extract_attr(self.s0d, ("stats",), self.stats)
            res = self._invoke_signature_safe(fn, [(("stats", "stat_defs"), raw_stats)])
            if isinstance(res, Sequence) and not isinstance(res, (str, bytes)):
                return tuple(str(x) for x in res)
        return self.topological_order

    def evaluate_tier_compounding(
        self,
        stat_values: Mapping[str, float],
        metabolic_surplus: float,
        cluster_counts: Mapping[str, int] | None = None,
    ) -> dict[str, Any]:
        """Evaluate stat compounding via s0d.evaluate_tier_compounding."""
        fn = self._resolve_callable("evaluate_tier_compounding")
        if fn is not None:
            raw = self._invoke_signature_safe(
                fn,
                [
                    (("s0d",), self.s0d),
                    (("stat_values", "stats"), dict(stat_values)),
                    (("metabolic_surplus", "surplus"), float(metabolic_surplus)),
                    (("cluster_counts",), dict(cluster_counts or {})),
                ],
            )
            compounded = _extract_attr(raw, ("compounded_stats", "stat_values", "stats", "scaled_stats"))
            tier_val = _extract_attr(raw, ("complexity_tier", "tier", "effective_tier"))
            tax_val = _extract_attr(raw, ("metabolic_tax", "metabolic_cost", "cost_weight"))
            if isinstance(compounded, Mapping):
                clean_stats = {
                    str(k): clamp(ensure_finite(v, k, default=0.5), 0.0, 2.0)
                    for k, v in compounded.items()
                }
                return {
                    "compounded_stats": clean_stats,
                    "complexity_tier": int(tier_val) if tier_val is not None else None,
                    "metabolic_tax": ensure_finite(tax_val, "metabolic_tax", default=0.0)
                    if tax_val is not None
                    else 0.0,
                }

        # Standalone deterministic contract path
        clean_in = {k: clamp(ensure_finite(v, k, default=0.2), 0.0, 1.5) for k, v in stat_values.items()}
        surplus_boost = clamp(1.0 + 0.15 * ensure_finite(metabolic_surplus, "metabolic_surplus", default=0.0), 0.75, 1.35)
        cluster_bonus = 0.02 * sum(int(c) for c in (cluster_counts or {}).values())
        compounded_out = {
            k: clamp(v * surplus_boost + min(0.15, cluster_bonus * 0.1), 0.01, 1.5)
            for k, v in clean_in.items()
        }
        return {
            "compounded_stats": compounded_out,
            "complexity_tier": None,
            "metabolic_tax": 0.0,
        }

    def evaluate_ecological_interaction(
        self,
        rule_id: str,
        init_stats: Mapping[str, float],
        targ_stats: Mapping[str, float],
        atk_vec: Mapping[str, float],
        targ_vuln: Mapping[str, float],
        init_purity: float,
    ) -> dict[str, Any]:
        """Evaluate one ecological interaction safely via evaluate_ecological_interaction."""
        rule_obj = self.ecological_rules.get(rule_id, {"id": rule_id, "mode": rule_id})
        fn = self._resolve_callable("evaluate_ecological_interaction")
        if fn is not None:
            raw = self._invoke_signature_safe(
                fn,
                [
                    (("s0d",), self.s0d),
                    (("rule", "ecological_rule"), rule_obj),
                    (("init_stats", "initiator_stats"), dict(init_stats)),
                    (("targ_stats", "target_stats"), dict(targ_stats)),
                    (("atk_vec", "attack_vector"), dict(atk_vec)),
                    (("targ_vuln", "target_vulnerability", "vulnerability_vector"), dict(targ_vuln)),
                    (("init_purity", "initiator_purity"), float(init_purity)),
                ],
            )
            score = _extract_attr(
                raw,
                ("outcome_score", "success_probability", "probability", "score", "advantage", "net_score"),
            )
            success = _extract_attr(raw, ("success", "initiator_wins", "triggered", "is_success"))
            energy_delta = _extract_attr(raw, ("energy_transfer", "energy_delta", "mass_transfer", "yield_amount"))
            purity_delta = _extract_attr(raw, ("purity_delta", "purity_gain"))

            if score is not None or success is not None:
                norm_score = clamp(
                    ensure_finite(score if score is not None else (0.75 if success else 0.25), "outcome_score", default=0.5),
                    0.0,
                    1.0,
                )
                return {
                    "score": norm_score,
                    "success": bool(success) if success is not None else norm_score >= 0.5,
                    "energy_delta": ensure_finite(energy_delta, "energy_delta", default=norm_score * 0.25)
                    if energy_delta is not None
                    else norm_score * 0.25,
                    "purity_delta": ensure_finite(purity_delta, "purity_delta", default=0.03)
                    if purity_delta is not None
                    else 0.03,
                }

        # Generalized dot-product contract across vulnerability_axes & Vulnerability_Vector
        dot = 0.0
        for axis in self.vulnerability_axes:
            atk_val = ensure_finite(atk_vec.get(axis, atk_vec.get(axis.lower(), 0.2)), "atk_val", default=0.2)
            vuln_val = ensure_finite(targ_vuln.get(axis, targ_vuln.get(axis.lower(), 0.3)), "vuln_val", default=0.3)
            dot += atk_val * vuln_val
        norm_dot = safe_div(dot, max(1.0, float(len(self.vulnerability_axes))))
        init_power = sum(ensure_finite(v, k, default=0.3) for k, v in init_stats.items()) / max(1, len(init_stats))
        targ_power = sum(ensure_finite(v, k, default=0.3) for k, v in targ_stats.items()) / max(1, len(targ_stats))
        score = clamp(0.35 + norm_dot * 0.9 + (init_power - targ_power) * 0.6 + init_purity * 0.15, 0.02, 0.98)
        return {
            "score": score,
            "success": score >= 0.5,
            "energy_delta": score * 0.25,
            "purity_delta": 0.03 if score >= 0.5 else 0.005,
        }

    def evaluate_physical_primitive(
        self,
        primitive_id: str,
        mass_kg: float,
        stat_value: float,
        active_realm_level: str,
    ) -> dict[str, Any]:
        """Evaluate physical primitive activation via s0c.evaluate_physical_primitive."""
        prim_obj = self.physical_primitives.get(
            primitive_id,
            next(iter(self.physical_primitives.values()), {"id": primitive_id}),
        )
        fn = self._resolve_callable("evaluate_physical_primitive")
        if fn is not None:
            raw = self._invoke_signature_safe(
                fn,
                [
                    (("primitive", "prim"), prim_obj),
                    (("mass_kg", "mass"), float(mass_kg)),
                    (("stat_value", "stat"), float(stat_value)),
                    (("active_realm_level", "realm_level", "realm"), active_realm_level),
                ],
            )
            mag = _extract_attr(raw, ("magnitude", "effective_magnitude", "output", "power"))
            cost = _extract_attr(raw, ("energy_cost", "activation_energy", "cost"))
            cd = _extract_attr(raw, ("cooldown", "cooldown_ticks", "recovery"))
            backlash = _extract_attr(raw, ("backlash", "thermal_load", "biological_backlash"))
            if mag is not None or cost is not None:
                return {
                    "magnitude": ensure_finite(mag, "magnitude", default=0.5) if mag is not None else 0.5,
                    "energy_cost": max(0.05, ensure_finite(cost, "energy_cost", default=0.15)) if cost is not None else 0.15,
                    "cooldown_ticks": max(1.0, ensure_finite(cd, "cooldown_ticks", default=3.0)) if cd is not None else 3.0,
                    "backlash": ensure_finite(backlash, "backlash", default=0.12) if isinstance(backlash, (int, float)) else 0.12,
                }

        mass_ratio = clamp(safe_div(mass_kg, self.mass_reference_kg), 0.1, 4.0)
        base_mag = ensure_finite(_extract_attr(prim_obj, ("base_magnitude",), 0.9), "base_magnitude", default=0.9)
        base_cost = ensure_finite(_extract_attr(prim_obj, ("base_energy_cost",), 0.15), "base_energy_cost", default=0.15)
        stat_clean = clamp(ensure_finite(stat_value, "stat_value", default=0.4), 0.05, 1.5)
        magnitude = ensure_finite(base_mag * (0.6 + stat_clean) * (0.75 + 0.25 * mass_ratio), "magnitude", default=0.5)
        energy_cost = max(0.05, ensure_finite(base_cost * (0.8 + 0.35 * mass_ratio), "energy_cost", default=0.15))
        return {
            "magnitude": magnitude,
            "energy_cost": energy_cost,
            "cooldown_ticks": max(1.0, 4.0 - stat_clean * 1.5),
            "backlash": round(energy_cost * 0.65, 6),
        }

    def evaluate_exotic_activation(
        self,
        exotic_id: str,
        mass_kg: float,
        tier: int,
        purity: float,
        realm: str,
        energy: float,
        preconditions: Sequence[str] | Mapping[str, Any],
    ) -> dict[str, Any]:
        """Evaluate exotic primitive activation via s0c.evaluate_exotic_activation."""
        ex_obj = self.exotic_primitives.get(
            exotic_id,
            next(iter(self.exotic_primitives.values()), {"id": exotic_id}),
        )
        fn = self._resolve_callable("evaluate_exotic_activation")
        if fn is not None:
            raw = self._invoke_signature_safe(
                fn,
                [
                    (("exotic", "primitive"), ex_obj),
                    (("mass_kg", "mass"), float(mass_kg)),
                    (("tier", "complexity_tier"), int(tier)),
                    (("purity", "purity_score"), float(purity)),
                    (("realm", "realm_level"), realm),
                    (("energy", "energy_budget"), float(energy)),
                    (("preconditions", "information_preconditions"), preconditions),
                ],
            )
            mag = _extract_attr(raw, ("magnitude", "effective_magnitude", "output", "power"))
            cost = _extract_attr(raw, ("energy_cost", "activation_energy", "cost"))
            cd = _extract_attr(raw, ("cooldown", "cooldown_ticks"))
            backlash = _extract_attr(raw, ("backlash", "arrival_shockwave", "biological_backlash"))
            if mag is not None or cost is not None:
                return {
                    "magnitude": ensure_finite(mag, "magnitude", default=0.6) if mag is not None else 0.6,
                    "energy_cost": max(0.08, ensure_finite(cost, "energy_cost", default=0.22)) if cost is not None else 0.22,
                    "cooldown_ticks": max(1.0, ensure_finite(cd, "cooldown_ticks", default=4.0)) if cd is not None else 4.0,
                    "backlash": ensure_finite(backlash, "backlash", default=0.18) if isinstance(backlash, (int, float)) else 0.18,
                }

        mass_ratio = clamp(safe_div(mass_kg, self.mass_reference_kg), 0.1, 4.0)
        pur_clean = clamp(ensure_finite(purity, "purity", default=0.3), 0.0, 1.0)
        base_mag = ensure_finite(_extract_attr(ex_obj, ("base_magnitude",), 1.0), "base_magnitude", default=1.0)
        base_cost = ensure_finite(_extract_attr(ex_obj, ("base_energy_cost",), 0.24), "base_energy_cost", default=0.24)
        magnitude = ensure_finite(base_mag * (0.55 + 0.2 * tier + 0.45 * pur_clean), "magnitude", default=0.6)
        energy_cost = max(0.08, ensure_finite(base_cost * (0.7 + 0.3 * mass_ratio), "energy_cost", default=0.22))
        cooldown = max(1.0, 5.0 * (1.0 - 0.45 * pur_clean))
        return {
            "magnitude": magnitude,
            "energy_cost": energy_cost,
            "cooldown_ticks": cooldown,
            "backlash": round(energy_cost * 0.75, 6),
        }

    def generate_capture_minigame_params(
        self,
        template_id: str,
        player_stat_value: float,
        target_difficulty: float = 0.5,
    ) -> dict[str, Any]:
        """Generate scaled capture minigame parameters via s0d.generate_capture_minigame_params."""
        tmpl_obj = self.minigame_templates.get(
            template_id,
            next(iter(self.minigame_templates.values()), {"id": template_id}),
        )
        fn = self._resolve_callable("generate_capture_minigame_params")
        if fn is not None:
            raw = self._invoke_signature_safe(
                fn,
                [
                    (("template", "minigame_template"), tmpl_obj),
                    (("player_stat_value", "stat_value"), float(player_stat_value)),
                    (("target_difficulty", "difficulty"), float(target_difficulty)),
                ],
            )
            data = _to_mapping(raw)
            if data:
                return {
                    str(k): ensure_finite(v, k, default=0.5) if isinstance(v, (int, float)) else v
                    for k, v in data.items()
                }

        diff = clamp(ensure_finite(target_difficulty, "target_difficulty", default=0.5), 0.05, 0.99)
        p_stat = clamp(ensure_finite(player_stat_value, "player_stat_value", default=0.5), 0.05, 1.5)
        ratio = clamp(safe_div(p_stat, diff + 0.25), 0.25, 2.0)
        return {
            "timing_window_sec": round(clamp(0.45 * ratio, 0.2, 2.5), 4),
            "precision_tolerance": round(clamp(0.18 * ratio, 0.05, 0.65), 4),
            "target_difficulty": round(diff, 4),
            "required_cycles": int(clamp(round(2.0 + diff * 3.0), 2, 6)),
        }

    def evaluate_morphology_attractors(
        self,
        bias_mode: str,
        purity_scores: Mapping[str, float],
        coord_norm: Sequence[float],
        hero_id: str | None = None,
    ) -> dict[str, Any]:
        """Evaluate morphology attractor convergence via s0e.evaluate_morphology_attractors."""
        fn = self._resolve_callable("evaluate_morphology_attractors")
        if fn is not None:
            raw = self._invoke_signature_safe(
                fn,
                [
                    (("s0e",), self.s0e),
                    (("bias_mode", "bias"), bias_mode),
                    (("purity_scores", "purity"), dict(purity_scores)),
                    (("coord_norm", "coords"), tuple(float(c) for c in coord_norm)),
                    (("hero_id", "hero_archetype_id"), hero_id),
                ],
            )
            conv = _extract_attr(raw, ("convergence_score", "attraction_score", "score", "alignment"))
            symmetry = _extract_attr(raw, ("symmetry_hint", "symmetry", "dominant_symmetry"))
            if conv is not None or symmetry is not None:
                return {
                    "convergence_score": clamp(
                        ensure_finite(conv, "convergence_score", default=0.6) if conv is not None else 0.6,
                        0.0,
                        1.0,
                    ),
                    "symmetry_hint": str(symmetry) if symmetry is not None else "BILATERAL",
                }

        avg_purity = sum(ensure_finite(v, k, default=0.3) for k, v in purity_scores.items()) / max(1, len(purity_scores))
        conv_score = clamp(0.4 + 0.55 * avg_purity, 0.0, 1.0)
        symmetry_hint = "BILATERAL" if bias_mode == "EARTH_STRICT" else ("RADIAL" if avg_purity < 0.4 else "BILATERAL")
        return {
            "convergence_score": conv_score,
            "symmetry_hint": symmetry_hint,
        }
