"""Ledger-grid independence tests for the reduced-order formation model.

The embryo-formation mesh is a separate, explicit model resolution. This module
varies the reporting/accounting annulus mesh while keeping physical embryo seeds
fixed, then applies declared tolerances. It does not claim convergence of the
formation physics or the selected embryo mesh.
"""
from __future__ import annotations

from copy import deepcopy
import math
from typing import Any, Iterable

from .ensemble_audit import audit_system
from .system_generation import generate_planetary_system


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
        audit = audit_system(system)
        masses = [float(planet.mass_earth) for planet in system.planets]
        orbits = sorted(float(planet.orbital_au) for planet in system.planets)
        runs.append({
            "radial_resolution_log": resolution,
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
        row["ledger_grid_independence_pass"] = (
            mass_delta <= tolerance and count_delta <= planet_count_tolerance
            and row["mass_accounting_complete"] and not row["resolution_cap_reported"]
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
            "This verifies that changing the accounting annulus grid does not change embryo seeds, migration, mergers, planet count or planet mass.",
            "The embryo-formation mesh remains a separate explicit model parameter; its physical convergence and empirical calibration are not certified by this experiment.",
            "The reduced-order model still does not replace direct N-body integration or hydrodynamic disk evolution.",
        ],
    }
