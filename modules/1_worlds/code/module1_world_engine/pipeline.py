"""Repository-wide JSON pipeline runner using the shared capability registry."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
from typing import Any

from genosx_core import (
    CapabilityExecutor, CapabilityRegistry, ProgressiveEnrichmentEngine,
    SQLiteArtifactRegistrar,
)
from genosx_core.executor import verify_production_readiness_approval
from .system_generation import generate_system_population

MAX_BOUNDED_PREVIEW_SYSTEMS = 50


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


def resolve_external_output_path(
    repository_root: str | Path, configured_output: str | Path
) -> Path:
    """Resolve a preview artifact without writing into the source checkout."""
    repository = Path(repository_root).expanduser().resolve()
    configured = Path(configured_output).expanduser()
    destination = (
        configured if configured.is_absolute()
        else _genosx_state_root() / configured
    ).resolve()
    if destination == repository or repository in destination.parents:
        raise ValueError(
            f"Generation preview output must be outside the GenosX source checkout: {destination}"
        )
    return destination


def run_population_preview(
    settings: dict[str, Any], *, output_path: str | Path
) -> dict[str, Any]:
    """Write a deterministic population-only preview without Module 0 or world generation."""
    if settings.get("world_template"):
        raise ValueError("population preview does not accept a world_template")
    requested_count = settings.get("systems", 1)
    if isinstance(requested_count, bool) or not isinstance(requested_count, int) or not 1 <= requested_count <= MAX_BOUNDED_PREVIEW_SYSTEMS:
        raise ValueError(
            f"bounded population preview requires 1..{MAX_BOUNDED_PREVIEW_SYSTEMS} systems"
        )
    root_seed = settings.get("seed", 42)
    if isinstance(root_seed, bool) or not isinstance(root_seed, int):
        raise ValueError("settings.seed must be an integer")
    formation = settings.get("formation", {})
    if not isinstance(formation, dict):
        raise ValueError("settings.formation must be an object")
    destination = resolve_external_output_path(
        Path(__file__).resolve().parents[4], output_path
    )
    systems = generate_system_population(
        count=requested_count, root_seed=root_seed, settings=formation
    )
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
        "execution_profile": "bounded_population_test",
        "production_generation": False,
        "root_seed": root_seed,
        "requested_system_count": requested_count,
        "generated_system_count": len(systems),
        "configuration_sha256": config_hash,
        "output_path": str(destination),
        "formation_model": "reduced_order_disk_growth_v2",
        "planet_count_semantics": "emergent_after_disk_growth_and_merger_screen",
        "systems": [
            {
                "system_id": system.system_id,
                "system_seed": system.seed,
                "star": system.star,
                "disk": system.disk,
                "planet_count": len(system.planets),
                "planets": [planet.to_dict() for planet in system.planets],
            }
            for system in systems
        ],
        "limitations": [
            "Population-only preview; no Module 1 planetary worlds were generated.",
            "No planetary histories, environmental handoffs or downstream artifacts were created.",
            "Planet counts and properties are reduced-order synthetic outcomes, not observationally calibrated predictions.",
            "Canonical scenario identities are not assigned automatically; mappings require explicit review.",
        ],
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(preview, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    return preview


def _genosx_state_root() -> Path:
    """Return the per-user state directory, never inside the source checkout."""
    configured = os.environ.get("XDG_STATE_HOME")
    state_base = Path(configured).expanduser() if configured else Path.home() / ".local" / "state"
    if not state_base.is_absolute():
        raise ValueError("XDG_STATE_HOME must be an absolute path")
    return (state_base / "genosx").resolve()


def resolve_external_output_root(repository_root: str | Path, configured_output: str | Path | None) -> Path:
    """Resolve configured output outside the repository to preserve immutable source state.

    Relative output paths are rooted under $XDG_STATE_HOME/genosx (or
    ~/.local/state/genosx when XDG_STATE_HOME is unset), not under the checkout.
    Absolute paths inside the checkout are rejected before any directory is made.
    """
    repository = Path(repository_root).expanduser().resolve()
    configured = Path(configured_output or "outputs").expanduser()
    destination = configured if configured.is_absolute() else _genosx_state_root() / configured
    destination = destination.resolve()
    if destination == repository or repository in destination.parents:
        raise ValueError(
            f"Generation output must be outside the GenosX source checkout: {destination}"
        )
    return destination


def resolve_external_sar_path(repository_root: str | Path) -> Path:
    """Resolve the persistent SAR database outside the immutable source checkout."""
    repository = Path(repository_root).expanduser().resolve()
    configured = os.environ.get("GENOSX_SAR_PATH")
    candidate = Path(configured).expanduser() if configured else _genosx_state_root() / "sar.sqlite3"
    if not candidate.is_absolute():
        candidate = _genosx_state_root() / candidate
    candidate = candidate.resolve()
    if candidate == repository or repository in candidate.parents:
        raise ValueError(
            f"SAR database must be outside the GenosX source checkout: {candidate}"
        )
    return candidate


def run_pipeline(settings: dict[str, Any], *, config_path: str | Path) -> dict[str, Any]:
    config_file = Path(config_path).resolve()
    base = discover_repository_root(config_file, settings.get("repository_root"))
    selected = ordered_modules(settings.get("modules", ["1"]))
    if "0" in selected:
        selected.remove("0")
    if settings.get("module_executors"):
        raise ValueError(
            "Runtime-configured module_executors are forbidden. Add a reviewed, "
            "contract-registered static capability adapter before selecting a module."
        )
    unsupported = sorted(set(selected) - {"1"})
    if unsupported:
        raise ValueError(
            f"Pipeline modules are not registered as approved static executors: {unsupported}"
        )
    if "1" in selected:
        # Fail before creating output directories, settings snapshots or SAR records.
        verify_production_readiness_approval(
            settings.get("production_approval"),
            settings.get("expected_commit_sha"),
            repo_root=base,
        )
    module0_dir = (base / settings.get("module0_data_dir", "modules/0_registry/data")).resolve()
    output_root = resolve_external_output_root(base, settings.get("output_dir", "outputs"))

    # Resolve and verify the independent SAR signing anchor before creating
    # generation output directories, settings snapshots or artifact records.
    registry = CapabilityRegistry.load(base / "contracts" / "registry.json")
    executor = CapabilityExecutor(registry)
    sar_path = resolve_external_sar_path(base)
    artifact_registrar = SQLiteArtifactRegistrar(
        sar_path, require_signatures=("1" in selected)
    )
    pee = ProgressiveEnrichmentEngine(
        registry, executor=executor, artifact_registrar=artifact_registrar
    )
    output_root.mkdir(parents=True, exist_ok=True)
    settings_copy = output_root / "generation_settings.json"
    settings_copy.write_text(
        json.dumps(settings, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    bootstrap = executor.execute(
        "module0.snapshot.load_live",
        {"data_root": str(module0_dir)},
        version="1.0.0",
    )
    snapshot = bootstrap["snapshot"]

    runtime_settings = dict(settings)
    if runtime_settings.get("world_template"):
        runtime_settings["world_template"] = str((base / runtime_settings["world_template"]).resolve())
    runtime_settings.setdefault("seed", 42)
    runtime_settings.setdefault("systems", 1)
    runtime_settings.setdefault("formation", {})

    context: dict[str, Any] = {
        "settings": settings, "config_path": str(config_file),
        "repository_root": str(base), "output_root": str(output_root),
        "module0": snapshot, "module0_data_dir": str(module0_dir),
        "module0_archive_path": (base / settings["module0_archive"])
        if settings.get("module0_archive") else None,
        "root_seed": int(settings.get("seed", 42)), "module_results": {},
        "enrichment_receipts": {},
    }
    configuration_sha256 = hashlib.sha256(json.dumps(settings, sort_keys=True).encode()).hexdigest()
    for module_id in selected:
        if module_id == "1":
            enrichment = pee.enrich({
                "request_id": f"pipeline-{configuration_sha256}-module1",
                "capability_id": "module1.systems.generate",
                "capability_version": "1.0.0",
                "inputs": {"generation_request": runtime_settings, "module0_snapshot": snapshot},
                "context": {**context, "configuration_sha256": configuration_sha256},
                "dependency_results": {
                    "module0.snapshot.load_live": {"snapshot": snapshot},
                },
                "approval": settings.get("production_approval"),
                "expected_commit_sha": settings.get("expected_commit_sha"),
            })
            result = enrichment["outputs"]["generation_manifest"]
            context["enrichment_receipts"][module_id] = {
                "artifacts": enrichment["artifacts"],
                "provenance": enrichment["provenance"],
                "artifact_registry": enrichment["artifact_registry"],
                "dependency_graph": enrichment["dependency_graph"],
                "lineage": enrichment["lineage"],
            }
        else:
            raise RuntimeError(
                f"Module {module_id} has no reviewed static pipeline adapter. "
                "Runtime module_executors are not supported."
            )
        json.dumps(result, allow_nan=False)
        context["module_results"][module_id] = result
    digest = configuration_sha256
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
        "enrichment_receipts": context["enrichment_receipts"],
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
                "output": result["output_path"],
                "generated_system_count": result["generated_system_count"],
                "generated_planet_count": sum(row["planet_count"] for row in result["systems"]),
                "production_generation": False,
            }, indent=2))
            return 0
        result = run_pipeline(settings, config_path=args.config)
        print(json.dumps(result, indent=2, allow_nan=False))
        return 0 if result.get("status") == "completed" else 1
    except Exception as exc:
        parser.exit(2, f"[GenosX] ERROR: {exc}\n")
