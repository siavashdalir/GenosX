"""Legacy six-reference selection API; new generation should use build_environment_eligible_handoff.

This compatibility function is retained for historical reference tests only.
It is not part of ordinary production generation or EV-02.
"""
from __future__ import annotations

from pathlib import PurePosixPath
from typing import Any


CANONICAL_WORLD_IDS = (
    "boron_nitrogen",
    "cryogenic_silane",
    "earth_prime",
    "nyx_sterile",
    "siloxane_dense",
    "sulfur_chain",
)
_ELIGIBLE_STATUSES = {"VIABLE_LIFE", "NUDGED_VIABLE"}


def validate_canonical_system_map(canonical_map: Any) -> dict[str, dict[str, str]]:
    """Require a complete, unambiguous mapping for the six named scenarios."""
    if not isinstance(canonical_map, dict) or set(canonical_map) != set(CANONICAL_WORLD_IDS):
        raise ValueError(
            "canonical_system_map must contain exactly the six canonical world IDs: "
            + ", ".join(CANONICAL_WORLD_IDS)
        )
    validated: dict[str, dict[str, str]] = {}
    seen_pairs: set[tuple[str, str]] = set()
    for world_id in CANONICAL_WORLD_IDS:
        mapping = canonical_map[world_id]
        if not isinstance(mapping, dict):
            raise ValueError(f"canonical mapping for {world_id} must be an object")
        system_id = str(mapping.get("system_id", "")).strip()
        planet_id = str(mapping.get("planet_id", world_id)).strip()
        if not system_id or not planet_id:
            raise ValueError(f"canonical mapping for {world_id} needs system_id and planet_id")
        pair = (system_id, planet_id)
        if pair in seen_pairs:
            raise ValueError(f"duplicate canonical system/planet mapping: {pair}")
        seen_pairs.add(pair)
        validated[world_id] = {"system_id": system_id, "planet_id": planet_id}
    return validated


def _safe_relative_path(value: Any, field: str) -> str:
    path = PurePosixPath(str(value))
    if path.is_absolute() or not path.parts or any(part in {"..", ""} for part in path.parts):
        raise ValueError(f"{field} must be a safe path relative to the generation root")
    return path.as_posix()


