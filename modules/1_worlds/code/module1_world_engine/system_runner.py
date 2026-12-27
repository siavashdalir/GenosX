"""Audited system-level orchestration over Module 0 and planetary solvers."""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

from module0_registry import Module0Registry
from ._shared import _hash_file, WorldGenerationConfig
from .ensemble_audit import audit_system
from .life_enabled_handoff import validate_canonical_system_map
from .planet_config_builder import build_planet_config, select_earth_familiar_planet
from .planetary import _physics
from .planetary_history import build_planetary_history, build_downstream_environment_handoff
from .seeds import derive_seed
from .system_generation import generate_system_population
from .worldgen import generate_world


def _validate_canonical_map_targets(canonical_map: dict[str, dict[str, str]], systems: list[Any]) -> None:
    """Resolve every canonical pair against the generated population before world work starts."""
    by_system = {str(system.system_id): system for system in systems}
    for world_id, mapping in canonical_map.items():
        system_id = mapping["system_id"]
        planet_id = mapping["planet_id"]
        system = by_system.get(system_id)
        if system is None:
            raise ValueError(
                f"canonical mapping for {world_id} references system {system_id!r} "
                "which is absent from the generated population"
            )
        matches = [planet for planet in system.planets if str(planet.planet_id) == planet_id]
        if len(matches) != 1:
            raise ValueError(
                f"canonical mapping for {world_id} references planet {planet_id!r} "
                f"which is missing or duplicated in generated system {system_id!r}"
            )



