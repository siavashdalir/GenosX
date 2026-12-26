from __future__ import annotations

import hashlib
from typing import Mapping

from .adapters_m0 import Module0Adapter, NormalizedExoticPrimitive, NormalizedStatePrimitive
from .config import Module2Config
from .exceptions import UniqueRecipeCollisionError
from .guardrails import clamp, deterministic_rng
from .models import Module1Biome, Module1WorldBundle, RealmLayerSpec, UniquePocket, UniqueSolventRecipe

COMPOUND_STATE_FALLBACK_MATRIX: dict[str, tuple[str, ...]] = {
    "SUPERCRITICAL": ("SUPERCRITICAL", "COMPOUND", "LIQUID", "AIR"),
    "COMPOUND": ("COMPOUND", "SUPERCRITICAL", "LIQUID", "SOLID"),
    "PLASMA": ("PLASMA", "COMPOUND", "AIR", "SUPERCRITICAL"),
    "AIR": ("AIR", "COMPOUND", "SUPERCRITICAL", "LIQUID"),
    "GAS": ("AIR", "COMPOUND", "SUPERCRITICAL", "LIQUID"),
    "LIQUID": ("LIQUID", "COMPOUND", "SUPERCRITICAL", "SOLID"),
    "SOLID": ("SOLID", "COMPOUND", "LIQUID", "SUPERCRITICAL"),
}
DEFAULT_FALLBACK_ORDER: tuple[str, ...] = ("COMPOUND", "SUPERCRITICAL", "LIQUID", "SOLID", "AIR", "PLASMA")


def _quantize_freq(freq: float, step: float, low: float, high: float) -> float:
    quantized = round(freq / step) * step
    return round(clamp(quantized, low, high), 4)


def _compute_recipe_hash(
    *,
    realm_level: str,
    state_primitive_id: str,
    base_carrier_element: str,
    trace_catalysts_pipe: str,
    harmonic_freq_hz: float,
    p_min_atm: float,
    p_max_atm: float,
    t_min_K: float,
    t_max_K: float,
    unlocked_exotic_primitives_pipe: str,
) -> str:
    canonical = (
        f"{realm_level}|{state_primitive_id}|{base_carrier_element}|"
        f"{trace_catalysts_pipe}|{harmonic_freq_hz:.4f}|"
        f"{p_min_atm:.5f}|{p_max_atm:.5f}|{t_min_K:.3f}|{t_max_K:.3f}|"
        f"{unlocked_exotic_primitives_pipe}"
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:24]


