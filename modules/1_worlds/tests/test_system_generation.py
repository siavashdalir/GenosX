from __future__ import annotations

from module1_world_engine.system_generation import generate_planetary_system, generate_system_population


def settings(*, disk_ratio: float = 0.03) -> dict:
    return {
        "limits": {"max_systems": 10},
        "star": {"mass_solar_min": 0.8, "mass_solar_max": 1.2},
        "disk": {
            "mass_ratio_min": disk_ratio,
            "mass_ratio_max": disk_ratio,
            "dust_to_gas_ratio": 0.01,
            "characteristic_radius_median_au": 50.0,
            "characteristic_radius_log_sigma": 0.0,
            "characteristic_radius_min_au": 50.0,
            "characteristic_radius_max_au": 50.0,
            "lifetime_median_myr": 3.0,
            "lifetime_log_sigma": 0.0,
            "lifetime_min_myr": 3.0,
            "lifetime_max_myr": 3.0,
        },
        "population": {"migration_log_sigma": 0.08},
    }


def test_system_population_is_deterministic_and_has_emergent_counts():
    first = generate_system_population(count=4, root_seed=1234, settings=settings())
    second = generate_system_population(count=4, root_seed=1234, settings=settings())
    assert [x.to_dict() for x in first] == [x.to_dict() for x in second]
    assert len(first) == 4
    for system in first:
        orbits = [p.orbital_au for p in system.planets]
        assert orbits == sorted(orbits)
        assert all(p.mass_earth > 0 and p.radius_earth > 0 for p in system.planets)
        assert system.disk["surviving_planet_count"] == len(system.planets)
        assert system.disk["embryo_count"] >= len(system.planets)


def test_system_seed_changes_population():
    a = generate_system_population(count=1, root_seed=1, settings=settings())[0]
    b = generate_system_population(count=1, root_seed=2, settings=settings())[0]
    assert a.to_dict() != b.to_dict()


def test_disk_solid_inventory_changes_emergent_planet_count():
    low = generate_planetary_system(root_seed=77, system_index=0, settings=settings(disk_ratio=1e-8))
    high = generate_planetary_system(root_seed=77, system_index=0, settings=settings(disk_ratio=0.1))
    assert high.disk["solid_mass_earth"] > low.disk["solid_mass_earth"]
    assert len(high.planets) > len(low.planets)


def test_legacy_planet_count_bounds_are_rejected():
    config = settings()
    config["population"]["planets_min"] = 3
    config["population"]["planets_max"] = 8
    try:
        generate_planetary_system(root_seed=1, system_index=0, settings=config)
    except ValueError as exc:
        assert "Fixed population" in str(exc)
    else:
        raise AssertionError("fixed planet-count bounds must be rejected")



def test_formation_mass_ledger_accounts_for_embryos_unaccreted_solids_and_mergers():
    from module1_world_engine.ensemble_audit import audit_system

    system = generate_planetary_system(
        root_seed=912, system_index=0, settings=settings(disk_ratio=0.03)
    )
    audit = audit_system(system)
    assert abs(audit["solid_mass_budget_residual_earth"]) < 1e-7
    assert abs(audit["merger_mass_residual_earth"]) < 1e-7
    assert audit["embryo_mass_ledger_complete"] is True
    assert audit["unaccreted_local_solids_earth"] >= 0
    assert audit["unprocessed_or_unresolved_solids_earth"] >= 0


def test_zero_planet_system_is_a_valid_population_outcome():
    system = generate_planetary_system(
        root_seed=77, system_index=0, settings=settings(disk_ratio=1e-8)
    )
    assert len(system.planets) == 0
    from module1_world_engine.ensemble_audit import audit_system
    result = audit_system(system)
    assert result["positive_mass_radius_orbits"] is True
    assert result["surviving_planet_mass_earth"] == 0
