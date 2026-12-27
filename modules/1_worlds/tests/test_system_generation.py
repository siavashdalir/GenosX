from module1_world_engine.system_generation import generate_system_population


def test_system_population_is_deterministic_and_bounded():
    settings = {
        "limits": {"max_systems": 10},
        "star": {"mass_solar_min": 0.8, "mass_solar_max": 1.2},
        "disk": {"mass_ratio_min": 0.01, "mass_ratio_max": 0.05},
        "population": {"planets_min": 3, "planets_max": 6,
                       "inner_orbit_au": 0.1, "outer_orbit_au": 8.0},
    }
    first = generate_system_population(count=4, root_seed=1234, settings=settings)
    second = generate_system_population(count=4, root_seed=1234, settings=settings)
    assert [x.to_dict() for x in first] == [x.to_dict() for x in second]
    assert len(first) == 4
    assert all(1 <= len(x.planets) <= 6 for x in first)
    for system in first:
        orbits = [p.orbital_au for p in system.planets]
        assert orbits == sorted(orbits)
        assert all(p.mass_earth > 0 and p.radius_earth > 0 for p in system.planets)


def test_system_seed_changes_population():
    settings = {"population": {"planets_min": 2, "planets_max": 2}}
    a = generate_system_population(count=1, root_seed=1, settings=settings)[0]
    b = generate_system_population(count=1, root_seed=2, settings=settings)[0]
    assert a.to_dict() != b.to_dict()
