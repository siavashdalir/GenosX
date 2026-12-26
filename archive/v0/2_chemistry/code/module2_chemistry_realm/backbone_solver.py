from __future__ import annotations

import math
from typing import Any

from .adapters_m0 import (
    Module0Adapter,
    NormalizedBiomechanics,
    NormalizedViableCandidate,
    _get_attr_or_key,
)
from .config import Module2Config
from .guardrails import assert_finite, clamp, sanitize_and_freeze_emergent_params
from .models import (
    BiomeAdjacencyEdge,
    BiomeChemistryProfile,
    CohesionMode,
    MigrationChemistryDelta,
    Module1Biome,
    Module1WorldBundle,
    PhaseWindow,
    PhysicalChemistryVector,
    ViableBackboneEntry,
)

LIQUID_METAL_SOLVENTS: frozenset[str] = frozenset({"GA", "HG", "NAK", "GALLIUM", "MERCURY", "FE", "SN", "LI"})


def _safe_prop(obj: Any, names: tuple[str, ...], default: float, low: float, high: float) -> float:
    raw = _get_attr_or_key(obj, *names, default=default)
    try:
        return clamp(assert_finite(float(raw), names[0]), low, high)
    except Exception:
        return default


def _classify_cohesion_mode(
    polymer_obj: Any,
    solvent_id: str,
    bond_flexibility: float,
    structural_tensile: float,
    joint_rigidity: float,
    liquid_metal_solvent: bool,
) -> CohesionMode:
    explicit = str(_get_attr_or_key(polymer_obj, "cohesion_mode", default="")).strip().upper()
    if explicit in {"ELASTIC_POLYMER", "RIGID_LATTICE", "FLUID_AMALGAM", "CRYSTALLINE"}:
        return explicit  # type: ignore[return-value]
    if liquid_metal_solvent or (bond_flexibility >= 0.72 and joint_rigidity <= 0.30):
        return "FLUID_AMALGAM"
    if structural_tensile >= 0.72 and joint_rigidity >= 0.68:
        return "CRYSTALLINE" if bond_flexibility <= 0.30 else "RIGID_LATTICE"
    if bond_flexibility >= 0.45:
        return "ELASTIC_POLYMER"
    return "RIGID_LATTICE"


