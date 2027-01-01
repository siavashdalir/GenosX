"""Ledger-grid independence tests for the reduced-order formation model.

The embryo-formation mesh is a separate, explicit model resolution. This module
varies the reporting/accounting annulus mesh while keeping physical embryo seeds
fixed, then applies declared tolerances. It does not claim convergence of the
formation physics or the selected embryo mesh.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import math
from typing import Any, Iterable

from .ensemble_audit import audit_system
from .system_generation import MAX_FORMATION_BINS, generate_planetary_system


DEFAULT_MASS_RELATIVE_TOLERANCE = 0.01
DEFAULT_PLANET_COUNT_TOLERANCE = 0


def analyze_resolution_sensitivity(
    *,
    root_seed: int,
    system_index: int,
    settings: dict[str, Any],
    radial_resolution_log_values: Iterable[float] = (0.28, 0.14, 0.07, 0.035),
    mass_relative_tolerance: float = DEFAULT_MASS_RELATIVE_TOLERANCE,
    planet_count_tolerance: int = DEFAULT_PLANET_COUNT_TOLERANCE,
) -> dict[str, Any]:
    """Test invariance to ledger-annulus width for a fixed formation mesh."""
    resolutions = [float(value) for value in radial_resolution_log_values]
    tolerance = float(mass_relative_tolerance)
    if (
        len(resolutions) < 2
        or any(not math.isfinite(x) or x <= 0 for x in resolutions)
        or len(set(resolutions)) != len(resolutions)
    ):
        raise ValueError("at least two unique finite positive radial resolutions are required")
    if not math.isfinite(tolerance) or not 0.0 <= tolerance <= 0.1:
        raise ValueError("mass_relative_tolerance must be finite and between 0 and 0.1")
    if isinstance(planet_count_tolerance, bool) or not isinstance(planet_count_tolerance, int) or planet_count_tolerance < 0:
        raise ValueError("planet_count_tolerance must be a non-negative integer")

    resolutions.sort(reverse=True)
    runs = []
    for resolution in resolutions:
        run_settings = deepcopy(settings)
        run_settings.setdefault("disk", {})["radial_resolution_log"] = resolution
        system = generate_planetary_system(
            root_seed=root_seed, system_index=system_index, settings=run_settings
        )
        audit = audit_system(
            system,
            trusted_generation_context={
                "root_seed": root_seed,
                "system_index": system_index,
                "formation_settings": run_settings,
            },
        )
        masses = [float(planet.mass_earth) for planet in system.planets]
        orbits = sorted(float(planet.orbital_au) for planet in system.planets)
        formation_payload = {
            "planets": [planet.to_dict() for planet in system.planets],
            "formation_events": [
                event for event in system.formation_events
                if event.get("event_type") in {
                    "LOCAL_ANNULUS_EMBRYO_GROWTH",
                    "REDUCED_ORDER_DISK_MIGRATION",
                    "EMBRYO_MERGER_SCREEN",
                    "EMBRYO_RESOLUTION_CAP_REACHED",
                }
            ],
        }
        formation_fingerprint = hashlib.sha256(
            json.dumps(
                formation_payload, sort_keys=True, separators=(",", ":"),
                allow_nan=False,
            ).encode("utf-8")
        ).hexdigest()
        runs.append({
            "radial_resolution_log": resolution,
            "formation_output_sha256": formation_fingerprint,
            "formation_resolution_log": float(system.disk["formation_resolution_log"]),
            "annulus_count": int(system.disk["annulus_count"]),
            "formation_bin_count": int(system.disk["formation_bin_count"]),
            "planet_count": len(system.planets),
            "total_surviving_planet_mass_earth": sum(masses),
            "median_orbital_au": (
                orbits[len(orbits) // 2] if len(orbits) % 2
                else ((orbits[len(orbits)//2 - 1] + orbits[len(orbits)//2]) / 2.0)
                if orbits else None
            ),
            "mass_accounting_complete": bool(audit["embryo_mass_ledger_complete"]),
            "production_replay_verified": bool(audit["production_eligible"]),
            "resolution_cap_reported": bool(audit["resolution_cap_reported"]),
            "unprocessed_or_unresolved_solids_earth": float(
                audit["unprocessed_or_unresolved_solids_earth"]
            ),
        })

    reference = runs[resolutions.index(min(resolutions))]
    for row in runs:
        reference_mass = reference["total_surviving_planet_mass_earth"]
        mass_delta = (
            abs(row["total_surviving_planet_mass_earth"] - reference_mass) / reference_mass
            if reference_mass > 0 else (
                0.0 if row["total_surviving_planet_mass_earth"] == 0 else math.inf
            )
        )
        count_delta = abs(row["planet_count"] - reference["planet_count"])
        row["relative_total_planet_mass_delta_to_finest"] = mass_delta
        row["planet_count_delta_to_finest"] = row["planet_count"] - reference["planet_count"]
        row["same_formation_output_as_finest"] = (
            row["formation_output_sha256"] == reference["formation_output_sha256"]
        )
        row["ledger_grid_independence_pass"] = (
            mass_delta <= tolerance and count_delta <= planet_count_tolerance
            and row["same_formation_output_as_finest"]
            and row["mass_accounting_complete"] and not row["resolution_cap_reported"]
            and row["production_replay_verified"]
        )

    passed = all(row["ledger_grid_independence_pass"] for row in runs)
    return {
        "schema_version": "1.0",
        "analysis_type": "radial_resolution_sensitivity",
        "root_seed": int(root_seed),
        "system_index": int(system_index),
        "system_id": f"system_{system_index + 1:04d}",
        "resolution_order": "coarse_to_fine",
        "finest_resolution_log": reference["radial_resolution_log"],
        "convergence_tolerances": {
            "relative_total_planet_mass": tolerance,
            "absolute_planet_count": planet_count_tolerance,
        },
        "convergence_status": (
            "passed_within_declared_ledger_grid_tolerances"
            if passed else "failed_declared_ledger_grid_tolerances"
        ),
        "certification_scope": "accounting_annulus_grid_independence_for_fixed_formation_mesh",
        "formation_resolution_log": reference["formation_resolution_log"],
        "runs": runs,
        "limitations": [
            "The formation-output fingerprint must be identical across accounting-grid variants, covering every planet property plus embryo, migration, merger and cap records.",
            "The embryo-formation mesh remains a separate explicit model parameter; its physical convergence and empirical calibration are not certified by this experiment.",
            "The reduced-order model still does not replace direct N-body integration or hydrodynamic disk evolution.",
        ],
    }


def _empirical_quantile(values: list[float], probability: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * probability
    low = int(math.floor(position))
    high = int(math.ceil(position))
    if low == high:
        return ordered[low]
    fraction = position - low
    return ordered[low] * (1.0 - fraction) + ordered[high] * fraction


def _quantile_profile(values: list[float]) -> dict[str, float | None]:
    return {
        "p05": _empirical_quantile(values, 0.05),
        "p25": _empirical_quantile(values, 0.25),
        "p50": _empirical_quantile(values, 0.50),
        "p75": _empirical_quantile(values, 0.75),
        "p95": _empirical_quantile(values, 0.95),
    }


def _ks_distance(left: list[float], right: list[float]) -> float | None:
    if not left or not right:
        return None
    a, b = sorted(left), sorted(right)
    support = sorted(set(a) | set(b))
    maximum = 0.0
    i = j = 0
    for value in support:
        while i < len(a) and a[i] <= value:
            i += 1
        while j < len(b) and b[j] <= value:
            j += 1
        maximum = max(maximum, abs(i / len(a) - j / len(b)))
    return maximum


def analyze_formation_mesh_sensitivity(
    *,
    root_seed: int,
    count: int,
    settings: dict[str, Any],
    formation_resolution_log_values: Iterable[float] = (0.28, 0.14, 0.07, 0.035, 0.0175),
    relative_total_mass_tolerance: float = 0.10,
    multiplicity_tv_tolerance: float = 0.10,
    distribution_ks_tolerance: float = 0.20,
) -> dict[str, Any]:
    """Compare outputs while refining the physical embryo-formation mesh.

    Unlike analyze_resolution_sensitivity, this changes formation_resolution_log,
    which changes the physical numerical discretization used to seed embryos.
    The result is a repeatable sensitivity diagnostic, not scientific convergence
    certification: it does not compare against N-body or hydrodynamic ground truth.
    """
    from .system_generation import generate_system_population

    if isinstance(root_seed, bool) or not isinstance(root_seed, int):
        raise ValueError("root_seed must be an integer")
    if isinstance(count, bool) or not isinstance(count, int) or not 2 <= count <= 50:
        raise ValueError("formation-mesh sensitivity count must be between 2 and 50")
    if not isinstance(settings, dict):
        raise ValueError("settings must be an object")
    disk_settings = settings.get("disk", {})
    limits = settings.get("limits", {})
    if not isinstance(disk_settings, dict) or not isinstance(limits, dict):
        raise ValueError("settings.disk and settings.limits must be objects")
    configured_maximum = limits.get("max_systems", 10000)
    if isinstance(configured_maximum, bool) or not isinstance(configured_maximum, int) or configured_maximum < count:
        raise ValueError("formation-mesh sensitivity count exceeds settings.limits.max_systems")

    resolutions = [float(value) for value in formation_resolution_log_values]
    if (
        len(resolutions) < 2
        or any(not math.isfinite(value) or value <= 0 for value in resolutions)
        or len(set(resolutions)) != len(resolutions)
    ):
        raise ValueError("at least two unique finite positive formation resolutions are required")

    tolerances = {
        "relative_total_planet_mass": float(relative_total_mass_tolerance),
        "multiplicity_total_variation": float(multiplicity_tv_tolerance),
        "planet_mass_ks_distance": float(distribution_ks_tolerance),
        "orbital_distance_ks_distance": float(distribution_ks_tolerance),
    }
    if any(not math.isfinite(value) or not 0.0 <= value <= 1.0 for value in tolerances.values()):
        raise ValueError("formation-mesh diagnostic tolerances must be finite and in [0, 1]")

    resolutions.sort(reverse=True)
    fixed_ledger_resolution = float(disk_settings.get("radial_resolution_log", 0.14))
    if not math.isfinite(fixed_ledger_resolution) or fixed_ledger_resolution <= 0:
        raise ValueError("disk.radial_resolution_log must be finite and positive")

    runs: list[dict[str, Any]] = []
    raw_distributions: list[dict[str, Any]] = []
    for resolution in resolutions:
        run_settings = deepcopy(settings)
        run_settings.setdefault("disk", {})["formation_resolution_log"] = resolution
        run_settings["disk"]["radial_resolution_log"] = fixed_ledger_resolution
        systems = generate_system_population(
            count=count, root_seed=root_seed, settings=run_settings
        )
        if len(systems) != count:
            raise RuntimeError(
                f"formation-mesh run generated {len(systems)} systems; expected {count}"
            )

        mass_values: list[float] = []
        orbit_values: list[float] = []
        multiplicities: list[int] = []
        records: list[dict[str, Any]] = []
        audit_passed = 0
        audit_incomplete = 0
        audit_failed = 0
        audit_unverified = 0
        capped_count = 0
        total_planet_mass = 0.0

        for system_index, system in enumerate(systems):
            planets = list(system.planets)
            multiplicities.append(len(planets))
            planet_masses = [float(planet.mass_earth) for planet in planets]
            planet_orbits = [float(planet.orbital_au) for planet in planets]
            mass_values.extend(planet_masses)
            orbit_values.extend(planet_orbits)
            system_mass = sum(planet_masses)
            total_planet_mass += system_mass
            audit: dict[str, Any] = {}
            try:
                audit = audit_system(
                    system,
                    trusted_generation_context={
                        "root_seed": root_seed,
                        "system_index": system_index,
                        "formation_settings": run_settings,
                    },
                )
                if audit["production_eligible"]:
                    audit_passed += 1
                    audit_status = "passed"
                elif not audit["embryo_mass_ledger_complete"]:
                    audit_incomplete += 1
                    audit_status = "incomplete"
                else:
                    audit_unverified += 1
                    audit_status = "unverified"
                if audit.get("resolution_cap_reported"):
                    capped_count += 1
            except Exception as exc:
                audit_failed += 1
                audit_status = "failed"
                audit_error = f"{type(exc).__name__}: {exc}"
            formation_bin_count = int(system.disk["formation_bin_count"])
            inner_edge = float(system.disk["inner_edge_au"])
            outer_edge = float(system.disk["outer_edge_au"])
            log_span = math.log(outer_edge / inner_edge)
            requested_bin_count = math.ceil(log_span / resolution)
            mesh_cap_reached = requested_bin_count > MAX_FORMATION_BINS
            effective_resolution = log_span / formation_bin_count
            record = {
                "system_id": str(system.system_id),
                "seed": int(system.seed),
                "planet_count": len(planets),
                "surviving_planet_mass_earth": system_mass,
                "formation_bin_count": formation_bin_count,
                "requested_formation_resolution_log": resolution,
                "formation_log_radial_span": log_span,
                "effective_formation_resolution_log": effective_resolution,
                "formation_mesh_resolution_cap_reached": mesh_cap_reached,
                "embryo_count": int(system.disk["embryo_count"]),
                "audit_status": audit_status,
                "production_replay_verified": bool(audit.get("production_eligible", False)),
            }
            if audit_status == "failed":
                record["audit_error"] = audit_error
            records.append(record)

        counts: dict[str, int] = {}
        for multiplicity in multiplicities:
            key = str(multiplicity)
            counts[key] = counts.get(key, 0) + 1
        run = {
            "formation_resolution_log": resolution,
            "ledger_resolution_log": fixed_ledger_resolution,
            "system_count": len(systems),
            "zero_planet_system_count": sum(value == 0 for value in multiplicities),
            "zero_planet_fraction": sum(value == 0 for value in multiplicities) / len(systems),
            "planet_count_total": len(mass_values),
            "planet_count_mean_per_system": sum(multiplicities) / len(multiplicities),
            "planet_count_distribution_system_weighted": dict(sorted(counts.items(), key=lambda row: int(row[0]))),
            "total_surviving_planet_mass_earth": total_planet_mass,
            "planet_mass_earth_quantiles": _quantile_profile(mass_values),
            "orbital_distance_au_quantiles": _quantile_profile(orbit_values),
            "planet_mass_sample_count": len(mass_values),
            "orbital_distance_sample_count": len(orbit_values),
            "audit_passed_system_count": audit_passed,
            "audit_incomplete_system_count": audit_incomplete,
            "audit_failed_system_count": audit_failed,
            "audit_unverified_system_count": audit_unverified,
            "resolution_capped_system_count": capped_count,
            "formation_mesh_resolution_cap_reached_system_count": sum(
                bool(record["formation_mesh_resolution_cap_reached"]) for record in records
            ),
            "systems": records,
        }
        runs.append(run)
        raw_distributions.append({
            "planet_masses": mass_values,
            "orbital_distances": orbit_values,
        })

    reference = runs[-1]
    reference_distributions = raw_distributions[-1]
    reference_counts = reference["planet_count_distribution_system_weighted"]
    all_multiplicities = sorted({
        int(key)
        for run in runs
        for key in run["planet_count_distribution_system_weighted"]
    })
    for index, row in enumerate(runs):
        distribution = row["planet_count_distribution_system_weighted"]
        tv_distance = 0.5 * sum(
            abs(
                distribution.get(str(multiplicity), 0) / count
                - reference_counts.get(str(multiplicity), 0) / count
            )
            for multiplicity in all_multiplicities
        )
        reference_mass = reference["total_surviving_planet_mass_earth"]
        mass_delta = (
            abs(row["total_surviving_planet_mass_earth"] - reference_mass) / reference_mass
            if reference_mass > 0.0
            else (0.0 if row["total_surviving_planet_mass_earth"] == 0.0 else 1.0)
        )
        comparison = {
            "relative_total_planet_mass_delta_to_finest": mass_delta,
            "zero_planet_fraction_abs_delta_to_finest": abs(
                row["zero_planet_fraction"] - reference["zero_planet_fraction"]
            ),
            "planet_count_distribution_total_variation_distance": tv_distance,
            "planet_mass_ks_distance_to_finest": _ks_distance(
                raw_distributions[index]["planet_masses"],
                reference_distributions["planet_masses"],
            ),
            "orbital_distance_ks_distance_to_finest": _ks_distance(
                raw_distributions[index]["orbital_distances"],
                reference_distributions["orbital_distances"],
            ),
        }
        checks = [
            mass_delta <= tolerances["relative_total_planet_mass"],
            tv_distance <= tolerances["multiplicity_total_variation"],
        ]
        for metric in (
            "planet_mass_ks_distance_to_finest",
            "orbital_distance_ks_distance_to_finest",
        ):
            value = comparison[metric]
            tolerance_key = metric.replace("_to_finest", "")
            tolerance = tolerances.get(tolerance_key, tolerances["planet_mass_ks_distance"])
            checks.append(value is not None and value <= tolerance)
        checks.append(
            row["formation_mesh_resolution_cap_reached_system_count"] == 0
        )
        row["comparison_to_finest_mesh"] = comparison
        row["within_declared_diagnostic_tolerances"] = all(checks)
        row["is_finest_reference_mesh"] = (
            index == len(runs) - 1
        )

    configuration_payload = {
        "settings": settings,
        "root_seed": root_seed,
        "requested_system_count": count,
        "formation_resolution_log_values": resolutions,
        "diagnostic_tolerances": tolerances,
        "fixed_ledger_resolution_log": fixed_ledger_resolution,
    }
    configuration_sha256 = hashlib.sha256(
        json.dumps(
            configuration_payload, sort_keys=True, separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()

    return {
        "schema_version": "1.0",
        "analysis_type": "formation_mesh_sensitivity",
        "formation_model": "reduced_order_disk_growth_v2",
        "configuration_sha256": configuration_sha256,
        "tested_formation_resolution_log_values": resolutions,
        "execution_profile": "bounded_diagnostic_preview",
        "production_generation": False,
        "root_seed": root_seed,
        "requested_system_count": count,
        "formation_resolution_order": "coarse_to_fine",
        "fixed_ledger_resolution_log": fixed_ledger_resolution,
        "finest_formation_resolution_log": reference["formation_resolution_log"],
        "diagnostic_tolerances": tolerances,
        "diagnostic_status": (
            "all_runs_within_declared_diagnostic_tolerances"
            if all(row["within_declared_diagnostic_tolerances"] for row in runs)
            else "formation_mesh_sensitive_under_declared_diagnostics"
        ),
        "scientific_convergence_certified": False,
        "certification_scope": "formation_mesh_sensitivity_diagnostic_only",
        "runs": runs,
        "limitations": [
            "The physical embryo-formation mesh changes the numerical formation calculation; this experiment reports sensitivity and is not a proof of physical convergence.",
            "The finest tested mesh is not treated as ground truth; all comparisons are relative to the selected finest mesh in this finite test set.",
            "A requested formation resolution that exceeds the 256-bin implementation cap is reported as capped and cannot pass the diagnostic tolerance gate.",
            "Formation outcomes still use reduced-order growth, migration and mutual-Hill merger screening, not hydrodynamic disk evolution or direct N-body integration.",
            "A scientific convergence claim requires independent physical benchmarks, uncertainty propagation and external review.",
        ],
    }
