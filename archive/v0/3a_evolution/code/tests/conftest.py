"""Deterministic fixtures mocking Module 0, Module 1, and Module 2 world contracts (including 6-world suite)."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest


@dataclass
class MockOutcomeDataclass:
    """Dataclass with alternate attribute names to test defensive_m0_adapter."""

    success_probability: float
    initiator_wins: bool
    mass_transfer: float
    purity_gain: float


def write_world_fixture(
    base_dir: Path,
    world_id: str,
    *,
    world_viability: str = "VIABLE_LIFE",
    seed: int = 101,
    gravity_g: float = 1.0,
    biomes: list[dict[str, Any]] | None = None,
    migration_deltas: list[dict[str, Any]] | None = None,
    unique_rows: list[dict[str, Any]] | None = None,
) -> tuple[Path, Path]:
    m1_root = base_dir / "outputs" / "module1"
    m2_root = base_dir / "outputs" / "module2"
    m1_dir = m1_root / world_id
    m2_dir = m2_root / world_id
    m1_dir.mkdir(parents=True, exist_ok=True)
    m2_dir.mkdir(parents=True, exist_ok=True)

    biomes = biomes or []
    migration_deltas = migration_deltas or []
    unique_rows = unique_rows or []

    # Module 1: world_state.json
    world_state = {
        "world_id": world_id,
        "planetary_globals": {"gravity_g": gravity_g},
        "biomes": [
            {
                "biome_id": b["biome_id"],
                "relief_archetype": b.get("relief_archetype", "PLAINS"),
                "microclimate": {
                    "temperature_K": b.get("temperature_K", 288.0),
                    "pressure_atm": b.get("pressure_atm", 1.0),
                },
                "cycle_driver": {
                    "cycle_frequency_hz_norm": b.get("cycle_frequency_hz_norm", 0.5),
                    "energy_ceiling": b.get("energy_ceiling", 1.0),
                    "stability_index": b.get("stability_index", 0.8),
                },
                "terrain_physics": {
                    "erosion_rate": b.get("erosion_rate", 0.2),
                    "wind_shear": b.get("wind_shear", 0.2),
                    "dominant_surface_fluid_density": b.get("dominant_surface_fluid_density", 1.2),
                },
            }
            for b in biomes
        ],
    }
    (m1_dir / "world_state.json").write_text(json.dumps(world_state, indent=2), encoding="utf-8")

    # Module 1: biomes_summary.csv
    with (m1_dir / "biomes_summary.csv").open("w", encoding="utf-8", newline="") as fh:
        cols = [
            "world_id",
            "biome_id",
            "relief_archetype",
            "temperature_K",
            "pressure_atm",
            "energy_ceiling",
            "stability_index",
        ]
        writer = csv.DictWriter(fh, fieldnames=cols)
        writer.writeheader()
        for b in biomes:
            writer.writerow(
                {
                    "world_id": world_id,
                    "biome_id": b["biome_id"],
                    "relief_archetype": b.get("relief_archetype", "PLAINS"),
                    "temperature_K": b.get("temperature_K", 288.0),
                    "pressure_atm": b.get("pressure_atm", 1.0),
                    "energy_ceiling": b.get("energy_ceiling", 1.0),
                    "stability_index": b.get("stability_index", 0.8),
                }
            )

    # Module 2: world_realm_pair.json
    realm_layers = {
        layer: {
            "cohesion_mode": f"{layer}_COHESION",
            "coupling_to_physical": 0.08 if world_viability != "STERILE_WORLD" else 0.0,
            "cross_level_bleed": 0.15,
            "energy_leak_budget": 0.30,
            "available_state_primitives": [f"STATE_{layer}"],
            "allowed_exotic_primitive_ids": ["COHESION_MEMORY", "PHASE_SHIFT_PULSE"],
            "common_pools": [f"POOL_{layer}_1", f"POOL_{layer}_2"],
        }
        for layer in ("AIR", "LIQUID", "SOLID", "PLASMA", "SUPERCRITICAL", "COMPOUND")
    }
    world_realm_pair = {
        "schema_version": "1.0",
        "world_id": world_id,
        "seed": seed,
        "world_viability": world_viability,
        "biome_chemistries": [
            {
                "biome_id": b["biome_id"],
                "viable_backbones": b.get("viable_backbones", []),
                "emergent_params": {"biome_tag": b["biome_id"]},
            }
            for b in biomes
        ],
        "migration_chemistry_deltas": migration_deltas,
        "realm_layers": realm_layers,
        "emergent_params": {"fixture_world": world_id},
    }
    (m2_dir / "world_realm_pair.json").write_text(json.dumps(world_realm_pair, indent=2), encoding="utf-8")

    # Module 2: biome_chemistries.csv (22 columns)
    chem_cols = [
        "world_id", "biome_id", "rank", "polymer_id", "solvent_id", "solvent_state_primitive_id",
        "phase_window", "viability_score", "cycle_modulated_score", "bond_flexibility",
        "structural_tensile", "metabolic_rate", "mass_density_g_cm3", "conductivity",
        "nerve_signal_velocity_m_s", "em_shielding_index", "em_sensing_index",
        "metabolic_drag_coeff", "joint_rigidity_index", "thermal_tolerance_min_K",
        "thermal_tolerance_max_K", "cohesion_mode",
    ]
    with (m2_dir / "biome_chemistries.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=chem_cols)
        writer.writeheader()
        for b in biomes:
            for bb in b.get("viable_backbones", []):
                vec = bb["physical_chemistry_vector"]
                writer.writerow(
                    {
                        "world_id": world_id,
                        "biome_id": b["biome_id"],
                        "rank": bb["rank"],
                        "polymer_id": bb["polymer_id"],
                        "solvent_id": bb["solvent_id"],
                        "solvent_state_primitive_id": bb["solvent_state_primitive_id"],
                        "phase_window": bb["phase_window"],
                        "viability_score": bb["viability_score"],
                        "cycle_modulated_score": bb["cycle_modulated_score"],
                        **vec,
                    }
                )

    # Module 2: unique_solvent_registry.csv (17 columns)
    uq_cols = [
        "world_id", "solvent_id", "pocket_id", "biome_id", "realm_level",
        "state_primitive_id", "base_carrier_element", "trace_catalysts_pipe",
        "harmonic_freq_hz", "p_min_atm", "p_max_atm", "t_min_K", "t_max_K",
        "unlocked_exotic_primitives_pipe", "habitat_geometry_hint",
        "isolation_shield_score", "recipe_hash",
    ]
    with (m2_dir / "unique_solvent_registry.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=uq_cols)
        writer.writeheader()
        for row in unique_rows:
            writer.writerow({"world_id": world_id, **row})

    return m1_root, m2_root


def make_backbone(rank: int, polymer_id: str, solvent_id: str, viability: float = 0.85) -> dict[str, Any]:
    return {
        "rank": rank,
        "polymer_id": polymer_id,
        "solvent_id": solvent_id,
        "solvent_state_primitive_id": "STATE_LIQUID",
        "phase_window": "LIQUID",
        "viability_score": viability,
        "cycle_modulated_score": viability * 0.95,
        "physical_chemistry_vector": {
            "bond_flexibility": 0.65,
            "structural_tensile": 0.62,
            "metabolic_rate": 0.45,
            "mass_density_g_cm3": 1.05,
            "conductivity": 0.50,
            "nerve_signal_velocity_m_s": 55.0,
            "em_shielding_index": 0.35,
            "em_sensing_index": 0.42,
            "metabolic_drag_coeff": 0.14,
            "joint_rigidity_index": 0.48,
            "thermal_tolerance_min_K": 250.0,
            "thermal_tolerance_max_K": 340.0,
            "cohesion_mode": "PHOSPHOLIPID_BILAYER",
        },
        "emergent_params": {"rank": rank},
    }


@pytest.fixture
def six_world_suite(tmp_path: Path) -> Path:
    """Create 6 realistic test worlds mirroring Module 2 contracts."""
    # 1. earth_prime (multi-backbone: POLYPEPTIDE + POLYSACCHARIDE + adjacent biomes + unique pocket)
    write_world_fixture(
        tmp_path,
        "earth_prime",
        world_viability="VIABLE_LIFE",
        seed=1,
        biomes=[
            {
                "biome_id": "temperate_plains",
                "relief_archetype": "PLAINS",
                "temperature_K": 288.0,
                "pressure_atm": 1.0,
                "energy_ceiling": 1.0,
                "viable_backbones": [
                    make_backbone(1, "POLYPEPTIDE", "H2O_LIQUID", 0.92),
                    make_backbone(2, "POLYSACCHARIDE", "H2O_LIQUID", 0.78),
                ],
            },
            {
                "biome_id": "coastal_ocean",
                "relief_archetype": "OCEAN_SHELF",
                "temperature_K": 284.0,
                "pressure_atm": 1.2,
                "dominant_surface_fluid_density": 1025.0,
                "energy_ceiling": 0.95,
                "viable_backbones": [
                    make_backbone(1, "POLYPEPTIDE", "H2O_LIQUID", 0.89),
                    make_backbone(2, "POLYSACCHARIDE", "H2O_LIQUID", 0.74),
                ],
            },
        ],
        migration_deltas=[
            {
                "from_biome_id": "temperate_plains",
                "to_biome_id": "coastal_ocean",
                "shared_solvent": True,
                "shared_polymer": True,
                "thermal_adaptation_gap_K": 8.0,
                "pressure_adaptation_ratio": 1.2,
                "chemical_barrier_difficulty": 0.25,
            }
        ],
        unique_rows=[
            {
                "solvent_id": "SOL_EP_01",
                "pocket_id": "PKT_EP_CAVERN",
                "biome_id": "coastal_ocean",
                "realm_level": "LIQUID",
                "state_primitive_id": "STATE_LIQUID",
                "base_carrier_element": "XE",
                "trace_catalysts_pipe": "PT|AU",
                "harmonic_freq_hz": 432.0,
                "p_min_atm": 2.0,
                "p_max_atm": 4.0,
                "t_min_K": 275.0,
                "t_max_K": 295.0,
                "unlocked_exotic_primitives_pipe": "RESONANT_TETHER|COHESION_MEMORY",
                "habitat_geometry_hint": "SUBMERGED_CAVERN",
                "isolation_shield_score": 0.92,
                "recipe_hash": "hash_ep_001",
            }
        ],
    )

    # 2. cryogenic_silane (cold biome with empty viable_backbones + warm hydrothermal biome)
    write_world_fixture(
        tmp_path,
        "cryogenic_silane",
        world_viability="NUDGED_VIABLE",
        seed=2,
        gravity_g=0.85,
        biomes=[
            {
                "biome_id": "frozen_nitrogen_cap",
                "relief_archetype": "GLACIAL_CAP",
                "temperature_K": 65.0,
                "pressure_atm": 0.4,
                "energy_ceiling": 0.4,
                "viable_backbones": [],
            },
            {
                "biome_id": "silane_vent_basin",
                "relief_archetype": "HYDRO_BASIN",
                "temperature_K": 220.0,
                "pressure_atm": 2.1,
                "energy_ceiling": 0.9,
                "viable_backbones": [make_backbone(1, "POLYSILANE", "CH4_LIQUID", 0.72)],
            },
        ],
        unique_rows=[
            {
                "solvent_id": "SOL_CS_01",
                "pocket_id": "PKT_CS_CRYO",
                "biome_id": "frozen_nitrogen_cap",
                "realm_level": "SOLID",
                "state_primitive_id": "STATE_CRYSTAL",
                "base_carrier_element": "SI",
                "trace_catalysts_pipe": "NE|AR",
                "harmonic_freq_hz": 128.0,
                "p_min_atm": 0.3,
                "p_max_atm": 1.2,
                "t_min_K": 60.0,
                "t_max_K": 90.0,
                "unlocked_exotic_primitives_pipe": "PHASE_SHIFT_PULSE",
                "habitat_geometry_hint": "HARMONIC_GROVE",
                "isolation_shield_score": 0.88,
                "recipe_hash": "hash_cs_001",
            }
        ],
    )

    # 3. nyx_sterile (STERILE_WORLD + header-only biome_chemistries.csv + unique solvent row)
    write_world_fixture(
        tmp_path,
        "nyx_sterile",
        world_viability="STERILE_WORLD",
        seed=3,
        gravity_g=1.6,
        biomes=[
            {
                "biome_id": "irradiated_basalt",
                "relief_archetype": "CRATER_FIELDS",
                "temperature_K": 510.0,
                "pressure_atm": 0.02,
                "energy_ceiling": 0.5,
                "viable_backbones": [],
            }
        ],
        unique_rows=[
            {
                "solvent_id": "SOL_NYX_01",
                "pocket_id": "PKT_NYX_WELL",
                "biome_id": "irradiated_basalt",
                "realm_level": "PLASMA",
                "state_primitive_id": "STATE_PLASMA",
                "base_carrier_element": "HE",
                "trace_catalysts_pipe": "FE",
                "harmonic_freq_hz": 880.0,
                "p_min_atm": 0.01,
                "p_max_atm": 0.5,
                "t_min_K": 480.0,                "t_max_K": 620.0,
                "unlocked_exotic_primitives_pipe": "ENTROPIC_SIPHON",
                "habitat_geometry_hint": "MAGNETIC_WELL",
                "isolation_shield_score": 0.97,
                "recipe_hash": "hash_nyx_001",
            }
        ],
    )

    # 4. thalassa_supercritical
    write_world_fixture(
        tmp_path,
        "thalassa_supercritical",
        world_viability="VIABLE_LIFE",
        seed=4,
        gravity_g=1.2,
        biomes=[
            {
                "biome_id": "abyssal_trench",
                "relief_archetype": "OCEAN_TRENCH",
                "temperature_K": 360.0,
                "pressure_atm": 18.0,
                "dominant_surface_fluid_density": 1150.0,
                "energy_ceiling": 1.05,
                "viable_backbones": [
                    make_backbone(1, "POLYPEPTIDE", "CO2_SUPERCRITICAL", 0.84),
                    make_backbone(2, "POLYPHOSPHAZENE", "H2O_LIQUID", 0.71),
                ],
            },
            {
                "biome_id": "sub_crust_caverns",
                "relief_archetype": "CAVERN_MATRIX",
                "temperature_K": 330.0,
                "pressure_atm": 8.0,
                "dominant_surface_fluid_density": 1.8,
                "energy_ceiling": 0.9,
                "viable_backbones": [make_backbone(1, "POLYPEPTIDE", "CO2_SUPERCRITICAL", 0.79)],
            },
        ],
        migration_deltas=[
            {
                "from_biome_id": "abyssal_trench",
                "to_biome_id": "sub_crust_caverns",
                "shared_solvent": True,
                "shared_polymer": True,
                "thermal_adaptation_gap_K": 30.0,
                "pressure_adaptation_ratio": 2.25,
                "chemical_barrier_difficulty": 0.35,
            }
        ],
    )

    # 5. aether_high_g
    write_world_fixture(
        tmp_path,
        "aether_high_g",
        world_viability="VIABLE_LIFE",
        seed=5,
        gravity_g=2.4,
        biomes=[
            {
                "biome_id": "dense_steppe",
                "relief_archetype": "PLATEAU",
                "temperature_K": 305.0,
                "pressure_atm": 3.2,
                "energy_ceiling": 1.1,
                "viable_backbones": [make_backbone(1, "POLYPEPTIDE", "NH3_H2O", 0.81)],
            },
            {
                "biome_id": "aerosol_ridges",
                "relief_archetype": "AERO_HIGHLAND",
                "temperature_K": 290.0,
                "pressure_atm": 2.4,
                "energy_ceiling": 0.95,
                "viable_backbones": [make_backbone(1, "POLYPEPTIDE", "NH3_H2O", 0.76)],
            },
        ],
        migration_deltas=[
            {
                "from_biome_id": "dense_steppe",
                "to_biome_id": "aerosol_ridges",
                "shared_solvent": True,
                "shared_polymer": True,
                "thermal_adaptation_gap_K": 15.0,
                "pressure_adaptation_ratio": 1.35,
                "chemical_barrier_difficulty": 0.3,
            }
        ],
    )

    # 6. kalypso_ammonia
    write_world_fixture(
        tmp_path,
        "kalypso_ammonia",
        world_viability="VIABLE_LIFE",
        seed=6,
        gravity_g=0.75,
        biomes=[
            {
                "biome_id": "ammonia_archipelago",
                "relief_archetype": "HYDRO_ARCHIPELAGO",
                "temperature_K": 215.0,
                "pressure_atm": 1.5,
                "dominant_surface_fluid_density": 720.0,
                "energy_ceiling": 0.92,
                "viable_backbones": [
                    make_backbone(1, "POLYESTER", "NH3_LIQUID", 0.86),
                    make_backbone(2, "POLYSACCHARIDE", "NH3_LIQUID", 0.69),
                ],
            }
        ],
    )

    return tmp_path
