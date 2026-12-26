from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Module2Config:
    """Centralized, explicit physicochemical and guardrail configuration for Module 2."""

    schema_version: str = "1.0"
    min_viability: float = 0.25

    # emergent_params strict guardrail limits (Section A & B)
    emergent_max_depth: int = 4
    emergent_max_bytes: int = 8192

    # Cycle-modulated scoring weights (Section C.2.1)
    weight_cycle_turnover: float = 0.16
    weight_energy_ceiling_reward: float = 0.18
    weight_energy_ceiling_fragility_penalty: float = 0.24
    weight_shadow_stabilization: float = 0.08
    bonus_continuous_phase: float = 0.06
    penalty_intermittent_instability: float = 0.03

    # Emergent flag classification thresholds
    threshold_self_reforming_flexibility: float = 0.72
    threshold_self_reforming_metabolic: float = 0.55
    threshold_magnetoreception_sensing: float = 0.55
    threshold_magnetoreception_shielding: float = 0.50
    threshold_magnetoreception_em_flux: float = 0.25
    threshold_radiation_tensile: float = 0.75
    threshold_cryo_temp_K: float = 150.0
    threshold_liquid_metal_conductivity: float = 0.75
    threshold_liquid_metal_density: float = 2.2

    # Migration barrier difficulty weights
    barrier_weight_solvent_mismatch: float = 0.35
    barrier_weight_polymer_mismatch: float = 0.25
    barrier_weight_thermal_gap: float = 0.20
    barrier_weight_pressure_ratio: float = 0.10
    barrier_weight_terrain_corridor: float = 0.10
    barrier_thermal_scale_K: float = 150.0
    barrier_pressure_log_scale: float = 2.0

    # Stratified coupled realm coupling & bleed bounds (Section C.2.2)
    coupling_min: float = 0.005
    coupling_max: float = 0.05
    bleed_min: float = 0.01
    bleed_max: float = 0.08

    # Unique exotic solvent combinator parameters (Section C.2.3)
    harmonic_freq_min_hz: float = 1.0
    harmonic_freq_max_hz: float = 50000.0
    harmonic_freq_step_hz: float = 0.25
    pressure_tolerance_base_frac: float = 0.18
    pressure_tolerance_shield_reduction: float = 0.12
    pressure_tolerance_min_atm: float = 0.005
    temp_tolerance_base_K: float = 24.0
    temp_tolerance_shield_reduction: float = 17.0
    temp_tolerance_min_K: float = 1.0
    unique_collision_retry_cap: int = 4096
    min_unlocked_exotics_per_pocket: int = 1
    max_unlocked_exotics_per_pocket: int = 3
    min_trace_catalysts_per_pocket: int = 2
    max_trace_catalysts_per_pocket: int = 4