def build_environment_eligible_handoff(
    generation_manifest: dict[str, Any],
    *,
    required_planet_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Select completed, environmentally eligible generated worlds without historical IDs."""
    required = None if required_planet_ids is None else list(required_planet_ids)
    if required is not None and (not required or len(required) != len(set(required))):
        raise ValueError("required_planet_ids must be non-empty and unique when supplied")
    selected = []
    seen_ids: set[str] = set()
    for system in generation_manifest.get("systems", []):
        system_id = str(system.get("system_id", ""))
        if not system_id:
            raise ValueError("generated system_id is missing")
        for planet in system.get("planets", []):
            planet_id = str(planet.get("planet_id", ""))
            if not planet_id or planet_id in seen_ids:
                raise ValueError(f"generated planet_id is missing or duplicated: {planet_id!r}")
            seen_ids.add(planet_id)
            if planet.get("status") != "completed":
                continue
            if str(planet.get("world_viability", "")) not in _ELIGIBLE_STATUSES:
                continue
            character_status = str(planet.get("world_character_design_bias_status", "not_required"))
            if character_status != "met":
                raise ValueError(
                    f"environmentally eligible planet {planet_id!r} does not satisfy the required present-day scenic/dangerous region gate (status={character_status!r})"
                )
            selected.append({
                "planet_id": planet_id,
                "system_id": system_id,
                "output": _safe_relative_path(planet["output"], "planet output"),
                "world_character": _safe_relative_path(
                    f"{str(planet['output']).rstrip('/')}/world_character.json", "world character"
                ),
                "world_viability": str(planet["world_viability"]),
                "world_character_design_bias_status": character_status,
                "life_presence": "NOT_ASSERTED",
                "planetary_history_archive": _safe_relative_path(
                    planet["planetary_history_archive"], "planetary history archive"
                ),
                "environment_handoff": _safe_relative_path(
                    planet["environment_handoff"], "environment handoff"
                ),
            })
    if required is not None:
        by_id = {item["planet_id"]: item for item in selected}
        missing = sorted(set(required) - set(by_id))
        if missing:
            raise ValueError(f"required generated planets are missing, incomplete or not environmentally eligible: {missing}")
        selected = [by_id[planet_id] for planet_id in required]
    return {
        "schema_version": "1.0",
        "handoff_type": "environment_eligible_generated_worlds",
        "historical_reference_dependency": False,
        "selected_world_count": len(selected),
        "system_count": len({item["system_id"] for item in selected}),
        "planet_count": len(selected),
        "systems": [
            {
                "system_id": system_id,
                "planet_count_selected": sum(item["system_id"] == system_id for item in selected),
                "planets": [item for item in selected if item["system_id"] == system_id],
            }
            for system_id in sorted({item["system_id"] for item in selected})
        ],
        "contract": {
            "selection_uses_generated_environmental_eligibility": True,
            "historical_world_ids_or_canonical_mappings_required": False,
            "life_presence_is_never_asserted_by_module1": True,
            "present_day_scenic_and_dangerous_region_gate_must_be_met": True,
            "provenance_and_environment_handoff_are_required": True,
        },
    }


def build_life_enabled_handoff(
    generation_manifest: dict[str, Any],
    *,
    required_world_ids: list[str],
) -> dict[str, Any]:
    """Select exactly the explicitly mapped, completed, environmentally eligible canonical worlds."""
    canonical_map = validate_canonical_system_map(generation_manifest.get("canonical_system_map"))
    required = list(required_world_ids)
    if not required or len(required) != len(set(required)):
        raise ValueError("required_world_ids must be non-empty and unique")
    unknown = sorted(set(required) - set(canonical_map))
    if unknown:
        raise ValueError(f"required_world_ids contain non-canonical IDs: {unknown}")

    systems = generation_manifest.get("systems", [])
    by_system = {str(system.get("system_id")): system for system in systems}
    selected = []
    for world_id in required:
        mapping = canonical_map[world_id]
        if not isinstance(mapping, dict):
            raise ValueError(f"canonical mapping for {world_id} must be an object")
        system_id = str(mapping.get("system_id", ""))
        planet_id = str(mapping.get("planet_id", world_id))
        if not system_id or not planet_id:
            raise ValueError(f"canonical mapping for {world_id} needs system_id and planet_id")
        system = by_system.get(system_id)
        if system is None or system.get("status") != "completed":
            raise ValueError(f"canonical system {system_id} is missing or incomplete")
        planets = [
            planet for planet in system.get("planets", [])
            if str(planet.get("planet_id")) == planet_id
        ]
        if len(planets) != 1:
            raise ValueError(f"canonical planet {planet_id} is missing or duplicated in {system_id}")
        planet = planets[0]
        if planet.get("status") != "completed":
            raise ValueError(f"canonical planet {planet_id} did not complete generation")
        viability = str(planet.get("world_viability", ""))
        if viability not in _ELIGIBLE_STATUSES:
            raise ValueError(f"canonical planet {planet_id} is not environmentally eligible")
        selected.append({
            "canonical_world_id": world_id,
            "planet_id": planet_id,
            "system_id": system_id,
            "output": _safe_relative_path(planet["output"], "planet output"),
            "world_viability": viability,
            "life_presence": "NOT_ASSERTED",
            "planetary_history_archive": _safe_relative_path(
                planet["planetary_history_archive"], "planetary history archive"
            ),
            "environment_handoff": _safe_relative_path(
                planet["environment_handoff"], "environment handoff"
            ),
        })

    return {
        "schema_version": "1.2",
        "handoff_type": "canonical_environment_eligible_worlds",
        "full_worlds_only": True,
        "canonical_world_registry_count": len(CANONICAL_WORLD_IDS),
        "selected_world_count": len(selected),
        "system_count": len({item["system_id"] for item in selected}),
        "planet_count": len(selected),
        "systems": [
            {
                "system_id": system_id,
                "planet_count_selected": sum(item["system_id"] == system_id for item in selected),
                "planets": [item for item in selected if item["system_id"] == system_id],
            }
            for system_id in sorted({item["system_id"] for item in selected})
        ],
        "contract": {
            "canonical_registry_contains_exactly_six_named_worlds": True,
            "selected_ids_must_be_subset_of_canonical_registry": True,
            "only_completed_environmentally_eligible_worlds_are_selected": True,
            "life_presence_is_never_asserted_by_module1": True,
            "downstream_should_load_world_artifacts_by_reference": True,
            "do_not_duplicate_spatial_or_climate_payloads": True,
            "provenance_and_environment_handoff_are_required": True,
            "full_history_is_archive_and_research_data_not_default_module_input": True,
            "environment_handoff_is_default_module_input": True,
        },
    }
