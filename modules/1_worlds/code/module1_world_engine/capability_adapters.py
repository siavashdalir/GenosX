"""Standard GenosX capability adapters owned by Module 1."""
from __future__ import annotations
from pathlib import Path
from typing import Any

def generate_systems(*, inputs: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    from .system_runner import generate_systems as run
    settings = dict(inputs["generation_request"])
    manifest = run(
        settings,
        Path(context["output_root"]) / "module1",
        module0_data_dir=context["module0_data_dir"],
        module0_archive_path=context.get("module0_archive_path"),
        snapshot=inputs["module0_snapshot"],
        production_approval=context.get("production_approval"),
        artifact_registrar=context.get("_pee_artifact_registrar"),
        artifact_request_id=context.get("_pee_request_id"),
        artifact_capability_id=context.get("_pee_capability_id"),
        artifact_capability_version=context.get("_pee_capability_version"),
        artifact_provenance=context.get("_pee_artifact_provenance"),
    )
    return {"generation_manifest": manifest}

def generate_single_system(*, inputs: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    from genosx_core.executor import verify_production_readiness_approval
    from .system_generation import generate_planetary_system
    verify_production_readiness_approval(
        (context or {}).get("production_approval"),
        (context or {}).get("expected_commit_sha"),
    )
    request = inputs["request"]
    system = generate_planetary_system(
        root_seed=request["root_seed"],
        system_index=request["system_index"],
        settings=request["settings"],
    )
    return {"planetary_system": system.to_dict()}

def calculate_catalogue_sizing(*, inputs: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    from .ensemble_sizing import calculate_system_requirements
    request = dict(inputs["sizing_request"])
    canonical = request.pop("canonical_life_enabled_systems")
    return {"sizing_result": calculate_system_requirements(canonical, **request).to_dict()}

def audit_formation(*, inputs: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """EV-02 adapter. Direct and PEE invocation both require signed production approval."""
    from genosx_core.executor import verify_production_readiness_approval
    verify_production_readiness_approval(
        (context or {}).get("production_approval"),
        (context or {}).get("expected_commit_sha"),
    )
    trusted_generation_context = (context or {}).get("trusted_generation_context")
    if not isinstance(trusted_generation_context, dict):
        raise ValueError(
            "EV-02 audit requires trusted_generation_context supplied by the "
            "generation orchestrator, not copied from the submitted system record."
        )
    from .ensemble_audit import audit_system
    from .system_generation import PlanetSeed, PlanetarySystem
    value = inputs["planetary_system"]
    if isinstance(value, dict):
        planets = tuple(PlanetSeed(**planet) for planet in value["planets"])
        value = PlanetarySystem(
            system_id=value["system_id"],
            seed=value["seed"],
            star=value["star"],
            disk=value["disk"],
            planets=planets,
            formation_events=tuple(value["formation_events"]),
            model=value.get("formation_model", "reduced_order_disk_growth_v2"),
        )
    return {
        "audit_result": audit_system(
            value, trusted_generation_context=trusted_generation_context
        )
    }

def summarize_ensemble(*, inputs: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    from .ensemble_statistics import summarize_ensemble as summarize
    request = dict(inputs["ensemble_request"])
    systems = request.pop("systems")
    return {"ensemble_summary": summarize(systems, **request)}

def observe_lupus_continuum(*, inputs: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """EV-05 synthetic survey-space realization; no observational data are fitted."""
    from .calibration.observation_operators import (
        ContinuumObservationSettings,
        simulate_lupus_continuum_observations,
    )

    request = dict(inputs["observation_request"])
    settings = ContinuumObservationSettings(**request.get("settings", {}))
    result = simulate_lupus_continuum_observations(
        request["targets"],
        seed=request["seed"],
        settings=settings,
        calibration_standard_normal=request.get("calibration_standard_normal", 0.0),
    )
    return {"observation_result": result}

def acquire_kepler_dr25_source_assets(*, inputs: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """Selectively acquire one KIC's PDM assets and pinned shared NASA model files."""
    from .calibration.kepler_dr25_assets import download_kepler_dr25_source_assets

    request = dict(inputs["acquisition_request"])
    result = download_kepler_dr25_source_assets(**request)
    return {"acquisition_result": result}


def build_kepler_dr25_contour(*, inputs: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """Reproduce a target-specific contour with the pinned official NASA code."""
    from .calibration.kepler_dr25 import build_kepler_dr25_completeness_product

    request = dict(inputs["contour_request"])
    product = build_kepler_dr25_completeness_product(**request)
    return {"completeness_product": product}


def observe_kepler_dr25(*, inputs: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """EV-05 Kepler DR25 recovery operator with separate candidate reliability."""
    from .calibration.kepler_dr25 import simulate_kepler_dr25_observations

    request = dict(inputs["observation_request"])
    result = simulate_kepler_dr25_observations(
        request["planets"],
        completeness_products=request["completeness_products"],
        seed=request["seed"],
        data_release=request.get("data_release", "Q1-Q17 DR25"),
    )
    return {"observation_result": result}


def validate_calibration_protocol(*, inputs: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """EV-06 preregistration only; does not access raw data or fit parameters."""
    from .calibration_protocol import validate_calibration_protocol as validate

    result = validate(inputs["protocol_request"]["protocol"])
    return {"validation_result": result}


def analyze_formation_mesh_sensitivity(*, inputs: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """EV-07 bounded physical-mesh sensitivity diagnostic; no certification claim."""
    from .resolution_analysis import analyze_formation_mesh_sensitivity as analyze

    request = dict(inputs["sensitivity_request"])
    result = analyze(**request)
    return {"formation_mesh_sensitivity": result}


def ingest_lupus_2016_catalog(*, inputs: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """EV-04 opt-in source acquisition and immutable catalog verification."""
    from .calibration.fetch_lupus_2016 import (
        DEFAULT_DATA_DIRECTORY,
        download_lupus_2016_catalog,
        verify_lupus_2016_dataset,
    )

    request = dict(inputs["ingestion_request"])
    destination = Path(request.get("destination_directory") or DEFAULT_DATA_DIRECTORY)
    manifest = download_lupus_2016_catalog(
        destination,
        timeout_seconds=request.get("timeout_seconds", 30.0),
    )
    verification = verify_lupus_2016_dataset(destination)
    return {
        "ingestion_result": {
            "status": "verified",
            "source_manifest": manifest,
            "verification": verification,
        }
    }
