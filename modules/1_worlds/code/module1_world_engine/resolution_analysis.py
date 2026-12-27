"""Deterministic radial-resolution sensitivity experiments for EV-02.

This measures numerical sensitivity of the reduced-order disk discretization.
It does not certify physical convergence or replace N-body/hydrodynamic models.
"""
from __future__ import annotations

from copy import deepcopy
import math
from typing import Any, Iterable

from .ensemble_audit import audit_system
from .system_generation import generate_planetary_system


def analyze_resolution_sensitivity(
    *,
    root_seed: int,
    system_index: int,
    settings: dict[str, Any],
    radial_resolution_log_values: Iterable[float] = (0.28, 0.14, 0.07),
) -> dict[str, Any]:
    """Run the same seeded system at multiple disk radial resolutions."""
    resolutions = [float(value) for value in radial_resolution_log_values]
    if len(resolutions) < 2 or any(not math.isfinite(x) or x <= 0 for x in resolutions):
        raise ValueError("at least two finite positive radial resolutions are required")
    if len(set(resolutions)) != len(resolutions):
        raise ValueError("radial resolution values must be unique")
    # Smaller logarithmic spacing means finer radial discretization.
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
            "annulus_count": int(system.disk["annulus_count"]),
            "planet_count": len(system.planets),
            "total_surviving_planet_mass_earth": sum(masses),
            "median_orbital_au": (
                orbits[len(orbits) // 2] if len(orbits) % 2
                else ((orbits[len(orbits)//2 - 1] + orbits[len(orbits)//2]) / 2.0)
                if orbits else None
            ),
            "mass_accounting_complete": bool(audit["embryo_mass_ledger_complete"]),
            "resolution_cap_reported": bool(audit["resolution_cap_reported"]),
            "unprocessed_or_unresolved_solids_earth": float(audit["unprocessed_or_unresolved_solids_earth"]),
        })
    finest = runs[-1]
    for row in runs:
        baseline_mass = finest["total_surviving_planet_mass_earth"]
        row["relative_total_planet_mass_delta_to_finest"] = (
            abs(row["total_surviving_planet_mass_earth"] - baseline_mass) / baseline_mass
            if baseline_mass > 0 else (0.0 if row["total_surviving_planet_mass_earth"] == 0 else None)
        )
        row["planet_count_delta_to_finest"] = row["planet_count"] - finest["planet_count"]
    return {
        "schema_version": "1.0",
        "analysis_type": "radial_resolution_sensitivity",
        "root_seed": int(root_seed),
        "system_index": int(system_index),
        "system_id": f"system_{system_index + 1:04d}",
        "resolution_order": "coarse_to_fine",
        "finest_resolution_log": finest["radial_resolution_log"],
        "runs": runs,
        "convergence_status": "measured_not_certified",
        "limitations": [
            "This is a sensitivity experiment over a reduced-order annulus discretization, not proof of physical convergence.",
            "The same root seed is used at every resolution; changed annulus boundaries alter discretized growth and may change the emergent population.",
            "Results do not replace direct N-body integration, hydrodynamic disk evolution or calibration against observed systems.",
        ],
    }
