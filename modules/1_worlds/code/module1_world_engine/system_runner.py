"""Module 1 system-level orchestration over Module 0 and planetary solvers."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from module0_registry import Module0Registry
from .planetary import _physics
from ._shared import _hash_file
from .planetary_history import build_planetary_history
from .seeds import derive_seed
from .system_generation import generate_system_population
from .worldgen import generate_world


def generate_systems(
    settings: dict[str, Any], output_root: str | Path, *,
    module0_data_dir: str | Path, module0_archive_path: str | Path | None = None,
    snapshot: Any | None = None,
) -> dict[str, Any]:
    """Generate N star systems and run Module 1 for each formed planet.

    settings.world_template points to a validated Module 1 planet config.
    System formation is deterministic reduced-order population synthesis;
    each generated planet is then passed through the existing strict world
    generator and the thermal/impact planetary-history pipeline.
    """
    root_seed = int(settings.get("seed", 42))
    count = int(settings.get("systems", 1))
    template_path = Path(settings["world_template"])
    template = json.loads(template_path.read_text(encoding="utf-8"))
    snapshot = snapshot or Module0Registry.require_live_snapshot(module0_data_dir)
    systems = generate_system_population(
        count=count, root_seed=root_seed,
        settings=settings.get("formation", {}),
    )
    out = Path(output_root)
    out.mkdir(parents=True, exist_ok=True)
    results = []
    from ._shared import WorldGenerationConfig
    for system in systems:
        system_dir = out / system.system_id
        system_dir.mkdir(parents=True, exist_ok=True)
        planet_results = []
        for planet in system.planets:
            cfg = json.loads(json.dumps(template))
            cfg["server_id"] = str(settings.get("server_id", "genosx"))
            cfg["world_id"] = planet.planet_id
            cfg["root_seed"] = derive_seed(root_seed, system.system_id, planet.planet_id)
            cfg["host_star_age_myr"] = system.star["age_myr"]
            cfg["planet_age_myr"] = system.star["age_myr"]
            cfg.setdefault("star", {}).update({
                "mass_solar": system.star["mass_solar"],
                "luminosity_solar": system.star["luminosity_solar"],
            })
            cfg.setdefault("planet", {}).update({
                "mass_earth": planet.mass_earth,
                "radius_earth": planet.radius_earth,
                "orbital_au": planet.orbital_au,
                "atm_pressure_atm": planet.atm_pressure_atm,
                "core_heat_index": planet.core_heat_index,
            })
            cfg["formation"] = {
                "system_id": system.system_id,
                "formation_model": system.model,
                "formation_mass_fraction": planet.formation_mass_fraction,
                "formation_stage": planet.formation_stage,
            }
            planet_dir = system_dir / planet.planet_id
            result = generate_world(
                cfg, planet_dir, snapshot=snapshot,
                module0_data_dir=module0_data_dir,
                module0_archive_path=module0_archive_path,
            )
            physics = _physics(WorldGenerationConfig.from_dict(cfg))
            history = build_planetary_history(
                config=cfg, physics=physics, snapshot=snapshot,
                seed=derive_seed(root_seed, system.system_id, planet.planet_id, "history"),
                output_path=planet_dir / "planetary_evolution.json",
            )
            module_manifest_path = planet_dir / "module1_manifest.json"
            module_manifest = json.loads(module_manifest_path.read_text(encoding="utf-8"))
            module_manifest.setdefault("artifacts", {})["planetary_evolution.json"] = {
                "sha256": _hash_file(planet_dir / "planetary_evolution.json"),
                "schema_version": history["schema_version"],
            }
            module_manifest["planetary_history"] = {
                "model": history["model"],
                "root_subseed": history["root_subseed"],
                "module0_schema_versions": history["module0_schema_versions"],
            }
            temp_manifest = module_manifest_path.with_suffix(".json.tmp")
            temp_manifest.write_text(
                json.dumps(module_manifest, indent=2, allow_nan=False) + "\\n",
                encoding="utf-8",
            )
            temp_manifest.replace(module_manifest_path)
            planet_results.append({
                "planet_id": planet.planet_id,
                "output": str(planet_dir),
                "world_viability": result["world_viability"],
                "thermal_state_count": len(history["thermal_states"]),
                "impact_record_count": len(history["impact_events"]),
            })
        system_payload = system.to_dict()
        system_payload["planet_outputs"] = planet_results
        system_file = system_dir / "system.json"
        system_file.write_text(json.dumps(system_payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        results.append({"system_id": system.system_id, "planet_count": len(planet_results),
                        "output": str(system_dir), "planets": planet_results})
    config_hash = hashlib.sha256(json.dumps(settings, sort_keys=True).encode()).hexdigest()
    manifest = {
        "schema_version": "1.0", "root_seed": root_seed, "system_count": count,
        "configuration_sha256": config_hash,
        "module0_schema_versions": {
            "0A": snapshot.s0a.schema_version, "0B": snapshot.s0b.schema_version,
            "0C": snapshot.s0c.schema_version, "0D": snapshot.s0d.schema_version,
            "0E": snapshot.s0e.schema_version, "0F": snapshot.s0f.schema_version,
        },
        "formation_model": "reduced_order_statistical_accretion_v1",
        "systems": results,
        "status": "completed",
    }
    (out / "generation_manifest.json").write_text(
        json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    return manifest
