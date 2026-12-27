"""Conservation-oriented formation audit for EV-02."""
from __future__ import annotations

from typing import Any


def audit_system(system: Any, *, relative_tolerance: float = 1e-9) -> dict[str, Any]:
    """Audit solid inventory, embryo/planet mass accounting and orbit invariants.

    Current model makes every retained annulus' grown mass an embryo and
    merger screening sums adjacent masses. The difference between total disk
    solids and embryo mass is unaccreted material and is reported separately.
    """
    disk_solids = float(system.disk["solid_mass_earth"])
    embryo_mass = sum(
        float(event.get("embryo_mass_earth", 0.0))
        for event in system.formation_events
    )
    # Existing generator currently does not write per-annulus embryo creation
    # events, so derive embryo total from merger/planet products is not safe.
    # Report the missing accounting as an explicit audit limitation.
    planet_mass = sum(float(p.mass_earth) for p in system.planets)
    if not (disk_solids >= 0 and planet_mass >= 0):
        raise ValueError("negative disk or planet mass")
    if any(p.orbital_au <= 0 or p.mass_earth <= 0 or p.radius_earth <= 0 for p in system.planets):
        raise ValueError("planet physical invariants failed")
    orbits = [p.orbital_au for p in system.planets]
    if orbits != sorted(orbits):
        raise ValueError("planet orbital ordering invariant failed")
    accounted_ratio = planet_mass / disk_solids if disk_solids else 0.0
    return {
        "system_id": system.system_id,
        "disk_solid_mass_earth": disk_solids,
        "surviving_planet_mass_earth": planet_mass,
        "surviving_to_initial_solid_fraction": accounted_ratio,
        "orbit_ordered": True,
        "positive_mass_radius_orbits": True,
        "embryo_mass_ledger_complete": False,
        "limitations": [
            "The current generator does not expose per-annulus unaccreted and embryo mass ledgers.",
            "This audit cannot certify exact mass conservation until those ledgers are emitted by the generator.",
        ],
    }
