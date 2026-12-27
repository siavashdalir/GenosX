"""Repository-wide JSON pipeline runner; Module 0 is the mandatory bootstrap."""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
from pathlib import Path
from typing import Any

from module0_registry import Module0Registry
from .system_runner import generate_systems
from .system_generation import generate_system_population
from .planet_config_builder import select_earth_familiar_planet


def module_sort_key(module_id: str):
    digits = "".join(ch for ch in module_id if ch.isdigit())
    suffix = module_id[len(digits):]
    if not digits:
        raise ValueError(f"Module ID must start with a number: {module_id!r}")
    return int(digits), suffix


def ordered_modules(values):
    ids = [str(x).lower() for x in values]
    if len(ids) != len(set(ids)):
        raise ValueError("Module list contains duplicate IDs")
    return sorted(ids, key=module_sort_key)


def pipeline_result_status(module_results: dict[str, Any]) -> str:
    """Propagate module-level partial/failure states to the root manifest."""
    for result in module_results.values():
        if isinstance(result, dict) and "status" in result and result["status"] != "completed":
            return "completed_with_errors"
    return "completed"


def _load_callable(spec: str):
    module_name, separator, attribute = spec.partition(":")
    if not separator:
        raise ValueError(f"Module executor must be package.module:function, got {spec!r}")
    function = getattr(importlib.import_module(module_name), attribute)
    if not callable(function):
        raise TypeError(f"Configured module executor is not callable: {spec}")
    return function


def discover_repository_root(config_path: str | Path, explicit_root: str | Path | None = None) -> Path:
    """Find the repository root without assuming a fixed config-file depth."""
    if explicit_root is not None:
        candidate = Path(explicit_root).expanduser().resolve()
        if (candidate / "pyproject.toml").is_file():
            return candidate
        raise FileNotFoundError(f"Explicit repository_root has no pyproject.toml: {candidate}")
    config_file = Path(config_path).expanduser().resolve()
    candidates = [config_file.parent, *config_file.parent.parents]
    cwd = Path.cwd().resolve()
    candidates.extend([cwd, *cwd.parents])
    seen = set()
    for candidate in candidates:
        if candidate in seen:
            continue
        seen.add(candidate)
        if (candidate / "pyproject.toml").is_file():
            return candidate
    raise FileNotFoundError(
        f"Cannot locate GenosX repository root from config {config_file}; "
        "set repository_root explicitly or run inside a checkout."
    )


