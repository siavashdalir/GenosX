"""Read-only Module 1 and Module 2 loader enforcing strict world_id-scoped composite joins."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from module3_evolution_engine.constants import REALM_LAYERS
from module3_evolution_engine.guards import ensure_finite, freeze_emergent_params
from module3_evolution_engine.models import (
    BiomeContext,
    MigrationChemistryDelta,
    PhysicalChemistryVector,
    RealmLayerSpec,
    UniqueSolventRow,
    ViableBackbone,
    WorldInputs,
)


def _read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in {path}")
    return data


def _read_csv_scoped(path: Path, world_id: str) -> list[dict[str, str]]:
    """Read CSV rows filtered strictly by world_id; gracefully handle header-only CSVs."""
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            return []
        rows: list[dict[str, str]] = []
        for row in reader:
            row_world = (row.get("world_id") or "").strip()
            if row_world and row_world != world_id:
                raise ValueError(
                    f"Cross-world join violation in {path}: expected world_id={world_id!r}, got {row_world!r}"
                )
            if row_world == world_id:
                rows.append(row)
        return rows


def _parse_pipe(value: str | None) -> tuple[str, ...]:
    if not value:
        return ()
    return tuple(part.strip() for part in value.split("|") if part.strip())


def _parse_physical_vector(raw: dict[str, Any]) -> PhysicalChemistryVector:
    return PhysicalChemistryVector(
        bond_flexibility=ensure_finite(raw.get("bond_flexibility", 0.5), "bond_flexibility", 0.5),
        structural_tensile=ensure_finite(raw.get("structural_tensile", 0.5), "structural_tensile", 0.5),
        metabolic_rate=ensure_finite(raw.get("metabolic_rate", 0.5), "metabolic_rate", 0.5),
        mass_density_g_cm3=ensure_finite(raw.get("mass_density_g_cm3", 1.0), "mass_density_g_cm3", 1.0),
        conductivity=ensure_finite(raw.get("conductivity", 0.3), "conductivity", 0.3),
        nerve_signal_velocity_m_s=ensure_finite(raw.get("nerve_signal_velocity_m_s", 20.0), "nerve_signal_velocity_m_s", 20.0),
        em_shielding_index=ensure_finite(raw.get("em_shielding_index", 0.2), "em_shielding_index", 0.2),
        em_sensing_index=ensure_finite(raw.get("em_sensing_index", 0.2), "em_sensing_index", 0.2),
        metabolic_drag_coeff=ensure_finite(raw.get("metabolic_drag_coeff", 0.15), "metabolic_drag_coeff", 0.15),
        joint_rigidity_index=ensure_finite(raw.get("joint_rigidity_index", 0.4), "joint_rigidity_index", 0.4),
        thermal_tolerance_min_K=ensure_finite(raw.get("thermal_tolerance_min_K", 260.0), "thermal_tolerance_min_K", 260.0),
        thermal_tolerance_max_K=ensure_finite(raw.get("thermal_tolerance_max_K", 320.0), "thermal_tolerance_max_K", 320.0),
        cohesion_mode=str(raw.get("cohesion_mode", "CELLULAR_MEMBRANE")),
    )


def _parse_backbone(raw: dict[str, Any]) -> ViableBackbone:
    vec_raw = raw.get("physical_chemistry_vector") or {}
    return ViableBackbone(
        rank=int(raw.get("rank", 1)),
        polymer_id=str(raw["polymer_id"]),
        solvent_id=str(raw["solvent_id"]),
        solvent_state_primitive_id=str(raw.get("solvent_state_primitive_id", "STATE_LIQUID")),
        phase_window=str(raw.get("phase_window", "LIQUID")),
        viability_score=ensure_finite(raw.get("viability_score", 0.5), "viability_score", 0.5),
        cycle_modulated_score=ensure_finite(raw.get("cycle_modulated_score", 0.5), "cycle_modulated_score", 0.5),
        physical_chemistry_vector=_parse_physical_vector(vec_raw),
        emergent_params=freeze_emergent_params(raw.get("emergent_params")),
    )


def load_world_inputs(
    world_id: str,
    module1_root: Path | str = Path("outputs/module1"),
    module2_root: Path | str = Path("outputs/module2"),
) -> WorldInputs:
    """Load read-only Module 1 and Module 2 world inputs joined strictly by world_id."""
    m1_dir = Path(module1_root) / world_id
    m2_dir = Path(module2_root) / world_id

    world_state = _read_json(m1_dir / "world_state.json")
    biomes_summary_rows = _read_csv_scoped(m1_dir / "biomes_summary.csv", world_id)

    world_realm_pair = _read_json(m2_dir / "world_realm_pair.json")
    if str(world_realm_pair.get("world_id", world_id)) != world_id:
        raise ValueError(
            f"world_realm_pair.json world_id mismatch: expected {world_id!r}, got {world_realm_pair.get('world_id')!r}"
        )

    biome_chem_csv_rows = _read_csv_scoped(m2_dir / "biome_chemistries.csv", world_id)
    unique_csv_rows = _read_csv_scoped(m2_dir / "unique_solvent_registry.csv", world_id)

    # Index Module 1 biomes from world_state.json and biomes_summary.csv on (world_id, biome_id)
    m1_summary_by_biome: dict[str, dict[str, str]] = {}
    for row in biomes_summary_rows:
        bid = (row.get("biome_id") or "").strip()
        if bid:
            m1_summary_by_biome[bid] = row

    m1_biomes_raw: dict[str, dict[str, Any]] = {}
    raw_biomes_obj = world_state.get("biomes")
    if isinstance(raw_biomes_obj, list):
        for item in raw_biomes_obj:
            if isinstance(item, dict) and item.get("biome_id"):
                m1_biomes_raw[str(item["biome_id"])] = item
    elif isinstance(raw_biomes_obj, dict):
        for bid, item in raw_biomes_obj.items():
            if isinstance(item, dict):
                m1_biomes_raw[str(bid)] = item

    # Index Module 2 CSV backbones as verification/supplement to world_realm_pair.json
    csv_backbones_by_biome: dict[str, list[ViableBackbone]] = {}
    for row in biome_chem_csv_rows:
        bid = (row.get("biome_id") or "").strip()
        if not bid:
            continue
        bb = ViableBackbone(
            rank=int(row["rank"]),
            polymer_id=row["polymer_id"].strip(),
            solvent_id=row["solvent_id"].strip(),
            solvent_state_primitive_id=row["solvent_state_primitive_id"].strip(),
            phase_window=row["phase_window"].strip(),
            viability_score=ensure_finite(row["viability_score"], "viability_score"),
            cycle_modulated_score=ensure_finite(row["cycle_modulated_score"], "cycle_modulated_score"),
            physical_chemistry_vector=_parse_physical_vector(row),
            emergent_params=freeze_emergent_params({}),
        )
        csv_backbones_by_biome.setdefault(bid, []).append(bb)

    m2_biomes_map: dict[str, dict[str, Any]] = {}
    for entry in world_realm_pair.get("biome_chemistries", []):
        if isinstance(entry, dict) and entry.get("biome_id"):
            m2_biomes_map[str(entry["biome_id"])] = entry

    all_biome_ids = sorted(
        set(m1_biomes_raw.keys())
        | set(m1_summary_by_biome.keys())
        | set(m2_biomes_map.keys())
        | set(csv_backbones_by_biome.keys())
    )

    biomes: dict[str, BiomeContext] = {}
    for bid in all_biome_ids:
        m1_b = m1_biomes_raw.get(bid, {})
        m1_csv = m1_summary_by_biome.get(bid, {})
        m2_b = m2_biomes_map.get(bid, {})

        micro = m1_b.get("microclimate") or {}
        cycle = m1_b.get("cycle_driver") or {}
        terrain = m1_b.get("terrain_physics") or {}

        raw_backbones = m2_b.get("viable_backbones", [])
        parsed_backbones: list[ViableBackbone] = [_parse_backbone(b) for b in raw_backbones]

        # Preserve all ranked backbones; supplement from biome_chemistries.csv without collapsing ranks
        existing_keys = {(b.rank, b.polymer_id, b.solvent_id) for b in parsed_backbones}
        for csv_bb in csv_backbones_by_biome.get(bid, []):
            key = (csv_bb.rank, csv_bb.polymer_id, csv_bb.solvent_id)
            if key not in existing_keys:
                parsed_backbones.append(csv_bb)
                existing_keys.add(key)
        parsed_backbones.sort(key=lambda b: b.rank)

        temp_k = ensure_finite(
            micro.get("temperature_K", micro.get("mean_temp_K", m1_csv.get("temperature_K", 288.0))),
            "temperature_K",
            288.0,
        )
        pressure_atm = ensure_finite(
            micro.get("pressure_atm", m1_csv.get("pressure_atm", 1.0)),
            "pressure_atm",
            1.0,
        )

        biomes[bid] = BiomeContext(
            world_id=world_id,
            biome_id=bid,
            relief_archetype=str(m1_b.get("relief_archetype", m1_csv.get("relief_archetype", "PLAINS"))),
            temperature_K=temp_k,
            pressure_atm=pressure_atm,
            cycle_frequency_hz_norm=ensure_finite(
                cycle.get("cycle_frequency_hz_norm", m1_csv.get("cycle_frequency_hz_norm", 0.5)),
                "cycle_frequency_hz_norm",
                0.5,
            ),
            energy_ceiling=ensure_finite(
                cycle.get("energy_ceiling", m1_csv.get("energy_ceiling", 1.0)),
                "energy_ceiling",
                1.0,
            ),
            stability_index=ensure_finite(
                cycle.get("stability_index", m1_csv.get("stability_index", 0.7)),
                "stability_index",
                0.7,
            ),
            erosion_rate=ensure_finite(
                terrain.get("erosion_rate", m1_csv.get("erosion_rate", 0.2)),
                "erosion_rate",
                0.2,
            ),
            wind_shear=ensure_finite(
                terrain.get("wind_shear", m1_csv.get("wind_shear", 0.2)),
                "wind_shear",
                0.2,
            ),
            dominant_surface_fluid_density=ensure_finite(
                terrain.get(
                    "dominant_surface_fluid_density",
                    m1_csv.get("dominant_surface_fluid_density", 1.2),
                ),
                "dominant_surface_fluid_density",
                1.2,
            ),
            viable_backbones=tuple(parsed_backbones),
            emergent_params=freeze_emergent_params(m2_b.get("emergent_params")),
        )

    deltas: list[MigrationChemistryDelta] = []
    for d in world_realm_pair.get("migration_chemistry_deltas", []):
        deltas.append(
            MigrationChemistryDelta(
                from_biome_id=str(d["from_biome_id"]),
                to_biome_id=str(d["to_biome_id"]),
                shared_solvent=bool(d.get("shared_solvent", False)),
                shared_polymer=bool(d.get("shared_polymer", False)),
                thermal_adaptation_gap_K=ensure_finite(
                    d.get("thermal_adaptation_gap_K", 30.0), "thermal_adaptation_gap_K", 30.0
                ),
                pressure_adaptation_ratio=ensure_finite(
                    d.get("pressure_adaptation_ratio", 1.0), "pressure_adaptation_ratio", 1.0
                ),
                chemical_barrier_difficulty=ensure_finite(
                    d.get("chemical_barrier_difficulty", 0.5), "chemical_barrier_difficulty", 0.5
                ),
            )
        )

    raw_realms = world_realm_pair.get("realm_layers", {})
    realm_layers: dict[str, RealmLayerSpec] = {}
    for layer_name in REALM_LAYERS:
        layer_data = raw_realms.get(layer_name, {})
        realm_layers[layer_name] = RealmLayerSpec(
            realm_level=layer_name,
            cohesion_mode=str(layer_data.get("cohesion_mode", f"{layer_name}_COHESION")),
            coupling_to_physical=ensure_finite(
                layer_data.get("coupling_to_physical", 0.02), "coupling_to_physical", 0.02
            ),
            cross_level_bleed=ensure_finite(
                layer_data.get("cross_level_bleed", 0.05), "cross_level_bleed", 0.05
            ),
            energy_leak_budget=ensure_finite(
                layer_data.get("energy_leak_budget", 0.25), "energy_leak_budget", 0.25
            ),
            available_state_primitives=tuple(str(x) for x in layer_data.get("available_state_primitives", ())),
            allowed_exotic_primitive_ids=tuple(str(x) for x in layer_data.get("allowed_exotic_primitive_ids", ())),
            common_pools=tuple(str(x) for x in layer_data.get("common_pools", (f"POOL_{layer_name}",))),
        )

    unique_solvents: list[UniqueSolventRow] = []
    for row in unique_csv_rows:
        unique_solvents.append(
            UniqueSolventRow(
                world_id=world_id,
                solvent_id=row["solvent_id"].strip(),
                pocket_id=row["pocket_id"].strip(),
                biome_id=row["biome_id"].strip(),
                realm_level=row["realm_level"].strip(),
                state_primitive_id=row["state_primitive_id"].strip(),
                base_carrier_element=row["base_carrier_element"].strip(),
                trace_catalysts=_parse_pipe(row.get("trace_catalysts_pipe")),
                harmonic_freq_hz=ensure_finite(row["harmonic_freq_hz"], "harmonic_freq_hz", 1.0),
                p_min_atm=ensure_finite(row["p_min_atm"], "p_min_atm", 0.1),
                p_max_atm=ensure_finite(row["p_max_atm"], "p_max_atm", 10.0),
                t_min_K=ensure_finite(row["t_min_K"], "t_min_K", 100.0),
                t_max_K=ensure_finite(row["t_max_K"], "t_max_K", 500.0),
                unlocked_exotic_primitives=_parse_pipe(row.get("unlocked_exotic_primitives_pipe")),
                habitat_geometry_hint=row["habitat_geometry_hint"].strip(),
                isolation_shield_score=ensure_finite(row["isolation_shield_score"], "isolation_shield_score", 0.9),
                recipe_hash=row["recipe_hash"].strip(),
            )
        )

    planetary = world_state.get("planetary_globals") or {}
    return WorldInputs(
        world_id=world_id,
        seed=int(world_realm_pair.get("seed", 42)),
        world_viability=str(world_realm_pair.get("world_viability", "VIABLE_LIFE")),
        gravity_g=ensure_finite(planetary.get("gravity_g", 1.0), "gravity_g", 1.0),
        biomes=biomes,
        migration_deltas=tuple(deltas),
        realm_layers=realm_layers,
        unique_solvents=tuple(unique_solvents),
        root_emergent_params=freeze_emergent_params(world_realm_pair.get("emergent_params")),
    )
