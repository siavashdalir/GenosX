"""Conservation-oriented formation audit for EV-02."""
from __future__ import annotations

from typing import Any
import math


def audit_system(system: Any, *, relative_tolerance: float = 1e-9) -> dict[str, Any]:
    """Audit solid inventory, embryo/planet mass accounting and orbit invariants.

    Current model makes every retained annulus' grown mass an embryo and
    merger screening sums adjacent masses. The difference between total disk
    solids and embryo mass is unaccreted material and is reported separately.
    """
    disk_solids = float(system.disk["solid_mass_earth"])
    if relative_tolerance < 0:
        raise ValueError("relative_tolerance cannot be negative")
    budget_events = [
        event for event in system.formation_events
        if event.get("event_type") == "SOLID_MASS_BUDGET"
    ]
    if len(budget_events) != 1:
        raise ValueError("exactly one SOLID_MASS_BUDGET event is required")
    budget = budget_events[0]
    embryo_mass = float(budget["embryo_mass_before_mergers_earth"])
    unaccreted = float(budget["unaccreted_local_solids_earth"])
    unprocessed = float(budget["unprocessed_or_unresolved_solids_earth"])
    mass_residual = disk_solids - embryo_mass - unaccreted - unprocessed
    recorded_merger_residual = float(budget["merger_mass_residual_earth"])
    merger_residual = embryo_mass - float(budget["surviving_planet_mass_earth"])
    if not math.isclose(merger_residual, recorded_merger_residual, rel_tol=relative_tolerance, abs_tol=1e-10):
        raise ValueError("recorded merger mass residual does not match recomputed residual")
    planet_mass = sum(float(p.mass_earth) for p in system.planets)
    if not (math.isfinite(disk_solids) and math.isfinite(planet_mass)) or disk_solids < 0 or planet_mass < 0:
        raise ValueError("disk or planet mass must be finite and non-negative")
    if any(
        not all(math.isfinite(value) and value > 0 for value in (p.orbital_au, p.mass_earth, p.radius_earth))
        for p in system.planets
    ):
        raise ValueError("planet physical invariants failed")
    orbits = [p.orbital_au for p in system.planets]
    if orbits != sorted(orbits):
        raise ValueError("planet orbital ordering invariant failed")
    accounted_ratio = planet_mass / disk_solids if disk_solids else 0.0
    if abs(mass_residual) > max(1e-10, disk_solids * relative_tolerance):
        raise ValueError(f"solid mass budget residual too large: {mass_residual}")
    if abs(merger_residual) > max(1e-10, embryo_mass * relative_tolerance):
        raise ValueError(f"merger mass residual too large: {merger_residual}")
    return {
        "system_id": system.system_id,
        "disk_solid_mass_earth": disk_solids,
        "surviving_planet_mass_earth": planet_mass,
        "embryo_mass_before_mergers_earth": embryo_mass,
        "unaccreted_local_solids_earth": unaccreted,
        "unprocessed_or_unresolved_solids_earth": unprocessed,
        "solid_mass_budget_residual_earth": mass_residual,
        "merger_mass_residual_earth": merger_residual,
        "surviving_to_initial_solid_fraction": accounted_ratio,
        "orbit_ordered": True,
        "positive_mass_radius_orbits": True,
        "embryo_mass_ledger_complete": bool(budget["mass_accounting_complete"]),
        "resolution_cap_reported": any(
            event.get("event_type") == "EMBRYO_RESOLUTION_CAP_REACHED"
            for event in system.formation_events
        ),
        "limitations": ([] if budget["mass_accounting_complete"] else [
            "Embryo resolution cap reached; unprocessed solid inventory is reported separately."
        ]),
    }
