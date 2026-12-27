"""Create separate minimal handoff records for life-enabled worlds."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def build_life_enabled_handoff(
    generation_manifest: dict[str, Any],
    *,
    required_world_ids: list[str],
) -> dict[str, Any]:
    """Extract only canonical life-enabled systems and per-planet downstream refs.

    This expects full world generation to have completed for the selected
    systems. It does not copy spatial grids, climate arrays or large world
    artifacts into the compact handoff.
    """
    selected = []
    for system in generation_manifest.get("systems", []):
        planets = []
        for planet in system.get("planets", []):
            if planet.get("planet_id") in required_world_ids:
                planets.append({
                    "planet_id": planet["planet_id"],
                    "output": planet["output"],
                    "world_viability": planet.get("world_viability"),
                    "planetary_history_archive": str(
                        Path(planet["output"]) / "planetary_evolution.json"
                    ),
                    "environment_handoff": str(
                        Path(planet["output"]) / "module1_environment_handoff.json"
                    ),
                })
        if planets:
            selected.append({
                "system_id": system["system_id"],
                "system_output": system["output"],
                "planet_count_selected": len(planets),
                "planets": planets,
            })
    found = {p["planet_id"] for s in selected for p in s["planets"]}
    missing = sorted(set(required_world_ids) - found)
    if missing:
        raise ValueError(f"Required life-enabled worlds missing from manifest: {missing}")
    return {
        "schema_version": "1.0",
        "handoff_type": "canonical_life_enabled_worlds",
        "full_worlds_only": True,
        "system_count": len(selected),
        "planet_count": len(required_world_ids),
        "systems": selected,
        "contract": {
            "downstream_should_load_world_artifacts_by_reference": True,
            "do_not_duplicate_spatial_or_climate_payloads": True,
            "provenance_and_environment_handoff_are_required": True,
            "full_history_is_archive_and_research_data_not_default_module_input": True,
            "environment_handoff_is_default_module_input": True,
        },
    }