def _generate_world_with_design_bias(
    config: dict[str, Any],
    output_dir: Path,
    *,
    snapshot: Any,
    module0_data_dir: str | Path,
    module0_archive_path: str | Path | None,
    world_biases: dict[str, Any],
    is_earth_target: bool,
    earth_target: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Conditionally sample world state until required present-day design gates pass."""
    policy = dict(world_biases.get("present_day_scenic_and_dangerous_regions", {}))
    max_attempts = int(policy.get("max_attempts", 4)) if policy.get("enabled", False) else 1
    if is_earth_target:
        max_attempts = max(max_attempts, int(earth_target.get("world_state_max_attempts", 4)))
    if max_attempts < 1 or max_attempts > 32:
        raise ValueError("world-design sampling max_attempts must be between 1 and 32")
    base_seed = int(config["seed"])
    attempts: list[dict[str, Any]] = []
    best: tuple[tuple[float, ...], Path, dict[str, Any], dict[str, Any], bool] | None = None
    for attempt_index in range(max_attempts):
        attempt_cfg = dict(config)
        world_design_seed = base_seed if attempt_index == 0 else derive_seed(
            base_seed, "present_day_world_design", attempt_index
        )
        attempt_cfg["seed"] = base_seed
        attempt_cfg["world_design_seed"] = world_design_seed
        attempt_cfg["provenance"] = dict(config.get("provenance", {}))
        attempt_cfg["provenance"]["world_character_sampling"] = {
            "base_seed": base_seed,
            "world_design_seed": world_design_seed,
            "attempt_index": attempt_index,
            "max_attempts": max_attempts,
            "policy": "deterministic_conditional_world_state_sampling",
        }
        attempt_dir = output_dir.parent / f".{output_dir.name}.world_attempt_{attempt_index:02d}"
        shutil.rmtree(attempt_dir, ignore_errors=True)
        try:
            result = generate_world(
                attempt_cfg, attempt_dir, snapshot=snapshot,
                module0_data_dir=module0_data_dir,
                module0_archive_path=module0_archive_path,
            )
        except Exception:
            shutil.rmtree(attempt_dir, ignore_errors=True)
            for prior_index in range(attempt_index):
                shutil.rmtree(
                    output_dir.parent / f".{output_dir.name}.world_attempt_{prior_index:02d}",
                    ignore_errors=True,
                )
            raise
        world_state = result["world_state"]
        character = world_state.get("world_character", {})
        eligible = result.get("world_viability") in {"VIABLE_LIFE", "NUDGED_VIABLE"}
        character_met = (not eligible) or character.get("design_bias_status") == "met"
        water_depths = [
            float(biome.get("solvent_depth_ratio", 0.0))
            for biome in world_state.get("biomes", [])
            if biome.get("vertical_layer") == "SURFACE" and biome.get("solvent_id") == "H2O"
        ]
        water_depth_ratio = max(water_depths, default=0.0)
        target_met = (not is_earth_target) or (
            eligible and water_depth_ratio >= float(earth_target.get("minimum_water_depth_ratio", 0.10))
        )
        fully_met = character_met and target_met
        scenic_score = max(
            (float(region.get("scenic_score", 0.0)) for region in character.get("beautiful_regions", [])),
            default=0.0,
        )
        hazard_score = max(
            (float(region.get("hazard_score", 0.0)) for region in character.get("terrifying_regions", [])),
            default=0.0,
        )
        quality = (float(eligible), float(target_met), float(character_met), scenic_score + hazard_score + water_depth_ratio)
        attempts.append({
            "attempt_index": attempt_index,
            "world_design_seed": world_design_seed,
            "environmentally_eligible": eligible,
            "world_character_status": character.get("design_bias_status", "not_required"),
            "earth_familiar_target_met": target_met,
            "water_depth_ratio": water_depth_ratio,
            "scenic_score": scenic_score,
            "hazard_score": hazard_score,
            "selected": False,
        })
        if best is None or quality > best[0]:
            best = (quality, attempt_dir, attempt_cfg, result, fully_met)
        if fully_met:
            best = (quality, attempt_dir, attempt_cfg, result, True)
            break

    if best is None:
        raise RuntimeError("world-design conditional sampling produced no attempt")
    _, chosen_dir, chosen_cfg, chosen_result, fully_met = best
    if output_dir.exists():
        shutil.rmtree(output_dir)
    chosen_dir.replace(output_dir)
    for attempt_index in range(max_attempts):
        stale_attempt_dir = output_dir.parent / f".{output_dir.name}.world_attempt_{attempt_index:02d}"
        if stale_attempt_dir.exists():
            shutil.rmtree(stale_attempt_dir, ignore_errors=True)
    chosen_cfg["provenance"]["world_character_sampling"] = {
        "base_seed": base_seed,
        "selected_attempt_index": next(
            (row["attempt_index"] for row in attempts if row["world_design_seed"] == chosen_cfg["world_design_seed"]),
            0,
        ),
        "attempt_count": len(attempts),
        "max_attempts": max_attempts,
        "status": "met" if fully_met else "unmet",
        "attempts": attempts,
    }
    for row in attempts:
        row["selected"] = row["world_design_seed"] == chosen_cfg["world_design_seed"]
    chosen_result["output_dir"] = output_dir
    return chosen_cfg, chosen_result, chosen_cfg["provenance"]["world_character_sampling"]

def generate_systems(
    settings: dict[str, Any], output_root: str | Path, *,
    module0_data_dir: str | Path, module0_archive_path: str | Path | None = None,
    snapshot: Any | None = None,
) -> dict[str, Any]:
    """Generate systems with enforced formation audits and per-planet outcomes.

    A resolution-capped or failed formation audit is recorded and blocks world
    generation for that system. A planet-level exception is recorded without
    falsely marking the complete batch successful. Output references are
    relative to the generation root so the result can be moved as one package.
    """
    if settings.get("world_template"):
        raise ValueError(
            "Population generation does not accept world_template. "
            "Generate a named scenario explicitly with generate_world instead."
        )
    root_seed = int(settings.get("seed", 42))
    requested_count = settings.get("systems", 1)
    if isinstance(requested_count, bool) or not isinstance(requested_count, int) or requested_count < 1:
        raise ValueError("settings.systems must be a positive integer")
    count = requested_count
    canonical_mode = settings.get("canonical_mode", False)
    if not isinstance(canonical_mode, bool):
        raise ValueError("settings.canonical_mode must be a boolean")
    if canonical_mode and "canonical_system_map" not in settings:
        raise ValueError(
            "canonical_mode requires an explicit canonical_system_map containing exactly "
            "the six canonical world IDs"
        )
    canonical_map = (
        validate_canonical_system_map(settings["canonical_system_map"])
        if "canonical_system_map" in settings else None
    )
    snapshot = snapshot or Module0Registry.require_live_snapshot(module0_data_dir)
    formation_settings = dict(settings.get("formation", {}))
    world_biases = dict(settings.get("world_generation_biases", {}))
    earth_target = dict(world_biases.get("earth_familiar_world", {}))
    if earth_target.get("enabled", False):
        population_settings = dict(formation_settings.get("population", {}))
        population_settings["earth_familiar_target"] = earth_target
        formation_settings["population"] = population_settings
    systems = generate_system_population(
        count=count, root_seed=root_seed,
        settings=formation_settings,
    )
    earth_selection = select_earth_familiar_planet(systems, earth_target) if earth_target.get("enabled", False) else None
    if canonical_map is not None:
        _validate_canonical_map_targets(canonical_map, systems)
    out = Path(output_root).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []
    earth_target_world_status = "unmet" if earth_target.get("enabled", False) else "disabled"
    earth_target_world_reason = "no candidate satisfied the configured stellar/planetary envelope" if earth_target.get("enabled", False) else None
    earth_target_water_depth_ratio = 0.0
    earth_target_profile_completeness: dict[str, Any] = {}

    for system in systems:
        system_dir = out / system.system_id
        system_dir.mkdir(parents=True, exist_ok=True)
        try:
            audit = audit_system(system)
            audit["status"] = "passed" if audit["embryo_mass_ledger_complete"] else "incomplete"
        except Exception as exc:
            audit = {
                "system_id": system.system_id,
                "status": "failed",
                "embryo_mass_ledger_complete": False,
                "resolution_cap_reported": False,
                "error_type": type(exc).__name__,
                "error": str(exc),
            }
        planet_results: list[dict[str, Any]] = []
        if not audit["embryo_mass_ledger_complete"]:
            system_status = "failed_formation_audit"
        else:
            for planet in system.planets:
                planet_dir = system_dir / planet.planet_id
                try:
                    is_earth_target = bool(
                        earth_selection
                        and earth_selection.get("status") == "selected"
                        and earth_selection.get("system_id") == str(system.system_id)
                        and earth_selection.get("planet_id") == str(planet.planet_id)
                    )
                    cfg = build_planet_config(
                        planet=planet,
                        system=system,
                        root_seed=root_seed,
                        server_id=str(settings.get("server_id", "genosx")),
                        snapshot=snapshot,
                        world_profile="earth_familiar" if is_earth_target else None,
                    )
                    cfg["world_generation_biases"] = world_biases
                    cfg["provenance"]["world_generation_biases"] = world_biases
                    cfg["provenance"]["world_generation_profile"] = "earth_familiar_bulk_environment" if is_earth_target else "unbiased"
                    if is_earth_target:
                        earth_target_profile_completeness = cfg.get("world_generation_profile_completeness", {})
                    cfg["provenance"]["earth_familiar_candidate_assessment"] = earth_selection if is_earth_target else None
                    cfg, result, world_character_sampling = _generate_world_with_design_bias(
                        cfg, planet_dir, snapshot=snapshot,
                        module0_data_dir=module0_data_dir,
                        module0_archive_path=module0_archive_path,
                        world_biases=world_biases,
                        is_earth_target=is_earth_target,
                        earth_target=earth_target,
                    )
                    physics = _physics(WorldGenerationConfig.from_dict(cfg))
                    history = build_planetary_history(
                        config=cfg, physics=physics, snapshot=snapshot,
                        seed=derive_seed(int(cfg["seed"]), "history"),
                        output_path=planet_dir / "planetary_evolution.json",
                    )
                    module_manifest_path = planet_dir / "module1_manifest.json"
                    module_manifest = json.loads(module_manifest_path.read_text(encoding="utf-8"))
                    cfg["world_character"] = result["world_state"].get("world_character", {})
                    if is_earth_target:
                        eligible_world = result["world_viability"] in {"VIABLE_LIFE", "NUDGED_VIABLE"}
                        water_depth_ratios = [
                            float(biome.get("solvent_depth_ratio", 0.0))
                            for biome in result["world_state"].get("biomes", [])
                            if biome.get("vertical_layer") == "SURFACE" and biome.get("solvent_id") == "H2O"
                        ]
                        earth_target_water_depth_ratio = max(water_depth_ratios, default=0.0)
                        has_stable_water = earth_target_water_depth_ratio >= float(earth_target.get("minimum_water_depth_ratio", 0.10))
                        if eligible_world and has_stable_water:
                            earth_target_world_status = "bulk_environmental_match"
                            earth_target_world_reason = None
                        elif not eligible_world:
                            earth_target_world_status = "unmet"
                            earth_target_world_reason = "target world did not pass the Module 1 abiotic environmental-eligibility gate"
                        elif not water_depth_ratios:
                            earth_target_world_status = "unmet"
                            earth_target_world_reason = "H2O was not selected as a stable surface solvent from the live Module 0 inventory"
                        else:
                            earth_target_world_status = "unmet"
                            earth_target_world_reason = "surface H2O depth/coverage proxy did not meet the minimum water target"
                    handoff = build_downstream_environment_handoff(
                        config=cfg, physics=physics, history=history,
                        output_path=planet_dir / "module1_environment_handoff.json",
                    )
                    module_manifest.setdefault("artifacts", {})["world_character.json"] = {
                        "sha256": _hash_file(planet_dir / "world_character.json"),
                        "schema_version": "1.0",
                        "role": "present_day_scenic_and_dangerous_region_inventory",
                        "downstream_default": True,
                    }
                    module_manifest.setdefault("artifacts", {})["planetary_evolution.json"] = {
                        "sha256": _hash_file(planet_dir / "planetary_evolution.json"),
                        "schema_version": history["schema_version"],
                        "role": "complete_planetary_history_archive",
                        "downstream_default": False,
                    }
                    module_manifest.setdefault("artifacts", {})["module1_environment_handoff.json"] = {
                        "sha256": _hash_file(planet_dir / "module1_environment_handoff.json"),
                        "schema_version": handoff["schema_version"],
                        "role": "compact_downstream_environment_contract",
                        "downstream_default": True,
                    }
                    module_manifest["planetary_history"] = {
                        "model": history["model"],
                        "root_subseed": history["root_subseed"],
                        "planet_age_myr": history["planet_age_myr"],
                        "module0_schema_versions": history["module0_schema_versions"],
                        "authoritative_for_downstream": True,
                    }
                    module_manifest["configuration_provenance"] = cfg["provenance"]
                    temp_manifest = module_manifest_path.with_suffix(".json.tmp")
                    temp_manifest.write_text(
                        json.dumps(module_manifest, indent=2, allow_nan=False) + "\n",
                        encoding="utf-8",
                    )
                    temp_manifest.replace(module_manifest_path)
                    planet_results.append({
                        "planet_id": planet.planet_id,
                        "status": "completed",
                        "output": planet_dir.relative_to(out).as_posix(),
                        "world_viability": result["world_viability"],
                        "life_presence": "NOT_ASSERTED",
                        "world_generation_profile": "earth_familiar" if is_earth_target else "unbiased",
                        "earth_familiarity_score": earth_selection.get("score") if is_earth_target and earth_selection else None,
                        "earth_familiar_target_status": earth_target_world_status if is_earth_target else "not_target",
                        "earth_familiar_water_depth_ratio": earth_target_water_depth_ratio if is_earth_target else None,
                        "biosphere_design_bias": cfg.get("biosphere_design_bias"),
                        "world_character_design_bias_status": result["world_state"].get("world_character", {}).get("design_bias_status", "not_required"),
                        "world_character_sampling": world_character_sampling,
                        "thermal_state_count": len(history["thermal_states"]),
                        "impact_record_count": len(history["impact_events"]),
                        "environment_epoch_count": len(handoff["geological_epochs"]),
                        "planetary_history_archive": (planet_dir / "planetary_evolution.json").relative_to(out).as_posix(),
                        "environment_handoff": (planet_dir / "module1_environment_handoff.json").relative_to(out).as_posix(),
                    })
                except Exception as exc:
                    planet_results.append({
                        "planet_id": planet.planet_id,
                        "status": "failed",
                        "output": planet_dir.relative_to(out).as_posix(),
                        "error_type": type(exc).__name__,
                        "error": str(exc),
                    })
            system_status = (
                "completed" if all(item["status"] == "completed" for item in planet_results)
                else ("completed_with_errors" if any(item["status"] == "completed" for item in planet_results)
                      else "failed")
            )
        system_payload = system.to_dict()
        system_payload["formation_audit"] = audit
        system_payload["planet_outputs"] = planet_results
        system_payload["generation_status"] = system_status
        (system_dir / "system.json").write_text(
            json.dumps(system_payload, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        results.append({
            "system_id": system.system_id,
            "status": system_status,
            "formation_audit": audit,
            "requested_planet_count": len(system.planets),
            "planet_count": sum(item["status"] == "completed" for item in planet_results),
            "output": system_dir.relative_to(out).as_posix(),
            "planets": planet_results,
        })

    config_hash = hashlib.sha256(
        json.dumps(settings, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    generated_planets = sum(item["planet_count"] for item in results)
    requested_planets = sum(item["requested_planet_count"] for item in results)
    failed_planets = sum(
        planet["status"] == "failed"
        for system in results for planet in system["planets"]
    )
    failed_systems = sum(item["status"] in {"failed", "failed_formation_audit"} for item in results)
    earth_target_unmet = bool(earth_target.get("enabled", False) and (
        not earth_selection or earth_selection.get("status") != "selected"
        or earth_target_world_status != "achieved"
    ))
    character_bias_unmet_count = sum(
        planet.get("world_character_design_bias_status") == "unmet"
        for system in results for planet in system["planets"]
    )
    manifest_status = "completed" if all(item["status"] == "completed" for item in results) and not earth_target_unmet and character_bias_unmet_count == 0 else "completed_with_errors"
    manifest = {
        "schema_version": "1.2",
        "root_seed": root_seed,
        "system_count": count,
        "completed_system_count": sum(item["status"] == "completed" for item in results),
        "total_planet_count": generated_planets,
        "requested_planet_count": requested_planets,
        "failed_system_count": failed_systems,
        "failed_planet_count": failed_planets,
        "configuration_sha256": config_hash,
        "module0_schema_versions": {
            "0A": snapshot.s0a.schema_version, "0B": snapshot.s0b.schema_version,
            "0C": snapshot.s0c.schema_version, "0D": snapshot.s0d.schema_version,
            "0E": snapshot.s0e.schema_version, "0F": snapshot.s0f.schema_version,
        },
        "formation_model": "reduced_order_disk_growth_v2",
        "planet_count_semantics": "emergent_after_disk_growth_and_merger_screen",
        "path_reference_root": ".",
        "world_generation_biases": world_biases,
        "earth_familiar_target": earth_selection or {"status": "disabled"},
        "earth_familiar_target_status": earth_target_world_status,
        "earth_familiar_target_reason": earth_target_world_reason,
        "earth_familiar_water_depth_ratio": earth_target_water_depth_ratio,
        "earth_familiar_profile_completeness": earth_target_profile_completeness,
        "ev_readiness": {
            "EV-02A": "implementation_under_validation",
            "EV-02B": "not_passed_spatial_geological_temporal_3d_readiness",
            "full_EV-02_production": "blocked_until_EV-02A_and_EV-02B_pass_and_explicit_authorization",
        },
        "earth_familiar_target_unmet": earth_target_unmet,
        "world_character_design_bias_unmet_count": character_bias_unmet_count,
        "canonical_system_map": canonical_map or {},
        "systems": results,
        "status": manifest_status,
    }
    (out / "generation_manifest.json").write_text(
        json.dumps(manifest, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return manifest