class PhysicalBackboneAndBiomechanicsSolver:
    """
    Section 2.1 Solver:
      - Evaluates BOTH temp_day_peak_K and temp_night_min_K via Module 0 discover_viable_chemical_backbones
      - Integrates Module 0 polymer biomechanics and phase tolerances
      - Modulates viability score with cycle_driver + mountain_shadow_factor + stability_index
      - Applies sterile_graceful_downgrade if a VIABLE_LIFE/NUDGED_VIABLE biome yields zero pairs
    """

    def __init__(self, m0: Module0Adapter, config: Module2Config) -> None:
        self.m0 = m0
        self.cfg = config

    def solve_all_biomes(self, bundle: Module1WorldBundle) -> tuple[BiomeChemistryProfile, ...]:
        profiles: list[BiomeChemistryProfile] = []
        for biome in bundle.biomes:
            profiles.append(self._solve_biome(biome))
        return tuple(profiles)

    def _solve_biome(self, biome: Module1Biome) -> BiomeChemistryProfile:
        mc = biome.microclimate
        cd = biome.cycle_driver

        abundances: dict[str, float] = {}
        pool_by_elem_phase: dict[tuple[str, str], str] = {}
        pool_by_elem: dict[str, str] = {}
        for sp in biome.solvent_pools:
            abundances[sp.element_id] = abundances.get(sp.element_id, 0.0) + max(0.0, sp.pool_abundance)
            if sp.state_primitive_id:
                pool_by_elem_phase[(sp.element_id, sp.phase_window.upper())] = sp.state_primitive_id
                pool_by_elem.setdefault(sp.element_id, sp.state_primitive_id)

        day_candidates = self.m0.discover_viable_backbones(
            mc.temp_day_peak_K,
            mc.local_pressure_atm,
            abundances=abundances,
            min_viability=self.cfg.min_viability,
        )
        night_candidates = self.m0.discover_viable_backbones(
            mc.temp_night_min_K,
            mc.local_pressure_atm,
            abundances=abundances,
            min_viability=self.cfg.min_viability,
        )

        merged: dict[tuple[str, str], dict[str, NormalizedViableCandidate]] = {}
        for cand in day_candidates:
            merged.setdefault((cand.polymer_id, cand.solvent_id), {})["DAY_PEAK"] = cand
        for cand in night_candidates:
            merged.setdefault((cand.polymer_id, cand.solvent_id), {})["NIGHT_MIN"] = cand

        if not merged:
            # sterile_graceful_downgrade on viable-flagged worlds with empty discoveries
            downgrade_params = sanitize_and_freeze_emergent_params(
                {
                    **dict(biome.emergent_params),
                    "abiotic_biome_downgrade": True,
                    "sterile_graceful_downgrade": True,
                    "precheck_hint": biome.chemical_viability_precheck.top_backbone_hint,
                },
                mandatory_keys=("abiotic_biome_downgrade", "sterile_graceful_downgrade"),
                max_depth=self.cfg.emergent_max_depth,
                max_bytes=self.cfg.emergent_max_bytes,
            )
            return BiomeChemistryProfile(
                biome_id=biome.biome_id,
                viable_backbones=(),
                emergent_params=downgrade_params,
            )

        evaluated_entries: list[ViableBackboneEntry] = []
        for (polymer_id, solvent_id), window_map in sorted(merged.items()):
            has_day = "DAY_PEAK" in window_map
            has_night = "NIGHT_MIN" in window_map

            if has_day and has_night:
                phase_window: PhaseWindow = "CONTINUOUS"
                cand = window_map["DAY_PEAK"]
                base_viability = 0.5 * (window_map["DAY_PEAK"].viability_score + window_map["NIGHT_MIN"].viability_score)
                eval_temp_K = 0.5 * (mc.temp_day_peak_K + mc.temp_night_min_K)
            elif has_day:
                phase_window = "DAY_PEAK"
                cand = window_map["DAY_PEAK"]
                base_viability = cand.viability_score
                eval_temp_K = mc.temp_day_peak_K
            else:
                phase_window = "NIGHT_MIN"
                cand = window_map["NIGHT_MIN"]
                base_viability = cand.viability_score
                eval_temp_K = mc.temp_night_min_K

            biomech = self.m0.evaluate_biomechanics(cand, eval_temp_K)
            state_prim_id = self._resolve_solvent_state_primitive(
                solvent_id=solvent_id,
                phase_window=phase_window,
                eval_temp_K=eval_temp_K,
                pressure_atm=mc.local_pressure_atm,
                pool_by_elem_phase=pool_by_elem_phase,
                pool_by_elem=pool_by_elem,
            )
            vector, liquid_metal_flag = self._derive_physical_chemistry_vector(
                cand=cand,
                biomech=biomech,
                eval_temp_K=eval_temp_K,
                pressure_atm=mc.local_pressure_atm,
            )
            cycle_score = self._compute_cycle_modulated_score(
                base_viability=base_viability,
                phase_window=phase_window,
                vector=vector,
                cand=cand,
                biome=biome,
            )
            entry_emergent = self._build_entry_emergent_params(
                cand=cand,
                biome=biome,
                vector=vector,
                phase_window=phase_window,
                liquid_metal_flag=liquid_metal_flag,
                biomech_sanitized=biomech.sanitized,
            )

            evaluated_entries.append(
                ViableBackboneEntry(
                    rank=0,
                    polymer_id=polymer_id,
                    solvent_id=solvent_id,
                    solvent_state_primitive_id=state_prim_id,
                    phase_window=phase_window,
                    viability_score=round(clamp(base_viability, 0.0, 1.0), 6),
                    cycle_modulated_score=round(clamp(cycle_score, 0.0, 1.0), 6),
                    physical_chemistry_vector=vector,
                    emergent_params=entry_emergent,
                )
            )

        evaluated_entries.sort(
            key=lambda e: (-e.cycle_modulated_score, -e.viability_score, e.polymer_id, e.solvent_id, e.phase_window)
        )

        ranked_entries = tuple(
            ViableBackboneEntry(
                rank=idx,
                polymer_id=e.polymer_id,
                solvent_id=e.solvent_id,
                solvent_state_primitive_id=e.solvent_state_primitive_id,
                phase_window=e.phase_window,
                viability_score=e.viability_score,
                cycle_modulated_score=e.cycle_modulated_score,
                physical_chemistry_vector=e.physical_chemistry_vector,
                emergent_params=e.emergent_params,
            )
            for idx, e in enumerate(evaluated_entries, start=1)
        )

        biome_emergent = sanitize_and_freeze_emergent_params(
            {
                **dict(biome.emergent_params),
                "viable_pair_count": len(ranked_entries),
                "multi_backbone_expanded": len(ranked_entries) > 1,
                "dominant_cycle_mechanism": cd.dominant_mechanism,
                "top_polymer_id": ranked_entries[0].polymer_id,
                "top_solvent_id": ranked_entries[0].solvent_id,
            },
            mandatory_keys=("viable_pair_count", "top_polymer_id", "top_solvent_id"),
            max_depth=self.cfg.emergent_max_depth,
            max_bytes=self.cfg.emergent_max_bytes,
        )

        return BiomeChemistryProfile(
            biome_id=biome.biome_id,
            viable_backbones=ranked_entries,
            emergent_params=biome_emergent,
        )

    def _resolve_solvent_state_primitive(
        self,
        *,
        solvent_id: str,
        phase_window: PhaseWindow,
        eval_temp_K: float,
        pressure_atm: float,
        pool_by_elem_phase: dict[tuple[str, str], str],
        pool_by_elem: dict[str, str],
    ) -> str:
        if (solvent_id, phase_window) in pool_by_elem_phase:
            return pool_by_elem_phase[(solvent_id, phase_window)]
        if solvent_id in pool_by_elem:
            return pool_by_elem[solvent_id]
        matter_state = self.m0.determine_matter_state(solvent_id, eval_temp_K, pressure_atm)
        return self.m0.resolve_state_primitive_id(solvent_id, matter_state)

    def _derive_physical_chemistry_vector(
        self,
        *,
        cand: NormalizedViableCandidate,
        biomech: NormalizedBiomechanics,
        eval_temp_K: float,
        pressure_atm: float,
    ) -> tuple[PhysicalChemistryVector, bool]:
        poly = cand.polymer_obj
        solv = cand.solvent_obj

        bond_flexibility = _safe_prop(
            poly,
            ("bond_flexibility", "flexibility"),
            default=clamp(1.0 - 0.65 * biomech.joint_rigidity_index, 0.05, 0.98),
            low=0.0,
            high=1.0,
        )
        chain_bond_energy = _safe_prop(
            poly,
            ("chain_bond_energy", "bond_energy_kj_mol", "bond_energy"),
            default=350.0,
            low=10.0,
            high=1500.0,
        )
        tensile_default = clamp((chain_bond_energy / 650.0) * 0.75 + biomech.joint_rigidity_index * 0.25, 0.05, 1.0)
        structural_tensile = _safe_prop(
            poly,
            ("structural_tensile", "tensile_strength"),
            default=tensile_default,
            low=0.0,
            high=1.0,
        )

        # Arrhenius-style thermal scaling around 290 K mitigated by metabolic drag
        thermal_factor = clamp(math.exp(-max(0.0, 290.0 - eval_temp_K) / 180.0), 0.08, 1.6)
        base_metabolic = _safe_prop(
            poly,
            ("metabolic_rate", "base_metabolic_rate"),
            default=0.55,
            low=0.01,
            high=1.0,
        )
        metabolic_rate = clamp((base_metabolic * thermal_factor) / (1.0 + 0.45 * biomech.metabolic_drag_coeff), 0.02, 1.0)

        solvent_density = _safe_prop(
            solv,
            ("density_g_cm3", "mass_density_g_cm3", "density"),
            default=1.0,
            low=0.05,
            high=25.0,
        )
        poly_density = _safe_prop(
            poly,
            ("density_g_cm3", "mass_density_g_cm3", "density"),
            default=1.12,
            low=0.1,
            high=25.0,
        )
        mass_density = clamp(0.65 * solvent_density + 0.35 * poly_density, 0.05, 25.0)

        conductivity = _safe_prop(
            solv,
            ("conductivity", "electrical_conductivity"),
            default=clamp(0.25 + 0.45 * biomech.em_sensing_index + 0.15 * biomech.em_shielding_index, 0.01, 1.0),
            low=0.0,
            high=1.0,
        )

        liquid_metal_flag = (
            cand.solvent_id.upper() in LIQUID_METAL_SOLVENTS
            or (
                conductivity >= self.cfg.threshold_liquid_metal_conductivity
                and mass_density >= self.cfg.threshold_liquid_metal_density
            )
        )
        if liquid_metal_flag:
            conductivity = max(conductivity, 0.85)

        melt_k, boil_k = self.m0.effective_phase_temps(cand.solvent_id, pressure_atm)
        poly_tmin = _safe_prop(
            poly,
            ("thermal_tolerance_min_K", "thermal_min_K", "t_min_K"),
            default=max(20.0, melt_k - 15.0),
            low=1.0,
            high=5000.0,
        )
        poly_tmax = _safe_prop(
            poly,
            ("thermal_tolerance_max_K", "thermal_max_K", "t_max_K"),
            default=boil_k + 25.0,
            low=poly_tmin + 5.0,
            high=6000.0,
        )
        tol_min = max(1.0, min(poly_tmin, melt_k))
        tol_max = max(tol_min + 5.0, max(poly_tmax, boil_k))

        cohesion_mode = _classify_cohesion_mode(
            poly,
            cand.solvent_id,
            bond_flexibility,
            structural_tensile,
            biomech.joint_rigidity_index,
            liquid_metal_flag,
        )

        vector = PhysicalChemistryVector(
            bond_flexibility=round(bond_flexibility, 6),
            structural_tensile=round(structural_tensile, 6),
            metabolic_rate=round(metabolic_rate, 6),
            mass_density_g_cm3=round(mass_density, 6),
            conductivity=round(conductivity, 6),
            nerve_signal_velocity_m_s=round(biomech.nerve_signal_velocity_m_s, 6),
            em_shielding_index=round(biomech.em_shielding_index, 6),
            em_sensing_index=round(biomech.em_sensing_index, 6),
            metabolic_drag_coeff=round(biomech.metabolic_drag_coeff, 6),
            joint_rigidity_index=round(biomech.joint_rigidity_index, 6),
            thermal_tolerance_min_K=round(tol_min, 3),
            thermal_tolerance_max_K=round(tol_max, 3),
            cohesion_mode=cohesion_mode,
        )
        return vector, liquid_metal_flag

    def _compute_cycle_modulated_score(
        self,
        *,
        base_viability: float,
        phase_window: PhaseWindow,
        vector: PhysicalChemistryVector,
        cand: NormalizedViableCandidate,
        biome: Module1Biome,
    ) -> float:
        cd = biome.cycle_driver
        mc = biome.microclimate

        chain_bond_energy = _safe_prop(
            cand.polymer_obj,
            ("chain_bond_energy", "bond_energy_kj_mol", "bond_energy"),
            default=vector.structural_tensile * 600.0,
            low=10.0,
            high=1500.0,
        )
        bond_strength_norm = clamp(0.5 * vector.structural_tensile + 0.5 * (chain_bond_energy / 700.0), 0.0, 1.0)
        fragility = max(0.0, 1.0 - bond_strength_norm)

        # High cycle_frequency_hz_norm rewards faster metabolic turnover
        turnover_term = self.cfg.weight_cycle_turnover * cd.cycle_frequency_hz_norm * (vector.metabolic_rate - 0.45)

        # High energy_ceiling penalizes fragile chains and rewards high chain_bond_energy / structural_tensile
        mitigation = (1.0 - 0.45 * cd.stability_index) * (1.0 - 0.35 * mc.mountain_shadow_factor)
        ceiling_term = cd.energy_ceiling * (
            self.cfg.weight_energy_ceiling_reward * bond_strength_norm
            - self.cfg.weight_energy_ceiling_fragility_penalty * fragility * mitigation
        )

        # mountain_shadow_factor & stability_index stabilize delicate polymers in harsh worlds
        shadow_stabilization = (
            self.cfg.weight_shadow_stabilization
            * mc.mountain_shadow_factor
            * cd.stability_index
            * (0.4 + 0.6 * fragility)
        )

        continuity_term = (
            self.cfg.bonus_continuous_phase
            if phase_window == "CONTINUOUS"
            else -self.cfg.penalty_intermittent_instability * (1.0 - cd.stability_index)
        )

        raw_score = base_viability + turnover_term + ceiling_term + shadow_stabilization + continuity_term
        return clamp(assert_finite(raw_score, "cycle_modulated_score"), 0.0, 1.0)

    def _build_entry_emergent_params(
        self,
        *,
        cand: NormalizedViableCandidate,
        biome: Module1Biome,
        vector: PhysicalChemistryVector,
        phase_window: PhaseWindow,
        liquid_metal_flag: bool,
        biomech_sanitized: bool,
    ) -> Any:
        cd = biome.cycle_driver
        mc = biome.microclimate
        eval_temp_K = (
            0.5 * (mc.temp_day_peak_K + mc.temp_night_min_K)
            if phase_window == "CONTINUOUS"
            else (mc.temp_day_peak_K if phase_window == "DAY_PEAK" else mc.temp_night_min_K)
        )
        flags: dict[str, Any] = {
            "liquid_metal_solvent": bool(liquid_metal_flag),
            "self_reforming_fluid_skeleton": bool(
                vector.cohesion_mode == "FLUID_AMALGAM"
                or (
                    vector.bond_flexibility >= self.cfg.threshold_self_reforming_flexibility
                    and vector.metabolic_rate >= self.cfg.threshold_self_reforming_metabolic
                )
            ),
            "magnetoreception_native": bool(
                vector.em_sensing_index >= self.cfg.threshold_magnetoreception_sensing
                or (
                    vector.em_shielding_index >= self.cfg.threshold_magnetoreception_shielding
                    and cd.em_pulse_flux >= self.cfg.threshold_magnetoreception_em_flux
                )
            ),
            "radiation_hardened_polymer": bool(
                vector.structural_tensile >= self.cfg.threshold_radiation_tensile
                and vector.em_shielding_index >= self.cfg.threshold_magnetoreception_shielding
            ),
            "cryogenic_tunneling_metabolism": bool(eval_temp_K <= self.cfg.threshold_cryo_temp_K),
            "phase_window_specialist": bool(phase_window in ("DAY_PEAK", "NIGHT_MIN")),
            "backbone_elements": list(cand.backbone_elements),
        }
        if biomech_sanitized:
            flags["biomechanics_sanitized"] = True

        return sanitize_and_freeze_emergent_params(
            flags,
            mandatory_keys=("liquid_metal_solvent", "self_reforming_fluid_skeleton", "magnetoreception_native"),
            max_depth=self.cfg.emergent_max_depth,
            max_bytes=self.cfg.emergent_max_bytes,
        )