def run_population_preview(
    settings: dict[str, Any], *, output_path: str | Path
) -> dict[str, Any]:
    """Write a deterministic population-only preview without Module 0 or world generation."""
    if settings.get("world_template"):
        raise ValueError("population preview does not accept a world_template")
    requested_count = settings.get("systems", 1)
    if isinstance(requested_count, bool) or not isinstance(requested_count, int) or requested_count < 1:
        raise ValueError("settings.systems must be a positive integer")
    root_seed = settings.get("seed", 42)
    if isinstance(root_seed, bool) or not isinstance(root_seed, int):
        raise ValueError("settings.seed must be an integer")
    formation = settings.get("formation", {})
    if not isinstance(formation, dict):
        raise ValueError("settings.formation must be an object")
    formation = dict(formation)
    world_biases = dict(settings.get("world_generation_biases", {}))
    earth_target = dict(world_biases.get("earth_familiar_world", {}))
    if earth_target.get("enabled", False):
        population = dict(formation.get("population", {}))
        population["earth_familiar_target"] = earth_target
        formation["population"] = population
    systems = generate_system_population(
        count=requested_count, root_seed=root_seed, settings=formation
    )
    earth_selection = select_earth_familiar_planet(systems, earth_target) if earth_target.get("enabled", False) else None
    if len(systems) != requested_count:
        raise RuntimeError(
            f"population preview requested {requested_count} systems but generated {len(systems)}"
        )
    config_hash = hashlib.sha256(
        json.dumps(settings, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    preview = {
        "schema_version": "1.0",
        "preview_type": "system_population_only",
        "production_generation": False,
        "root_seed": root_seed,
        "requested_system_count": requested_count,
        "generated_system_count": len(systems),
        "configuration_sha256": config_hash,
        "formation_model": "reduced_order_disk_growth_v2",
        "planet_count_semantics": "emergent_after_disk_growth_and_merger_screen",
        "world_generation_biases": world_biases,
        "earth_familiar_target": earth_selection or {"status": "disabled"},
        "systems": [
            {
                "system_id": system.system_id,
                "system_seed": system.seed,
                "star": system.star,
                "disk": system.disk,
                "planet_count": len(system.planets),
                "planets": [planet.to_dict() for planet in system.planets],
                "formation_events": list(getattr(system, "formation_events", ())),
            }
            for system in systems
        ],
        "limitations": [
            "Population-only preview; no Module 1 planetary worlds were generated.",
            "No planetary histories, environmental handoffs or downstream artifacts were created.",
            "Planet counts and properties are reduced-order synthetic outcomes, not observationally calibrated predictions.",
            "Historical reference worlds are not required or mapped by this preview.",
            "Earth-familiar conditioning is an intentional sample bias and must not be treated as an unconditioned population result.",
        ],
    }
    destination = Path(output_path).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(preview, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    return preview


def run_pipeline(settings: dict[str, Any], *, config_path: str | Path) -> dict[str, Any]:
    config_file = Path(config_path).resolve()
    base = discover_repository_root(config_file, settings.get("repository_root"))
    module0_dir = (base / settings.get("module0_data_dir", "modules/0_registry/data")).resolve()
    output_root = (base / settings.get("output_dir", "outputs")).resolve()
    output_root.mkdir(parents=True, exist_ok=True)
    settings_copy = output_root / "generation_settings.json"
    settings_copy.write_text(
        json.dumps(settings, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    snapshot = Module0Registry.require_live_snapshot(module0_dir)
    selected = ordered_modules(settings.get("modules", ["1"]))
    if "0" in selected:
        selected.remove("0")
    runtime_settings = dict(settings)
    if runtime_settings.get("world_template"):
        runtime_settings["world_template"] = str((base / runtime_settings["world_template"]).resolve())
    context: dict[str, Any] = {
        "settings": settings, "config_path": str(config_file),
        "repository_root": str(base), "output_root": str(output_root),
        "module0": snapshot, "module0_data_dir": str(module0_dir),
        "root_seed": int(settings.get("seed", 42)), "module_results": {},
    }
    executors = settings.get("module_executors", {})
    for module_id in selected:
        if module_id == "1":
            result = generate_systems(
                runtime_settings, output_root / "module1",
                module0_data_dir=module0_dir, snapshot=snapshot,
                module0_archive_path=(base / settings["module0_archive"])
                if settings.get("module0_archive") else None,
            )
        else:
            spec = executors.get(module_id)
            if not spec:
                raise RuntimeError(
                    f"Module {module_id} was requested but has no registered executor. "
                    "Add its package.module:function adapter to module_executors."
                )
            result = _load_callable(spec)(context)
        json.dumps(result, allow_nan=False)
        context["module_results"][module_id] = result
    digest = hashlib.sha256(json.dumps(settings, sort_keys=True).encode()).hexdigest()
    summary = {
        "schema_version": "1.0", "status": pipeline_result_status(context["module_results"]),
        "root_seed": context["root_seed"], "configuration_sha256": digest,
        "settings_file": "generation_settings.json",
        "executed_modules": ["0", *selected],
        "module0_schema_versions": {
            "0A": snapshot.s0a.schema_version, "0B": snapshot.s0b.schema_version,
            "0C": snapshot.s0c.schema_version, "0D": snapshot.s0d.schema_version,
            "0E": snapshot.s0e.schema_version, "0F": snapshot.s0f.schema_version,
        },
        "module_results": context["module_results"],
    }
    (output_root / "pipeline_manifest.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="genosx")
    sub = parser.add_subparsers(dest="command", required=True)
    generate = sub.add_parser("generate", help="Run GenosX from one JSON settings file")
    generate.add_argument("--config", required=True)
    preview = sub.add_parser(
        "preview-systems",
        help="Generate a deterministic population-only preview; no planetary worlds are created",
    )
    preview.add_argument("--config", required=True)
    preview.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    try:
        settings = json.loads(Path(args.config).read_text(encoding="utf-8"))
        if args.command == "preview-systems":
            result = run_population_preview(settings, output_path=args.output)
            print(json.dumps({
                "status": "preview_written",
                "output": str(Path(args.output).expanduser().resolve()),
                "generated_system_count": result["generated_system_count"],
                "generated_planet_count": sum(row["planet_count"] for row in result["systems"]),
                "production_generation": False,
            }, indent=2))
            return 0
        result = run_pipeline(settings, config_path=args.config)
        print(json.dumps(result, indent=2, allow_nan=False))
        return 0
    except Exception as exc:
        parser.exit(2, f"[GenosX] ERROR: {exc}\n")
