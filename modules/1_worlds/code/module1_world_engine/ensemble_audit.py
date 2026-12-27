"""Independent conservation and invariant audit for EV-02 and EV-03."""
from __future__ import annotations

from typing import Any
import math


def _finite_nonnegative(value: Any, field: str) -> float:
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{field} must be finite and non-negative")
    return number


def audit_system(system: Any, *, relative_tolerance: float = 1e-9) -> dict[str, Any]:
    """Reconcile each annulus independently, then verify merger and orbit invariants."""
    disk_solids = _finite_nonnegative(system.disk["solid_mass_earth"], "disk solid mass")
    if relative_tolerance < 0:
        raise ValueError("relative_tolerance cannot be negative")
    budget_events = [
        event for event in system.formation_events
        if event.get("event_type") == "SOLID_MASS_BUDGET"
    ]
    if len(budget_events) != 1:
        raise ValueError("exactly one SOLID_MASS_BUDGET event is required")
    budget = budget_events[0]
    ledger = [
        event for event in system.formation_events
        if event.get("event_type") == "ANNULUS_MASS_ACCOUNTING"
    ]
    expected_annuli = int(budget["annulus_count"])
    if len(ledger) != expected_annuli or int(budget["ledger_annulus_count"]) != len(ledger):
        raise ValueError("per-annulus mass ledger is incomplete")
    indices = [int(row["annulus_index"]) for row in ledger]
    if sorted(indices) != list(range(expected_annuli)) or len(set(indices)) != len(indices):
        raise ValueError("per-annulus mass ledger indices are missing or duplicated")

    ledger_input = 0.0
    embryo_mass = 0.0
    unaccreted = 0.0
    unprocessed = 0.0
    for row in ledger:
        source = _finite_nonnegative(row["annulus_solid_mass_earth"], "annulus source mass")
        embryo = _finite_nonnegative(row["embryo_mass_earth"], "annulus embryo mass")
        leftover = _finite_nonnegative(row["unaccreted_local_solids_earth"], "annulus unaccreted mass")
        unresolved = _finite_nonnegative(
            row["unprocessed_or_unresolved_solids_earth"], "annulus unresolved mass"
        )
        row_residual = source - embryo - leftover - unresolved
        if abs(row_residual) > max(1e-10, source * relative_tolerance):
            raise ValueError(f"annulus {row['annulus_index']} mass ledger does not reconcile")
        ledger_input += source
        embryo_mass += embryo
        unaccreted += leftover
        unprocessed += unresolved

    disk_residual = disk_solids - ledger_input
    if abs(disk_residual) > max(1e-10, disk_solids * relative_tolerance):
        raise ValueError(f"disk-to-annulus mass residual too large: {disk_residual}")
    if not math.isclose(ledger_input, float(budget["annulus_input_mass_earth"]),
                        rel_tol=relative_tolerance, abs_tol=1e-10):
        raise ValueError("budget annulus input does not match independent ledger sum")
    for key, actual in (
        ("embryo_mass_before_mergers_earth", embryo_mass),
        ("unaccreted_local_solids_earth", unaccreted),
        ("unprocessed_or_unresolved_solids_earth", unprocessed),
    ):
        recorded = float(budget[key])
        if not math.isclose(actual, recorded, rel_tol=relative_tolerance, abs_tol=1e-10):
            raise ValueError(f"budget {key} does not match independent ledger sum")

    planet_mass = sum(_finite_nonnegative(p.mass_earth, "planet mass") for p in system.planets)
    if any(
        not all(math.isfinite(value) and value > 0 for value in (p.orbital_au, p.mass_earth, p.radius_earth))
        for p in system.planets
    ):
        raise ValueError("planet physical invariants failed")
    orbits = [p.orbital_au for p in system.planets]
    if orbits != sorted(orbits):
        raise ValueError("planet orbital ordering invariant failed")

    recorded_merger_residual = float(budget["merger_mass_residual_earth"])
    merger_residual = embryo_mass - planet_mass
    if not math.isclose(merger_residual, recorded_merger_residual,
                        rel_tol=relative_tolerance, abs_tol=1e-10):
        raise ValueError("recorded merger residual does not match independently summed masses")
    if abs(merger_residual) > max(1e-10, embryo_mass * relative_tolerance):
        raise ValueError(f"merger mass residual too large: {merger_residual}")

    cap_reported = any(
        event.get("event_type") == "EMBRYO_RESOLUTION_CAP_REACHED"
        for event in system.formation_events
    )
    complete = bool(budget["mass_accounting_complete"]) and not cap_reported and unprocessed <= max(
        1e-10, disk_solids * relative_tolerance
    )
    return {
        "system_id": system.system_id,
        "disk_solid_mass_earth": disk_solids,
        "annulus_input_mass_earth": ledger_input,
        "surviving_planet_mass_earth": planet_mass,
        "embryo_mass_before_mergers_earth": embryo_mass,
        "unaccreted_local_solids_earth": unaccreted,
        "unprocessed_or_unresolved_solids_earth": unprocessed,
        "disk_to_annulus_mass_residual_earth": disk_residual,
        "solid_mass_budget_residual_earth": disk_residual,
        "merger_mass_residual_earth": merger_residual,
        "surviving_to_initial_solid_fraction": planet_mass / disk_solids if disk_solids else 0.0,
        "orbit_ordered": True,
        "positive_mass_radius_orbits": True,
        "annulus_ledger_complete": len(ledger) == expected_annuli,
        "embryo_mass_ledger_complete": complete,
        "resolution_cap_reported": cap_reported,
        "limitations": ([] if complete else [
            "Resolution cap or unresolved annulus inventory prevents a production-complete audit."
        ]),
    }