class MigrationChemistryDeltaSolver:
    """Joins biome_adjacency.csv edges with per-biome backbone winners for Module 3."""

    def __init__(self, config: Module2Config) -> None:
        self.cfg = config

    def compute_deltas(
        self,
        bundle: Module1WorldBundle,
        biome_profiles: tuple[BiomeChemistryProfile, ...],
    ) -> tuple[MigrationChemistryDelta, ...]:
        biome_map = {b.biome_id: b for b in bundle.biomes}
        profile_map = {p.biome_id: p for p in biome_profiles}

        deltas: list[MigrationChemistryDelta] = []
        for edge in bundle.adjacency_edges:
            deltas.append(self._compute_edge(edge, biome_map[edge.from_biome_id], biome_map[edge.to_biome_id], profile_map))
        return tuple(deltas)

    def _compute_edge(
        self,
        edge: BiomeAdjacencyEdge,
        from_biome: Module1Biome,
        to_biome: Module1Biome,
        profile_map: dict[str, BiomeChemistryProfile],
    ) -> MigrationChemistryDelta:
        from_prof = profile_map.get(edge.from_biome_id)
        to_prof = profile_map.get(edge.to_biome_id)

        p_from = max(1e-6, from_biome.microclimate.local_pressure_atm)
        p_to = max(1e-6, to_biome.microclimate.local_pressure_atm)
        pressure_ratio = round(clamp(p_to / p_from, 1e-4, 1e4), 6)

        if not from_prof or not to_prof or not from_prof.viable_backbones or not to_prof.viable_backbones:
            return MigrationChemistryDelta(
                from_biome_id=edge.from_biome_id,
                to_biome_id=edge.to_biome_id,
                shared_solvent=False,
                shared_polymer=False,
                thermal_adaptation_gap_K=round(abs(edge.temp_delta_K), 4),
                pressure_adaptation_ratio=pressure_ratio,
                chemical_barrier_difficulty=1.0,
            )

        from_top = from_prof.viable_backbones[0]
        to_top = to_prof.viable_backbones[0]

        shared_solvent = from_top.solvent_id == to_top.solvent_id
        shared_polymer = from_top.polymer_id == to_top.polymer_id

        tol_min = from_top.physical_chemistry_vector.thermal_tolerance_min_K
        tol_max = from_top.physical_chemistry_vector.thermal_tolerance_max_K
        to_night = to_biome.microclimate.temp_night_min_K
        to_day = to_biome.microclimate.temp_day_peak_K

        overshoot_low = max(0.0, tol_min - to_night)
        overshoot_high = max(0.0, to_day - tol_max)
        tolerance_gap = max(overshoot_low, overshoot_high)

        from_mid_T = 0.5 * (from_biome.microclimate.temp_night_min_K + from_biome.microclimate.temp_day_peak_K)
        to_mid_T = 0.5 * (to_night + to_day)
        thermal_gap = max(tolerance_gap, abs(to_mid_T - from_mid_T))

        pressure_log_penalty = clamp(
            abs(math.log10(max(pressure_ratio, 1e-6))) / self.cfg.barrier_pressure_log_scale,
            0.0,
            1.0,
        )
        thermal_penalty = clamp(thermal_gap / self.cfg.barrier_thermal_scale_K, 0.0, 1.0)
        corridor_penalty = clamp(edge.barrier_difficulty_norm, 0.0, 1.0)

        barrier = (
            (0.0 if shared_solvent else self.cfg.barrier_weight_solvent_mismatch)
            + (0.0 if shared_polymer else self.cfg.barrier_weight_polymer_mismatch)
            + self.cfg.barrier_weight_thermal_gap * thermal_penalty
            + self.cfg.barrier_weight_pressure_ratio * pressure_log_penalty
            + self.cfg.barrier_weight_terrain_corridor * corridor_penalty
        )

        return MigrationChemistryDelta(
            from_biome_id=edge.from_biome_id,
            to_biome_id=edge.to_biome_id,
            shared_solvent=shared_solvent,
            shared_polymer=shared_polymer,
            thermal_adaptation_gap_K=round(thermal_gap, 4),
            pressure_adaptation_ratio=pressure_ratio,
            chemical_barrier_difficulty=round(clamp(barrier, 0.0, 1.0), 6),
        )
