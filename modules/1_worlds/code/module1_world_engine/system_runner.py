"""Audited system-level orchestration over Module 0 and planetary solvers."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath
from typing import Any

from module0_registry import Module0Registry
from genosx_core.executor import verify_production_readiness_approval
from ._shared import _hash_file, WorldGenerationConfig, resolve_external_artifact_path
from .ensemble_audit import audit_system
from .life_enabled_handoff import validate_canonical_system_map
from .planet_config_builder import build_planet_config
from .planetary import _physics
from .planetary_history import build_planetary_history, build_downstream_environment_handoff
from .seeds import derive_seed
from .system_generation import generate_planetary_system, generate_system_population
from .world_biases import assess_earth_analogue_environment, select_earth_analogue
from .worldgen import generate_world


def _safe_artifact_path(root: Path, relative_path: str) -> Path:
    if not isinstance(relative_path, str) or not relative_path.strip():
        raise ValueError("artifact path must be a non-empty relative string")
    relative = PurePosixPath(relative_path)
    if relative.is_absolute() or any(part in {"", ".", ".."} for part in relative.parts):
        raise ValueError(f"unsafe artifact path: {relative_path!r}")
    candidate = root
    for part in relative.parts:
        candidate = candidate / part
        if candidate.is_symlink():
            raise ValueError(f"artifact path contains a symbolic link: {relative_path!r}")
    resolved = candidate.resolve(strict=True)
    if root not in resolved.parents:
        raise ValueError(f"artifact path escapes the generation root: {relative_path!r}")
    if not resolved.is_file():
        raise ValueError(f"artifact path is not a regular file: {relative_path!r}")
    return resolved


def verify_generation_artifact_inventory(
    manifest: dict[str, Any],
    output_root: str | Path,
) -> dict[str, Any]:
    """Verify every generated file against the inventory carried by the signed manifest."""
    if not isinstance(manifest, dict):
        raise ValueError("generation manifest must be an object")
    root = Path(output_root).expanduser().resolve(strict=True)
    systems = manifest.get("systems")
    if not isinstance(systems, list) or not systems:
        raise ValueError("generation manifest must contain a non-empty systems list")

    integrity = manifest.get("artifact_integrity")
    if not isinstance(integrity, dict) or integrity.get("scheme") != "ed25519_signed_sar_generation_manifest":
        raise ValueError("generation manifest does not declare the signed SAR artifact-integrity scheme")

    verified_paths: set[str] = set()
    verified_count = 0
    expected_system_roots: set[str] = set()
    for system in systems:
        if not isinstance(system, dict):
            raise ValueError("generation manifest system entries must be objects")
        system_path = system.get("output")
        system_relative = PurePosixPath(system_path) if isinstance(system_path, str) else None
        if system_relative is None or not system_relative.parts:
            raise ValueError("system output path must be a non-empty relative string")
        expected_system_roots.add(system_relative.parts[0])
        system_directory = _safe_artifact_path_to_directory(root, system_path)
        records = system.get("artifact_files")
        if not isinstance(records, list) or not records:
            raise ValueError(f"system {system.get('system_id')} has no artifact file inventory")
        expected: set[str] = set()
        for record in records:
            if not isinstance(record, dict):
                raise ValueError("system artifact inventory rows must be objects")
            relative_path = record.get("path")
            if not isinstance(relative_path, str) or relative_path in expected:
                raise ValueError("system artifact paths must be unique non-empty strings")
            file_path = _safe_artifact_path(root, relative_path)
            if not file_path.is_relative_to(system_directory):
                raise ValueError(
                    f"artifact {relative_path!r} is outside system output {system_path!r}"
                )
            size_bytes = record.get("size_bytes")
            if isinstance(size_bytes, bool) or not isinstance(size_bytes, int) or size_bytes < 0:
                raise ValueError(f"artifact {relative_path!r} has an invalid size_bytes value")
            if file_path.stat().st_size != size_bytes:
                raise ValueError(f"artifact size mismatch: {relative_path}")
            digest = record.get("sha256")
            if not isinstance(digest, str) or _hash_file(file_path) != digest:
                raise ValueError(f"artifact SHA-256 mismatch: {relative_path}")
            expected.add(relative_path)
            verified_paths.add(relative_path)
            verified_count += 1

        actual: set[str] = set()
        for candidate in system_directory.rglob("*"):
            if candidate.is_symlink():
                raise ValueError(
                    f"system output contains an unlisted or unsafe symbolic link: {candidate}"
                )
            if candidate.is_file():
                actual.add(candidate.relative_to(root).as_posix())
        if actual != expected:
            missing = sorted(expected - actual)
            unlisted = sorted(actual - expected)
            raise ValueError(
                f"system artifact inventory does not cover disk contents; "
                f"missing={missing[:5]}, unlisted={unlisted[:5]}"
            )

    if len(verified_paths) != verified_count:
        raise ValueError("duplicate artifact paths appear across system inventories")
    actual_root_entries: set[str] = set()
    for candidate in root.iterdir():
        if candidate.is_symlink():
            raise ValueError(f"generation output root contains a symbolic link: {candidate}")
        if not candidate.is_dir():
            raise ValueError(f"generation output root contains an unlisted file: {candidate.name}")
        actual_root_entries.add(candidate.name)
    if actual_root_entries != expected_system_roots:
        raise ValueError(
            f"generation output root directories differ from the manifest; "
            f"missing={sorted(expected_system_roots - actual_root_entries)}, "
            f"unlisted={sorted(actual_root_entries - expected_system_roots)}"
        )
    expected_count = integrity.get("system_output_file_count")
    if isinstance(expected_count, bool) or not isinstance(expected_count, int) or expected_count < 0:
        raise ValueError("manifest system_output_file_count must be a non-negative integer")
    if expected_count != verified_count:
        raise ValueError(
            f"manifest system_output_file_count {expected_count!r} != verified {verified_count}"
        )
    return {
        "status": "verified",
        "verified_file_count": verified_count,
        "system_count": len(systems),
        "inventory_root": ".",
    }


def _safe_artifact_path_to_directory(root: Path, relative_path: str) -> Path:
    if not isinstance(relative_path, str) or not relative_path.strip():
        raise ValueError("system output path must be a non-empty relative string")
    relative = PurePosixPath(relative_path)
    if relative.is_absolute() or any(part in {"", ".", ".."} for part in relative.parts):
        raise ValueError(f"unsafe system output path: {relative_path!r}")
    candidate = root
    for part in relative.parts:
        candidate = candidate / part
        if candidate.is_symlink():
            raise ValueError(f"system output path contains a symbolic link: {relative_path!r}")
    resolved = candidate.resolve(strict=True)
    if root not in resolved.parents or not resolved.is_dir():
        raise ValueError(f"system output is not a safe directory: {relative_path!r}")
    return resolved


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


def generate_systems(
    settings: dict[str, Any], output_root: str | Path, *,
    module0_data_dir: str | Path, module0_archive_path: str | Path | None = None,
    snapshot: Any | None = None,
    production_approval: dict[str, Any] | None = None,
    artifact_registrar: Any | None = None,
    artifact_request_id: str | None = None,
    artifact_capability_id: str | None = None,
    artifact_capability_version: str | None = None,
    artifact_provenance: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate systems only after verifying signed review for the clean running revision.

    A resolution-capped or failed formation audit is recorded and blocks world
    generation for that system. A planet-level exception is recorded without
    falsely marking the complete batch successful. Output references are
    relative to the generation root so the result can be moved as one package.
    """
    production_review = verify_production_readiness_approval(
        production_approval, settings.get("expected_commit_sha")
    )
    from genosx_core.sar import SQLiteArtifactRegistrar
    if not isinstance(artifact_registrar, SQLiteArtifactRegistrar):
        raise RuntimeError(
            "Full system generation must be invoked through PEE with its persistent SAR registrar; "
            "direct runner calls without the artifact registry are blocked."
        )
    if not artifact_registrar.require_signatures:
        raise RuntimeError(
            "Full system generation requires SAR Ed25519 signatures for its output manifest."
        )
    artifact_signing_public_key_sha256 = artifact_registrar.ensure_signing_ready()
    if not artifact_registrar.deployment_trust_anchor_verified:
        raise RuntimeError(
            "Full system generation requires the root-provisioned SAR signing key and external public trust anchor."
        )
    if (
        not isinstance(artifact_request_id, str) or not artifact_request_id.strip()
        or artifact_capability_id != "module1.systems.generate"
        or artifact_capability_version != "1.0.0"
        or not isinstance(artifact_provenance, dict)
        or artifact_provenance.get("request_id") != artifact_request_id
        or artifact_provenance.get("capability_id") != artifact_capability_id
        or artifact_provenance.get("capability_version") != artifact_capability_version
        or not artifact_provenance.get("input_sha256")
        or artifact_provenance.get("production_review") != production_review
    ):
        raise RuntimeError(
            "Full system generation requires PEE's exact request ID, capability identity "
            "and precomputed production provenance so the root manifest can be signed before success."
        )
    out = resolve_external_artifact_path(
        output_root, Path(__file__).resolve().parents[4]
    )
    # Reject an existing non-empty destination before any formation generation
    # or conditional resampling can consume resources or create side effects.
    if out.exists():
        if not out.is_dir():
            raise ValueError(f"Generation output root is not a directory: {out}")
        if any(out.iterdir()):
            raise FileExistsError(
                f"Generation output root must be new or empty; refusing to mix or overwrite prior artifacts: {out}"
            )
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
    formation_settings = settings.get("formation", {})
    systems = generate_system_population(
        count=count, root_seed=root_seed,
        settings=formation_settings,
        production_approval=production_approval,
        expected_commit_sha=settings.get("expected_commit_sha"),
    )
    # These replay inputs remain separate from each mutable PlanetarySystem
    # record. The same values came from the generation request, not its output.
    trusted_audit_contexts = {
        str(system.system_id): {
            "root_seed": root_seed,
            "system_index": index,
            "formation_settings": formation_settings,
        }
        for index, system in enumerate(systems)
    }
    if canonical_map is not None:
        _validate_canonical_map_targets(canonical_map, systems)

    world_bias_settings = settings.get("world_generation_biases", {})
    if not isinstance(world_bias_settings, dict):
        raise ValueError("settings.world_generation_biases must be an object")
    earth_policy = world_bias_settings.get("earth_analogue", {})
    if not isinstance(earth_policy, dict):
        raise ValueError("world_generation_biases.earth_analogue must be an object")
    landscape_policy = world_bias_settings.get("final_iteration_landscapes", {})
    if not isinstance(landscape_policy, dict):
        raise ValueError("world_generation_biases.final_iteration_landscapes must be an object")
    if landscape_policy.get("enabled", True) is not True:
        raise ValueError("final-iteration landscape assessment is mandatory and cannot be disabled")
    if landscape_policy.get("require_beautiful_and_terrifying_for_environmentally_eligible_worlds", True) is not True:
        raise ValueError("environmentally eligible worlds must require both landscape categories")
    if landscape_policy.get("scope", "latest_generated_world_state_only") != "latest_generated_world_state_only":
        raise ValueError("final-iteration landscape scope must be latest_generated_world_state_only")
    landscape_max_attempts = landscape_policy.get("max_attempts", 8)
    if isinstance(landscape_max_attempts, bool) or not isinstance(landscape_max_attempts, int) or landscape_max_attempts < 1:
        raise ValueError("final_iteration_landscapes.max_attempts must be a positive integer")
    earth_selection = select_earth_analogue(systems, earth_policy)
    if earth_selection["status"] == "unmet":
        max_attempts = earth_policy.get("max_target_attempts", 64)
        target_index = earth_policy.get("target_system_index", 0)
        if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or max_attempts < 0:
            raise ValueError("earth_analogue.max_target_attempts must be a non-negative integer")
        if isinstance(target_index, bool) or not isinstance(target_index, int) or not 0 <= target_index < len(systems):
            raise ValueError("earth_analogue.target_system_index must identify a generated system")
        formation_settings = settings.get("formation", {})
        targeted_attempts = 0
        for attempt in range(1, max_attempts + 1):
            targeted_attempts = attempt
            target_root_seed = derive_seed(root_seed, "earth_analogue_target", str(attempt))
            candidate_system = generate_planetary_system(
                root_seed=target_root_seed,
                system_index=target_index,
                settings=formation_settings,
            )
            candidate_selection = select_earth_analogue([candidate_system], earth_policy)
            if candidate_selection.get("selected"):
                systems[target_index] = candidate_system
                trusted_audit_contexts[str(candidate_system.system_id)] = {
                    "root_seed": target_root_seed,
                    "system_index": target_index,
                    "formation_settings": formation_settings,
                }
                earth_selection = select_earth_analogue(systems, earth_policy)
                earth_selection["targeted_system_resampling"] = {
                    "used": True,
                    "target_system_index": target_index,
                    "target_system_id": candidate_system.system_id,
                    "attempt_count": attempt,
                    "max_attempts": max_attempts,
                    "formation_root_seed": target_root_seed,
                    "selection_is_conditional": True,
                }
                break
        if earth_selection["status"] == "unmet":
            raise ValueError(
                "The required Earth-analogue world bias could not be satisfied after "
                f"{targeted_attempts} targeted formation attempts. Increase the "
                "attempt limit or population size, or change the seed; the engine "
                "will not fabricate or relabel an unsuitable planet."
            )
    else:
        earth_selection["targeted_system_resampling"] = {
            "used": False,
            "selection_is_conditional": True,
        }
    earth_target = earth_selection.get("selected") or {}
    earth_target_pair = (earth_target.get("system_id"), earth_target.get("planet_id"))

    if not out.exists():
        out.mkdir(parents=True, exist_ok=False)
    results: list[dict[str, Any]] = []

    for system in systems:
        system_dir = out / system.system_id
        system_dir.mkdir(parents=True, exist_ok=True)
        try:
            audit = audit_system(
                system,
                trusted_generation_context=trusted_audit_contexts.get(str(system.system_id)),
            )
            audit["status"] = (
                "passed" if audit["embryo_mass_ledger_complete"] and audit["production_eligible"]
                else "incomplete"
            )
        except Exception as exc:
            audit = {
                "system_id": system.system_id,
                "status": "failed",
                "embryo_mass_ledger_complete": False,
                "production_eligible": False,
                "resolution_cap_reported": False,
                "error_type": type(exc).__name__,
                "error": str(exc),
            }
        planet_results: list[dict[str, Any]] = []
        if not audit["embryo_mass_ledger_complete"] or not audit.get("production_eligible", False):
            system_status = "failed_formation_audit"
        else:
            for planet in system.planets:
                planet_dir = system_dir / planet.planet_id
                landscape_status = "not_assessed"
                landscape_attempts = 0
                landscape_attempt_history = []
                selected_world_seed = None
                world_profile = None
                try:
                    world_profile = (
                        "earth_analogue"
                        if (str(system.system_id), str(planet.planet_id)) == earth_target_pair
                        else None
                    )
                    cfg = build_planet_config(
                        planet=planet,
                        system=system,
                        root_seed=root_seed,
                        server_id=str(settings.get("server_id", "genosx")),
                        snapshot=snapshot,
                        world_profile=world_profile,
                    )
                    landscape_attempts = 0
                    landscape_assessment = {}
                    earth_environment_assessment = {"status": "not_applicable", "surface_h2o_biome_count": 0}
                    for landscape_attempt in range(1, landscape_max_attempts + 1):
                        landscape_attempts = landscape_attempt
                        attempt_cfg = dict(cfg)
                        if landscape_attempt > 1:
                            attempt_cfg["root_seed"] = derive_seed(
                                int(cfg["root_seed"]), "final_iteration_landscape", str(landscape_attempt)
                            )
                        attempt_provenance = dict(cfg.get("provenance", {}))
                        attempt_provenance["final_iteration_landscape_selection"] = {
                            "attempt": landscape_attempt,
                            "max_attempts": landscape_max_attempts,
                            "conditional_seed_resampling": True,
                            "base_world_seed": int(cfg["root_seed"]),
                            "selected_world_seed": int(attempt_cfg["root_seed"]),
                        }
                        attempt_cfg["provenance"] = attempt_provenance
                        result = generate_world(
                            attempt_cfg, planet_dir, snapshot=snapshot,
                            module0_data_dir=module0_data_dir,
                            module0_archive_path=module0_archive_path,
                            production_approval=production_approval,
                            expected_commit_sha=settings.get("expected_commit_sha"),
                        )
                        world_state_path = planet_dir / "world_state.json"
                        world_state = json.loads(world_state_path.read_text(encoding="utf-8"))
                        landscape_assessment = world_state.get("final_iteration_landscape_assessment", {})
                        landscape_status = str(landscape_assessment.get("status", "missing"))
                        earth_environment_assessment = (
                            assess_earth_analogue_environment(
                                world_state, earth_policy.get("environment_limits", {})
                            )
                            if world_profile == "earth_analogue"
                            else {"status": "not_applicable", "surface_h2o_biome_count": 0}
                        )
                        environmentally_eligible = result.get("world_viability") in {"VIABLE_LIFE", "NUDGED_VIABLE"}
                        landscape_attempt_history.append({
                            "attempt": landscape_attempt,
                            "world_seed": int(attempt_cfg["root_seed"]),
                            "world_viability": result.get("world_viability"),
                            "landscape_status": landscape_status,
                            "earth_analogue_environment_status": earth_environment_assessment["status"],
                            "surface_h2o_biome_count": earth_environment_assessment.get("surface_h2o_biome_count", 0),
                            "surface_water_coverage_fraction": earth_environment_assessment.get("surface_water_coverage_fraction"),
                            "global_surface_mean_temperature_K": earth_environment_assessment.get("global_surface_mean_temperature_K"),
                        })
                        attempt_cfg["provenance"]["final_iteration_landscape_selection"]["attempt_history"] = list(landscape_attempt_history)
                        earth_target_valid = (
                            world_profile != "earth_analogue"
                            or (environmentally_eligible and earth_environment_assessment["status"] == "passed")
                        )
                        landscape_valid = not environmentally_eligible or landscape_status == "passed"
                        if earth_target_valid and landscape_valid:
                            cfg = attempt_cfg
                            break
                    else:
                        if world_profile == "earth_analogue" and result.get("world_viability") not in {"VIABLE_LIFE", "NUDGED_VIABLE"}:
                            failure_reason = "Earth-analogue candidate did not meet environmental eligibility"
                        elif world_profile == "earth_analogue":
                            failure_reason = (
                                "Earth-analogue environmental requirements were not met: "
                                + "; ".join(earth_environment_assessment.get("reasons", []))
                            )
                        else:
                            failure_reason = "environmentally eligible world lacked both latest-state landscape categories"
                        raise RuntimeError(
                            f"{failure_reason} after {landscape_max_attempts} deterministic world-seed attempts"
                        )
                    if result.get("world_viability") not in {"VIABLE_LIFE", "NUDGED_VIABLE"}:
                        landscape_status = "not_required_for_sterile_world"
                    selected_world_seed = int(cfg["root_seed"])
                    physics = _physics(WorldGenerationConfig.from_dict(cfg))
                    history = build_planetary_history(
                        config=cfg, physics=physics, snapshot=snapshot,
                        seed=derive_seed(root_seed, system.system_id, planet.planet_id, "history"),
                        output_path=planet_dir / "planetary_evolution.json",
                    )
                    module_manifest_path = planet_dir / "module1_manifest.json"
                    module_manifest = json.loads(module_manifest_path.read_text(encoding="utf-8"))
                    handoff = build_downstream_environment_handoff(
                        config=cfg, physics=physics, history=history,
                        output_path=planet_dir / "module1_environment_handoff.json",
                        final_iteration_landscape_assessment=landscape_assessment,
                        earth_analogue_environment_assessment=earth_environment_assessment,
                    )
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
                        "final_iteration_landscape_status": landscape_status,
                        "earth_analogue_surface_water_biome_count": earth_environment_assessment.get("surface_h2o_biome_count", 0),
                        "earth_analogue_surface_water_coverage_fraction": earth_environment_assessment.get("surface_water_coverage_fraction"),
                        "earth_analogue_global_surface_mean_temperature_K": earth_environment_assessment.get("global_surface_mean_temperature_K"),
                        "landscape_generation_attempt_count": landscape_attempts,
                        "landscape_attempt_history": landscape_attempt_history,
                        "selected_world_seed": int(cfg["root_seed"]),
                        "world_profile": world_profile or "unbiased_population",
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
                        "final_iteration_landscape_status": landscape_status,
                        "landscape_generation_attempt_count": landscape_attempts,
                        "landscape_attempt_history": landscape_attempt_history,
                        "selected_world_seed": selected_world_seed,
                        "world_profile": world_profile or "unbiased_population",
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
        system_artifacts = []
        for artifact_path in sorted(path for path in system_dir.rglob("*") if path.is_file()):
            system_artifacts.append({
                "path": artifact_path.relative_to(out).as_posix(),
                "size_bytes": artifact_path.stat().st_size,
                "sha256": _hash_file(artifact_path),
            })
        results.append({
            "system_id": system.system_id,
            "status": system_status,
            "formation_audit": audit,
            "requested_planet_count": len(system.planets),
            "planet_count": sum(item["status"] == "completed" for item in planet_results),
            "output": system_dir.relative_to(out).as_posix(),
            "artifact_files": system_artifacts,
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
    if earth_target_pair != (None, None):
        target_result = next(
            (
                planet_result
                for system_result in results
                if system_result["system_id"] == earth_target_pair[0]
                for planet_result in system_result["planets"]
                if planet_result["planet_id"] == earth_target_pair[1]
            ),
            None,
        )
        earth_selection["realization_status"] = (
            "passed" if target_result and target_result["status"] == "completed" else "failed"
        )
        if earth_selection["realization_status"] == "failed":
            earth_selection["realization_error"] = (
                target_result.get("error", "selected target was not generated")
                if target_result else "selected target system/planet was not processed"
            )
    else:
        earth_selection["realization_status"] = "not_selected"
    manifest_status = "completed" if all(item["status"] == "completed" for item in results) else "completed_with_errors"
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
        "production_review": production_review,
        "artifact_integrity": {
            "scheme": "ed25519_signed_sar_generation_manifest",
            "signing_public_key_sha256": artifact_signing_public_key_sha256,
            "signed_artifact_port": "generation_manifest",
            "signed_artifact_capability": "module1.systems.generate@1.0.0",
            "all_system_output_files_listed": True,
            "system_output_file_count": sum(
                len(item["artifact_files"]) for item in results
            ),
            "deletion_detection_scope": (
                "file additions, removals or mutations inside the listed system roots are detected "
                "by comparing system artifact_files with the Ed25519-signed generation_manifest; "
                "deletion of the signed SAR record "
                "requires external SAR database backup/replication and is outside local-file verification"
            ),
        },
        "module0_schema_versions": {
            "0A": snapshot.s0a.schema_version, "0B": snapshot.s0b.schema_version,
            "0C": snapshot.s0c.schema_version, "0D": snapshot.s0d.schema_version,
            "0E": snapshot.s0e.schema_version, "0F": snapshot.s0f.schema_version,
        },
        "formation_model": "reduced_order_disk_growth_v2",
        "planet_count_semantics": "emergent_after_disk_growth_and_merger_screen",
        "path_reference_root": ".",
        "world_generation_biases": {
            "earth_analogue": earth_selection,
            "final_iteration_landscapes": {
                "enabled": True,
                "scope": "latest_generated_world_state_only",
                "required_for_environmentally_eligible_worlds": True,
                "conditional_seed_resampling": True,
                "max_attempts": landscape_max_attempts,
                "policy": landscape_policy,
            },
            "selection_is_population_conditional": True,
        },
        "systems": results,
        "status": manifest_status,
    }
    if canonical_map is not None:
        manifest["canonical_system_map"] = canonical_map
    manifest["artifact_integrity"]["inventory_verification"] = (
        verify_generation_artifact_inventory(manifest, out)
    )
    # Sign the exact manifest and inventory before returning success. PEE will
    # perform the same idempotent registration after the adapter returns,
    # reconcile the matching lineage event, and expose the receipt in pipeline_manifest.
    signed_receipts = artifact_registrar.register(
        request_id=artifact_request_id,
        capability_id=artifact_capability_id,
        capability_version=artifact_capability_version,
        outputs={"generation_manifest": manifest},
        provenance=artifact_provenance,
    )
    signed_manifest_receipt = signed_receipts["generation_manifest"]
    if signed_manifest_receipt.get("integrity_status") != "ed25519_signed":
        raise RuntimeError("Generation manifest was not anchored by the external Ed25519 SAR signature.")
    (out / "generation_manifest.json").write_text(
        json.dumps(manifest, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return manifest
