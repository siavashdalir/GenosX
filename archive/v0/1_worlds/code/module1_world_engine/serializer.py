"""Deterministic JSON and CSV artifact serializer for Module 1."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from module1_world_engine.models import WorldOutputBundle

BIOMES_SUMMARY_COLUMNS = [
    "world_id",
    "biome_id",
    "relief_archetype",
    "lat_deg",
    "lon_deg",
    "elevation_m",
    "local_pressure_atm",
    "temp_night_min_K",
    "temp_day_peak_K",
    "day_length_hours",
    "mountain_shadow_factor",
    "dominant_cycle_mechanism",
    "cycle_frequency_hz_norm",
    "energy_ceiling",
    "stability_index",
    "viable_backbone_count",
]

BIOME_ADJACENCY_COLUMNS = [
    "world_id",
    "from_biome_id",
    "to_biome_id",
    "elevation_delta_m",
    "temp_delta_K",
    "pressure_delta_atm",
    "barrier_difficulty_norm",
    "migration_corridor_type",
]

UNIQUE_POCKETS_COLUMNS = [
    "world_id",
    "pocket_id",
    "biome_id",
    "realm_level_hint",
    "local_temp_K",
    "local_pressure_atm",
    "em_flux",
    "trace_elements_pipe",
    "habitat_geometry_hint",
    "isolation_shield_score",
]


def serialize_world_bundle(bundle: WorldOutputBundle, output_dir: str | Path) -> dict[str, Path]:
    """Write world_state.json, biomes_summary.csv, biome_adjacency.csv, and unique_pockets.csv."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    ws = bundle.world_state
    json_path = out / "world_state.json"
    with json_path.open("w", encoding="utf-8") as fh:
        json.dump(ws.to_dict(), fh, indent=2, sort_keys=False)
        fh.write("\n")

    summary_path = out / "biomes_summary.csv"
    with summary_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=BIOMES_SUMMARY_COLUMNS)
        writer.writeheader()
        for b in ws.biomes:
            writer.writerow(
                {
                    "world_id": ws.world_id,
                    "biome_id": b.biome_id,
                    "relief_archetype": b.relief_archetype,
                    "lat_deg": round(b.coordinates.lat_deg, 4),
                    "lon_deg": round(b.coordinates.lon_deg, 4),
                    "elevation_m": round(b.coordinates.elevation_m, 2),
                    "local_pressure_atm": round(b.microclimate.local_pressure_atm, 8),
                    "temp_night_min_K": round(b.microclimate.temp_night_min_K, 4),
                    "temp_day_peak_K": round(b.microclimate.temp_day_peak_K, 4),
                    "day_length_hours": round(b.microclimate.day_length_hours, 4),
                    "mountain_shadow_factor": round(b.microclimate.mountain_shadow_factor, 6),
                    "dominant_cycle_mechanism": b.cycle_driver.dominant_mechanism,
                    "cycle_frequency_hz_norm": round(b.cycle_driver.cycle_frequency_hz_norm, 6),
                    "energy_ceiling": round(b.cycle_driver.energy_ceiling, 6),
                    "stability_index": round(b.cycle_driver.stability_index, 6),
                    "viable_backbone_count": b.chemical_viability_precheck.viable_backbone_count,
                }
            )

    adjacency_path = out / "biome_adjacency.csv"
    with adjacency_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=BIOME_ADJACENCY_COLUMNS)
        writer.writeheader()
        for edge in bundle.adjacency_edges:
            writer.writerow(
                {
                    "world_id": edge.world_id,
                    "from_biome_id": edge.from_biome_id,
                    "to_biome_id": edge.to_biome_id,
                    "elevation_delta_m": edge.elevation_delta_m,
                    "temp_delta_K": edge.temp_delta_K,
                    "pressure_delta_atm": edge.pressure_delta_atm,
                    "barrier_difficulty_norm": edge.barrier_difficulty_norm,
                    "migration_corridor_type": edge.migration_corridor_type,
                }
            )

    pockets_path = out / "unique_pockets.csv"
    with pockets_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=UNIQUE_POCKETS_COLUMNS)
        writer.writeheader()
        for pocket in bundle.unique_pockets:
            writer.writerow(
                {
                    "world_id": pocket.world_id,
                    "pocket_id": pocket.pocket_id,
                    "biome_id": pocket.biome_id,
                    "realm_level_hint": pocket.realm_level_hint,
                    "local_temp_K": pocket.local_temp_K,
                    "local_pressure_atm": pocket.local_pressure_atm,
                    "em_flux": pocket.em_flux,
                    "trace_elements_pipe": pocket.trace_elements_pipe,
                    "habitat_geometry_hint": pocket.habitat_geometry_hint,
                    "isolation_shield_score": pocket.isolation_shield_score,
                }
            )

    return {
        "world_state.json": json_path,
        "biomes_summary.csv": summary_path,
        "biome_adjacency.csv": adjacency_path,
        "unique_pockets.csv": pockets_path,
    }
