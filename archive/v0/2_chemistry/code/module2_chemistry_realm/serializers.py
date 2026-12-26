from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from .guardrails import unfreeze_for_json
from .models import WorldRealmPair

BIOME_CHEMISTRIES_CSV_HEADER: tuple[str, ...] = (
    "world_id",
    "biome_id",
    "rank",
    "polymer_id",
    "solvent_id",
    "solvent_state_primitive_id",
    "phase_window",
    "viability_score",
    "cycle_modulated_score",
    "bond_flexibility",
    "structural_tensile",
    "metabolic_rate",
    "mass_density_g_cm3",
    "conductivity",
    "nerve_signal_velocity_m_s",
    "em_shielding_index",
    "em_sensing_index",
    "metabolic_drag_coeff",
    "joint_rigidity_index",
    "thermal_tolerance_min_K",
    "thermal_tolerance_max_K",
    "cohesion_mode",
)

UNIQUE_SOLVENT_REGISTRY_CSV_HEADER: tuple[str, ...] = (
    "world_id",
    "solvent_id",
    "pocket_id",
    "biome_id",
    "realm_level",
    "state_primitive_id",
    "base_carrier_element",
    "trace_catalysts_pipe",
    "harmonic_freq_hz",
    "p_min_atm",
    "p_max_atm",
    "t_min_K",
    "t_max_K",
    "unlocked_exotic_primitives_pipe",
    "habitat_geometry_hint",
    "isolation_shield_score",
    "recipe_hash",
)


def world_realm_pair_to_dict(pair: WorldRealmPair) -> dict[str, Any]:
    return {
        "schema_version": pair.schema_version,
        "world_id": pair.world_id,
        "seed": pair.seed,
        "world_viability": pair.world_viability,
        "biome_chemistries": [
            {
                "biome_id": prof.biome_id,
                "viable_backbones": [
                    {
                        "rank": entry.rank,
                        "polymer_id": entry.polymer_id,
                        "solvent_id": entry.solvent_id,
                        "solvent_state_primitive_id": entry.solvent_state_primitive_id,
                        "phase_window": entry.phase_window,
                        "viability_score": entry.viability_score,
                        "cycle_modulated_score": entry.cycle_modulated_score,
                        "physical_chemistry_vector": {
                            "bond_flexibility": entry.physical_chemistry_vector.bond_flexibility,
                            "structural_tensile": entry.physical_chemistry_vector.structural_tensile,
                            "metabolic_rate": entry.physical_chemistry_vector.metabolic_rate,
                            "mass_density_g_cm3": entry.physical_chemistry_vector.mass_density_g_cm3,
                            "conductivity": entry.physical_chemistry_vector.conductivity,
                            "nerve_signal_velocity_m_s": entry.physical_chemistry_vector.nerve_signal_velocity_m_s,
                            "em_shielding_index": entry.physical_chemistry_vector.em_shielding_index,
                            "em_sensing_index": entry.physical_chemistry_vector.em_sensing_index,
                            "metabolic_drag_coeff": entry.physical_chemistry_vector.metabolic_drag_coeff,
                            "joint_rigidity_index": entry.physical_chemistry_vector.joint_rigidity_index,
                            "thermal_tolerance_min_K": entry.physical_chemistry_vector.thermal_tolerance_min_K,
                            "thermal_tolerance_max_K": entry.physical_chemistry_vector.thermal_tolerance_max_K,
                            "cohesion_mode": entry.physical_chemistry_vector.cohesion_mode,
                        },
                        "emergent_params": unfreeze_for_json(entry.emergent_params),
                    }
                    for entry in prof.viable_backbones
                ],
                "emergent_params": unfreeze_for_json(prof.emergent_params),
            }
            for prof in pair.biome_chemistries
        ],
        "migration_chemistry_deltas": [
            {
                "from_biome_id": d.from_biome_id,
                "to_biome_id": d.to_biome_id,
                "shared_solvent": d.shared_solvent,
                "shared_polymer": d.shared_polymer,
                "thermal_adaptation_gap_K": d.thermal_adaptation_gap_K,
                "pressure_adaptation_ratio": d.pressure_adaptation_ratio,
                "chemical_barrier_difficulty": d.chemical_barrier_difficulty,
            }
            for d in pair.migration_chemistry_deltas
        ],
        "realm_layers": {
            realm: {
                "cohesion_mode": layer.cohesion_mode,
                "coupling_to_physical": layer.coupling_to_physical,
                "cross_level_bleed": layer.cross_level_bleed,
                "energy_leak_budget": layer.energy_leak_budget,
                "available_state_primitives": list(layer.available_state_primitives),
                "allowed_exotic_primitive_ids": list(layer.allowed_exotic_primitive_ids),
                "common_pools": [unfreeze_for_json(pool) for pool in layer.common_pools],
            }
            for realm, layer in pair.realm_layers.items()
        },
        "emergent_params": unfreeze_for_json(pair.emergent_params),
    }


def serialize_module2_outputs(pair: WorldRealmPair, output_dir: str | Path) -> dict[str, Path]:
    """
    Serialize all Module 2 baseline contracts to outputs/module2/<world_id>/:
      - world_realm_pair.json
      - biome_chemistries.csv
      - unique_solvent_registry.csv
    """
    out_root = Path(output_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    json_path = out_root / "world_realm_pair.json"
    biome_csv_path = out_root / "biome_chemistries.csv"
    unique_csv_path = out_root / "unique_solvent_registry.csv"

    payload = world_realm_pair_to_dict(pair)
    json_path.write_text(
        json.dumps(payload, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )

    with biome_csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(BIOME_CHEMISTRIES_CSV_HEADER)
        for prof in pair.biome_chemistries:
            for entry in prof.viable_backbones:
                v = entry.physical_chemistry_vector
                writer.writerow(
                    [
                        pair.world_id,
                        prof.biome_id,
                        entry.rank,
                        entry.polymer_id,
                        entry.solvent_id,
                        entry.solvent_state_primitive_id,
                        entry.phase_window,
                        entry.viability_score,
                        entry.cycle_modulated_score,
                        v.bond_flexibility,
                        v.structural_tensile,
                        v.metabolic_rate,
                        v.mass_density_g_cm3,
                        v.conductivity,
                        v.nerve_signal_velocity_m_s,
                        v.em_shielding_index,
                        v.em_sensing_index,
                        v.metabolic_drag_coeff,
                        v.joint_rigidity_index,
                        v.thermal_tolerance_min_K,
                        v.thermal_tolerance_max_K,
                        v.cohesion_mode,
                    ]
                )

    with unique_csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(UNIQUE_SOLVENT_REGISTRY_CSV_HEADER)
        for rec in pair.unique_solvents:
            writer.writerow(
                [
                    rec.world_id,
                    rec.solvent_id,
                    rec.pocket_id,
                    rec.biome_id,
                    rec.realm_level,
                    rec.state_primitive_id,
                    rec.base_carrier_element,
                    rec.trace_catalysts_pipe,
                    rec.harmonic_freq_hz,
                    rec.p_min_atm,
                    rec.p_max_atm,
                    rec.t_min_K,
                    rec.t_max_K,
                    rec.unlocked_exotic_primitives_pipe,
                    rec.habitat_geometry_hint,
                    rec.isolation_shield_score,
                    rec.recipe_hash,
                ]
            )

    return {
        "world_realm_pair.json": json_path,
        "biome_chemistries.csv": biome_csv_path,
        "unique_solvent_registry.csv": unique_csv_path,
    }