class UniqueExoticSolventCombinator:
    """
    Section 2.3 Solver:
      - Consumes unique_pockets.csv
      - Prioritizes SUPERCRITICAL and COMPOUND 0B states via compound_state_fallback_matrix
      - Synthesizes reverse-engineerable [p_min, p_max, t_min, t_max], catalysts, frequency, and 1-3 0C exotics
      - Enforces Zero-Collision Uniqueness Guard via deterministic_frequency_perturbation
    """

    def __init__(self, m0: Module0Adapter, config: Module2Config) -> None:
        self.m0 = m0
        self.cfg = config

    def synthesize_unique_solvents(
        self,
        bundle: Module1WorldBundle,
        realm_layers: Mapping[str, RealmLayerSpec],
    ) -> tuple[UniqueSolventRecipe, ...]:
        if not bundle.unique_pockets:
            return ()

        all_states = self.m0.list_state_primitives()
        all_exotics = self.m0.list_exotic_primitives()
        all_elements = self.m0.list_element_ids()
        biome_map = {b.biome_id: b for b in bundle.biomes}

        seen_hashes: set[str] = set()
        seen_solvent_ids: set[str] = set()
        recipes: list[UniqueSolventRecipe] = []

        # Deterministic sort by pocket_id ensures invariant output regardless of input CSV row order
        for pocket_idx, pocket in enumerate(sorted(bundle.unique_pockets, key=lambda p: p.pocket_id)):
            biome = biome_map[pocket.biome_id]
            recipe = self._synthesize_single_pocket(
                world_id=bundle.world_id,
                world_seed=bundle.seed,
                pocket_idx=pocket_idx,
                pocket=pocket,
                biome=biome,
                all_states=all_states,
                all_exotics=all_exotics,
                all_elements=all_elements,
                realm_layers=realm_layers,
                seen_hashes=seen_hashes,
                seen_solvent_ids=seen_solvent_ids,
            )
            seen_hashes.add(recipe.recipe_hash)
            seen_solvent_ids.add(recipe.solvent_id)
            recipes.append(recipe)

        return tuple(recipes)

    def _synthesize_single_pocket(
        self,
        *,
        world_id: str,
        world_seed: int,
        pocket_idx: int,
        pocket: UniquePocket,
        biome: Module1Biome,
        all_states: tuple[NormalizedStatePrimitive, ...],
        all_exotics: tuple[NormalizedExoticPrimitive, ...],
        all_elements: tuple[str, ...],
        realm_layers: Mapping[str, RealmLayerSpec],
        seen_hashes: set[str],
        seen_solvent_ids: set[str],
    ) -> UniqueSolventRecipe:
        rng = deterministic_rng(world_seed, "unique_pocket", pocket.pocket_id)

        candidate_states = self._select_candidate_states(pocket, all_states, rng)
        base_carrier = self._select_base_carrier(pocket, biome, all_elements, rng)
        catalyst_pool = self._build_catalyst_pool(pocket, biome, all_elements, base_carrier)

        initial_state = candidate_states[0]
        initial_catalysts = self._pick_catalysts(catalyst_pool, rng, shift=0)
        exotic_ids = self._select_exotic_primitives(
            pocket=pocket,
            realm_level=initial_state.realm_level,
            all_exotics=all_exotics,
            realm_layers=realm_layers,
            rng=rng,
        )

        # Tight synthesis window guaranteed to contain (local_pressure_atm, local_temp_K)
        shield = clamp(pocket.isolation_shield_score, 0.0, 1.0)
        p_half = max(
            self.cfg.pressure_tolerance_min_atm,
            pocket.local_pressure_atm * (self.cfg.pressure_tolerance_base_frac - self.cfg.pressure_tolerance_shield_reduction * shield),
        )
        p_min_atm = round(max(1e-5, pocket.local_pressure_atm - p_half), 5)
        p_max_atm = round(pocket.local_pressure_atm + p_half, 5)

        t_half = max(
            self.cfg.temp_tolerance_min_K,
            self.cfg.temp_tolerance_base_K - self.cfg.temp_tolerance_shield_reduction * shield,
        )
        t_min_K = round(max(1.0, pocket.local_temp_K - t_half), 3)
        t_max_K = round(pocket.local_temp_K + t_half, 3)

        import math

        base_freq = (
            18.0
            + max(0.0, pocket.em_flux) * 420.0
            + math.log1p(max(0.0, pocket.local_pressure_atm)) * 95.0
            + (pocket.local_temp_K * 0.35)
            + shield * 140.0
            + rng.uniform(0.0, 250.0)
        )
        harmonic_freq_hz = _quantize_freq(
            base_freq,
            self.cfg.harmonic_freq_step_hz,
            self.cfg.harmonic_freq_min_hz,
            self.cfg.harmonic_freq_max_hz,
        )

        # Zero-Collision Uniqueness Guard with deterministic_frequency_perturbation
        selected_state = initial_state
        selected_catalysts = initial_catalysts
        selected_exotics = exotic_ids
        selected_freq = harmonic_freq_hz
        recipe_hash = ""

        for attempt in range(self.cfg.unique_collision_retry_cap + 1):
            trace_pipe = "|".join(selected_catalysts)
            exotics_pipe = "|".join(selected_exotics)
            candidate_hash = _compute_recipe_hash(
                realm_level=selected_state.realm_level,
                state_primitive_id=selected_state.id,
                base_carrier_element=base_carrier,
                trace_catalysts_pipe=trace_pipe,
                harmonic_freq_hz=selected_freq,
                p_min_atm=p_min_atm,
                p_max_atm=p_max_atm,
                t_min_K=t_min_K,
                t_max_K=t_max_K,
                unlocked_exotic_primitives_pipe=exotics_pipe,
            )
            candidate_solvent_id = f"UNQ_{base_carrier}_{selected_state.id}_{candidate_hash[:8].upper()}"
            if candidate_hash not in seen_hashes and candidate_solvent_id not in seen_solvent_ids:
                recipe_hash = candidate_hash
                break

            # Deterministic perturbation step
            step_delta = (attempt + 1) * self.cfg.harmonic_freq_step_hz
            candidate_freq = base_freq + step_delta
            if candidate_freq > self.cfg.harmonic_freq_max_hz:
                candidate_freq = self.cfg.harmonic_freq_min_hz + ((candidate_freq - self.cfg.harmonic_freq_min_hz) % (self.cfg.harmonic_freq_max_hz - self.cfg.harmonic_freq_min_hz))
            selected_freq = _quantize_freq(
                candidate_freq,
                self.cfg.harmonic_freq_step_hz,
                self.cfg.harmonic_freq_min_hz,
                self.cfg.harmonic_freq_max_hz,
            )

            if attempt % 3 == 1 and len(catalyst_pool) > 1:
                selected_catalysts = self._pick_catalysts(catalyst_pool, rng, shift=attempt)
            if attempt % 3 == 2 and len(candidate_states) > 1:
                selected_state = candidate_states[attempt % len(candidate_states)]
                selected_exotics = self._select_exotic_primitives(
                    pocket=pocket,
                    realm_level=selected_state.realm_level,
                    all_exotics=all_exotics,
                    realm_layers=realm_layers,
                    rng=rng,
                )
        else:
            raise UniqueRecipeCollisionError(
                f"Exceeded {self.cfg.unique_collision_retry_cap} collision retries for pocket {pocket.pocket_id}"
            )

        solvent_id = f"UNQ_{base_carrier}_{selected_state.id}_{recipe_hash[:8].upper()}"
        return UniqueSolventRecipe(
            world_id=world_id,
            solvent_id=solvent_id,
            pocket_id=pocket.pocket_id,
            biome_id=pocket.biome_id,
            realm_level=selected_state.realm_level,
            state_primitive_id=selected_state.id,
            base_carrier_element=base_carrier,
            trace_catalysts_pipe="|".join(selected_catalysts),
            harmonic_freq_hz=selected_freq,
            p_min_atm=p_min_atm,
            p_max_atm=p_max_atm,
            t_min_K=t_min_K,
            t_max_K=t_max_K,
            unlocked_exotic_primitives_pipe="|".join(selected_exotics),
            habitat_geometry_hint=pocket.habitat_geometry_hint,
            isolation_shield_score=round(shield, 6),
            recipe_hash=recipe_hash,
        )

    def _select_candidate_states(
        self,
        pocket: UniquePocket,
        all_states: tuple[NormalizedStatePrimitive, ...],
        rng: Any,
    ) -> list[NormalizedStatePrimitive]:
        if not all_states:
            return [
                NormalizedStatePrimitive(
                    id="COMPOUND_SYNTHETIC_GEL",
                    name="Compound Synthetic Gel",
                    state_category="COMPOUND",
                    realm_level="COMPOUND",
                    constituent_base_states=("SOLID", "LIQUID"),
                    mobility_drag_coeff=0.5,
                    buoyancy_support_factor=0.6,
                    em_field_coupling=0.4,
                    raw_obj=None,
                )
            ]

        hint = "AIR" if pocket.realm_level_hint.upper() == "GAS" else pocket.realm_level_hint.upper()
        fallback_order = COMPOUND_STATE_FALLBACK_MATRIX.get(hint, DEFAULT_FALLBACK_ORDER)

        # Heavily favor COMPOUND and SUPERCRITICAL states for combinatorial diversity
        compound_states = [s for s in all_states if s.state_category == "COMPOUND" or s.realm_level == "COMPOUND"]
        supercritical_states = [s for s in all_states if s.realm_level == "SUPERCRITICAL"]
        hint_states = [s for s in all_states if s.realm_level == hint]

        ordered: list[NormalizedStatePrimitive] = []
        seen_ids: set[str] = set()

        def _append_shuffled(pool: list[NormalizedStatePrimitive]) -> None:
            copied = list(pool)
            rng.shuffle(copied)
            for item in copied:
                if item.id not in seen_ids:
                    seen_ids.add(item.id)
                    ordered.append(item)

        if hint in ("COMPOUND", "SUPERCRITICAL"):
            _append_shuffled(hint_states)
            _append_shuffled(compound_states)
            _append_shuffled(supercritical_states)
        elif pocket.local_pressure_atm >= 20.0 or pocket.em_flux >= 0.45 or len(pocket.trace_elements) >= 2:
            # High-pressure / EM-rich / multi-trace pockets promote to COMPOUND / SUPERCRITICAL first
            _append_shuffled(compound_states)
            _append_shuffled(supercritical_states)
            _append_shuffled(hint_states)
        else:
            _append_shuffled(hint_states)
            _append_shuffled(compound_states)
            _append_shuffled(supercritical_states)

        for realm_fallback in fallback_order:
            _append_shuffled([s for s in all_states if s.realm_level == realm_fallback])

        _append_shuffled(list(all_states))
        return ordered

    def _select_base_carrier(
        self,
        pocket: UniquePocket,
        biome: Module1Biome,
        all_elements: tuple[str, ...],
        rng: Any,
    ) -> str:
        candidates: list[str] = []
        if pocket.trace_elements:
            candidates.extend(pocket.trace_elements)
        for sp in biome.solvent_pools:
            candidates.append(sp.element_id)
        if not candidates and all_elements:
            candidates.extend(all_elements[:8])
        if not candidates:
            return "H2O"
        dedup = list(dict.fromkeys(candidates))
        return dedup[rng.randrange(len(dedup))]

    def _build_catalyst_pool(
        self,
        pocket: UniquePocket,
        biome: Module1Biome,
        all_elements: tuple[str, ...],
        base_carrier: str,
    ) -> list[str]:
        pool: list[str] = []
        for elem in pocket.trace_elements:
            if elem != base_carrier:
                pool.append(elem)
        for ep in biome.common_exotic_pools:
            for cat in ep.trace_catalysts:
                if cat != base_carrier:
                    pool.append(cat)
        for elem in all_elements:
            if elem != base_carrier:
                pool.append(elem)
        dedup = list(dict.fromkeys(pool))
        if not dedup:
            return [base_carrier]
        return dedup

    def _pick_catalysts(self, pool: list[str], rng: Any, *, shift: int) -> tuple[str, ...]:
        if len(pool) <= 1:
            return tuple(pool)
        count = min(
            len(pool),
            rng.randint(self.cfg.min_trace_catalysts_per_pocket, self.cfg.max_trace_catalysts_per_pocket),
        )
        rotated = pool[shift % len(pool) :] + pool[: shift % len(pool)]
        return tuple(sorted(rotated[:count]))

    def _select_exotic_primitives(
        self,
        *,
        pocket: UniquePocket,
        realm_level: str,
        all_exotics: tuple[NormalizedExoticPrimitive, ...],
        realm_layers: Mapping[str, RealmLayerSpec],
        rng: Any,
    ) -> tuple[str, ...]:
        if not all_exotics:
            return ("EXOTIC_NONE",)

        layer = realm_layers.get(realm_level)
        pocket_energy = max(0.0, pocket.em_flux) + clamp(pocket.isolation_shield_score, 0.0, 1.0) * 0.5 + (
            layer.energy_leak_budget if layer is not None else 0.0
        )

        # Tier 1: Matches realm_level and meets energy_floor
        eligible = [
            ex
            for ex in all_exotics
            if realm_level in ex.valid_realm_levels and pocket_energy >= ex.energy_floor
        ]
        # Tier 2: Matches realm_level regardless of floor (isolated pocket amplification)
        if not eligible:
            eligible = [ex for ex in all_exotics if realm_level in ex.valid_realm_levels]
        # Tier 3: COMPOUND/SUPERCRITICAL fallback
        if not eligible:
            eligible = [
                ex
                for ex in all_exotics
                if "COMPOUND" in ex.valid_realm_levels or "SUPERCRITICAL" in ex.valid_realm_levels
            ]
        # Tier 4: Lowest energy_floor primitive across 0C
        if not eligible:
            eligible = sorted(all_exotics, key=lambda ex: (ex.energy_floor, ex.id))

        eligible_sorted = sorted(eligible, key=lambda ex: (ex.energy_floor, ex.id))
        target_count = min(
            len(eligible_sorted),
            rng.randint(self.cfg.min_unlocked_exotics_per_pocket, self.cfg.max_unlocked_exotics_per_pocket),
        )
        chosen = rng.sample(eligible_sorted, k=target_count) if len(eligible_sorted) >= target_count else eligible_sorted
        return tuple(sorted(ex.id for ex in chosen))
