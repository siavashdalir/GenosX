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


def test_per_annulus_mass_ledger_is_independently_reconciled_and_tamper_evident():
    from dataclasses import replace
    import pytest
    from module1_world_engine.ensemble_audit import audit_system

    system = generate_planetary_system(root_seed=912, system_index=0, settings=settings())
    ledger = [dict(row) for row in system.formation_events if row.get("event_type") == "ANNULUS_MASS_ACCOUNTING"]
    assert ledger
    for row in ledger:
        assert row["annulus_solid_mass_earth"] == pytest.approx(
            row["embryo_mass_earth"]
            + row["unaccreted_local_solids_earth"]
            + row["unprocessed_or_unresolved_solids_earth"]
        )
    events = [dict(row) for row in system.formation_events]
    target = next(row for row in events if row.get("event_type") == "ANNULUS_MASS_ACCOUNTING")
    target["annulus_solid_mass_earth"] += 1.0
    corrupted = replace(system, formation_events=tuple(events))
    with pytest.raises(ValueError, match="source mass"):
        audit_system(corrupted)


def test_snow_line_enhancement_redistributes_fixed_solid_inventory():
    import pytest
    from module1_world_engine.system_generation import generate_planetary_system

    low_settings = settings()
    low_settings["disk"]["snow_line_solid_enhancement"] = 1.0
    high_settings = settings()
    high_settings["disk"]["snow_line_solid_enhancement"] = 4.0
    low = generate_planetary_system(root_seed=331, system_index=0, settings=low_settings)
    high = generate_planetary_system(root_seed=331, system_index=0, settings=high_settings)

    def outer_fraction(system):
        ledger = [x for x in system.formation_events if x.get("event_type") == "ANNULUS_MASS_ACCOUNTING"]
        outer = sum(x["annulus_solid_mass_earth"] for x in ledger
                    if x["annulus_midpoint_au"] >= system.disk["snow_line_au"])
        return outer / system.disk["solid_mass_earth"]

    assert high.disk["solid_mass_earth"] == pytest.approx(low.disk["solid_mass_earth"])
    assert outer_fraction(high) > outer_fraction(low)


def test_resolution_cap_is_explicit_and_audit_marks_system_incomplete():
    from module1_world_engine.ensemble_audit import audit_system

    config = settings()
    config["disk"]["max_embryos"] = 1
    system = generate_planetary_system(root_seed=781, system_index=0, settings=config)
    audit = audit_system(system)
    assert audit["resolution_cap_reported"] is True
    assert audit["embryo_mass_ledger_complete"] is False
    assert audit["unprocessed_or_unresolved_solids_earth"] > 0



def test_resolution_sensitivity_is_reproducible_and_reports_convergence_deltas():
    from module1_world_engine.resolution_analysis import analyze_resolution_sensitivity

    args = dict(
        root_seed=445, system_index=0, settings=settings(),
        radial_resolution_log_values=(0.28, 0.14, 0.07),
    )
    first = analyze_resolution_sensitivity(**args)
    second = analyze_resolution_sensitivity(**args)
    assert first == second
    assert first["convergence_status"] == "passed_within_declared_ledger_grid_tolerances"
    assert first["certification_scope"] == "accounting_annulus_grid_independence_for_fixed_formation_mesh"
    assert first["convergence_tolerances"]["relative_total_planet_mass"] == 0.01
    assert all(row["same_formation_output_as_finest"] for row in first["runs"])
    assert len({row["formation_output_sha256"] for row in first["runs"]}) == 1
    assert all(row["ledger_grid_independence_pass"] for row in first["runs"])
    assert [row["radial_resolution_log"] for row in first["runs"]] == [0.28, 0.14, 0.07]
    assert all(row["annulus_count"] > 0 for row in first["runs"])
    assert first["runs"][-1]["relative_total_planet_mass_delta_to_finest"] == 0.0
    assert first["runs"][-1]["planet_count_delta_to_finest"] == 0
    assert all(row["mass_accounting_complete"] for row in first["runs"])


def test_ev02_replays_merger_ancestry_and_rejects_mass_rearrangements():
    from dataclasses import replace
    import math
    import pytest
    from module1_world_engine.ensemble_audit import audit_system

    system = generate_planetary_system(root_seed=912, system_index=0, settings=settings())
    assert len(system.planets) >= 2
    assert any(event.get("event_type") == "EMBRYO_MERGER_SCREEN"
               for event in system.formation_events)

    collapsed = replace(
        system.planets[0],
        planet_id="forged_single_planet",
        mass_earth=sum(planet.mass_earth for planet in system.planets),
    )
    with pytest.raises(ValueError):
        audit_system(replace(system, planets=(collapsed,)))

    planets = list(system.planets)
    delta = min(planets[0].mass_earth, planets[1].mass_earth) / 10.0
    for planet_index, sign in ((0, 1.0), (1, -1.0)):
        planet = planets[planet_index]
        forged_mass = planet.mass_earth + sign * delta
        forged_radius = max(0.05, forged_mass ** planet.radius_mass_exponent)
        forged_pressure = max(
            1e-6,
            min(
                1000.0,
                planet.atmosphere_pressure_factor * (forged_mass ** 0.25)
                / max(
                    0.5,
                    math.sqrt(system.star["luminosity_solar"])
                    * planet.orbital_au ** 0.25,
                ),
            ),
        )
        forged_heat = max(
            0.05,
            min(
                2.0,
                0.25 + 0.30 * math.log1p(forged_mass)
                + planet.core_heat_random_component,
            ),
        )
        planets[planet_index] = replace(
            planet,
            mass_earth=forged_mass,
            radius_earth=forged_radius,
            atm_pressure_atm=forged_pressure,
            core_heat_index=forged_heat,
            formation_mass_fraction=min(
                1.0, forged_mass / system.disk["solid_mass_earth"]
            ),
        )
    with pytest.raises(ValueError, match="ancestry mass"):
        audit_system(replace(system, planets=tuple(planets)))

    duplicate_id = list(system.planets)
    duplicate_id[1] = replace(duplicate_id[1], planet_id=duplicate_id[0].planet_id)
    with pytest.raises(ValueError, match="planet IDs must be unique"):
        audit_system(replace(system, planets=tuple(duplicate_id)))

    duplicate_orbit = list(system.planets)
    duplicate_orbit[1] = replace(duplicate_orbit[1], orbital_au=duplicate_orbit[0].orbital_au)
    with pytest.raises(ValueError):
        audit_system(replace(system, planets=tuple(duplicate_orbit)))

    events_without_mergers = tuple(
        event for event in system.formation_events
        if event.get("event_type") != "EMBRYO_MERGER_SCREEN"
    )
    with pytest.raises(ValueError):
        audit_system(replace(system, formation_events=events_without_mergers))

    events_without_embryos = tuple(
        event for event in system.formation_events
        if event.get("event_type") != "LOCAL_ANNULUS_EMBRYO_GROWTH"
    )
    with pytest.raises(ValueError, match="embryo growth events"):
        audit_system(replace(system, formation_events=events_without_embryos))

    events_without_migrations = tuple(
        event for event in system.formation_events
        if event.get("event_type") != "REDUCED_ORDER_DISK_MIGRATION"
    )
    with pytest.raises(ValueError, match="exactly one migration record"):
        audit_system(replace(system, formation_events=events_without_migrations))

    events_without_embryos_or_migrations = tuple(
        event for event in system.formation_events
        if event.get("event_type") not in {
            "LOCAL_ANNULUS_EMBRYO_GROWTH",
            "REDUCED_ORDER_DISK_MIGRATION",
        }
    )
    with pytest.raises(ValueError):
        audit_system(replace(system, formation_events=events_without_embryos_or_migrations))


def test_ev02_recomputes_disk_inventory_and_rejects_coordinated_scaling():
    from dataclasses import replace
    import pytest
    from module1_world_engine.ensemble_audit import audit_system

    system = generate_planetary_system(root_seed=912, system_index=0, settings=settings())
    forged_disk = dict(system.disk)
    forged_disk["solid_mass_earth"] *= 2.0
    events = [dict(event) for event in system.formation_events]
    mass_fields = (
        "initial_solid_mass_earth",
        "embryo_mass_before_mergers_earth",
        "surviving_planet_mass_earth",
        "unaccreted_local_solids_earth",
        "unprocessed_or_unresolved_solids_earth",
        "annulus_input_mass_earth",
        "annulus_ledger_residual_earth",
        "merger_mass_residual_earth",
    )
    for event in events:
        event_type = event.get("event_type")
        if event_type == "SOLID_MASS_BUDGET":
            for field in mass_fields:
                event[field] *= 2.0
        elif event_type == "DISK_INITIAL_CONDITIONS":
            event["disk_solid_mass_earth"] *= 2.0
        elif event_type == "ANNULUS_MASS_ACCOUNTING":
            for field in (
                "annulus_solid_mass_earth", "embryo_mass_earth",
                "unaccreted_local_solids_earth", "unprocessed_or_unresolved_solids_earth",
            ):
                event[field] *= 2.0
        elif event_type == "LOCAL_ANNULUS_EMBRYO_GROWTH":
            for field in (
                "formation_bin_source_mass_earth", "embryo_mass_earth",
                "unaccreted_local_solids_earth",
            ):
                event[field] *= 2.0
        elif event_type == "EMBRYO_MERGER_SCREEN":
            event["combined_mass_earth"] *= 2.0
    planets = tuple(
        replace(
            planet,
            mass_earth=planet.mass_earth * 2.0,
            formation_mass_fraction=min(
                1.0, (planet.mass_earth * 2.0) / forged_disk["solid_mass_earth"]
            ),
        )
        for planet in system.planets
    )
    forged = replace(
        system, disk=forged_disk, planets=planets, formation_events=tuple(events)
    )
    with pytest.raises(ValueError, match="disk solid inventory"):
        audit_system(forged)

def test_ev02_recomputes_annulus_geometry_and_rejects_removed_row():
    from dataclasses import replace
    import pytest
    from module1_world_engine.ensemble_audit import audit_system

    system = generate_planetary_system(root_seed=912, system_index=0, settings=settings())
    events = [dict(event) for event in system.formation_events]
    removed = next(event for event in events if event.get("event_type") == "ANNULUS_MASS_ACCOUNTING")
    events.remove(removed)
    budget = next(event for event in events if event.get("event_type") == "SOLID_MASS_BUDGET")
    budget["annulus_count"] -= 1
    budget["ledger_annulus_count"] -= 1
    disk = dict(system.disk)
    disk["annulus_count"] -= 1
    with pytest.raises(ValueError, match="radial geometry"):
        audit_system(replace(system, disk=disk, formation_events=tuple(events)))


def test_ev02_rejects_cap_relabelling_and_inconsistent_cap_flags():
    from dataclasses import replace
    import pytest
    from module1_world_engine.ensemble_audit import audit_system

    config = settings()
    config["disk"]["max_embryos"] = 1
    system = generate_planetary_system(root_seed=781, system_index=0, settings=config)
    events = [dict(event) for event in system.formation_events]
    row = next(
        event for event in events
        if event.get("event_type") == "ANNULUS_MASS_ACCOUNTING"
        and event.get("accounting_status") == "UNPROCESSED_AFTER_RESOLUTION_CAP"
    )
    row["accounting_status"] = "BELOW_EMBRYO_THRESHOLD"
    row["unaccreted_local_solids_earth"] = row["annulus_solid_mass_earth"]
    row["unprocessed_or_unresolved_solids_earth"] = 0.0
    events = [event for event in events if event.get("event_type") != "EMBRYO_RESOLUTION_CAP_REACHED"]
    budget = next(event for event in events if event.get("event_type") == "SOLID_MASS_BUDGET")
    budget["resolution_cap_reached"] = False
    budget["unprocessed_or_unresolved_solids_earth"] = 0.0
    budget["unaccreted_local_solids_earth"] += row["annulus_solid_mass_earth"]
    budget["mass_accounting_complete"] = True
    with pytest.raises(ValueError, match="accounting status"):
        audit_system(replace(system, formation_events=tuple(events)))


def test_ev02_rejects_string_boolean_and_tampered_surviving_mass():
    from dataclasses import replace
    import pytest
    from module1_world_engine.ensemble_audit import audit_system

    system = generate_planetary_system(root_seed=912, system_index=0, settings=settings())
    events = [dict(event) for event in system.formation_events]
    budget = next(event for event in events if event.get("event_type") == "SOLID_MASS_BUDGET")
    budget["mass_accounting_complete"] = "false"
    with pytest.raises(ValueError, match="must be a boolean"):
        audit_system(replace(system, formation_events=tuple(events)))

    events = [dict(event) for event in system.formation_events]
    budget = next(event for event in events if event.get("event_type") == "SOLID_MASS_BUDGET")
    budget["surviving_planet_mass_earth"] = 1e9
    with pytest.raises(ValueError, match="surviving-planet mass"):
        audit_system(replace(system, formation_events=tuple(events)))


def test_ev02_rejects_nonfinite_tolerances_and_coerced_annulus_indices():
    from dataclasses import replace
    import math
    import pytest
    from module1_world_engine.ensemble_audit import audit_system

    system = generate_planetary_system(root_seed=912, system_index=0, settings=settings())
    for tolerance in (math.nan, math.inf, -math.inf):
        with pytest.raises(ValueError):
            audit_system(system, relative_tolerance=tolerance)
    events = [dict(event) for event in system.formation_events]
    ledger = next(event for event in events if event.get("event_type") == "ANNULUS_MASS_ACCOUNTING")
    ledger["annulus_index"] = str(ledger["annulus_index"])
    with pytest.raises(ValueError, match="annulus_index must be an integer"):
        audit_system(replace(system, formation_events=tuple(events)))


def test_ev02_rejects_out_of_domain_planet_properties_and_orbits():
    from dataclasses import replace
    import math
    import pytest
    from module1_world_engine.ensemble_audit import audit_system

    system = generate_planetary_system(root_seed=912, system_index=0, settings=settings())
    assert system.planets
    mutations = (
        {"atm_pressure_atm": -1.0},
        {"core_heat_index": math.nan},
        {"radius_earth": 1e6},
        {"formation_mass_fraction": 7.0},
        {"orbital_au": 1e9},
    )
    for changes in mutations:
        planets = list(system.planets)
        planets[0] = replace(planets[0], **changes)
        with pytest.raises(ValueError):
            audit_system(replace(system, planets=tuple(planets)))


def test_direct_system_runner_blocks_world_generation_without_signed_review(tmp_path):
    import pytest
    from genosx_core.executor import CapabilityExecutionError
    from module1_world_engine.system_runner import generate_systems

    output = tmp_path / "production"
    with pytest.raises(CapabilityExecutionError, match="production-readiness approval"):
        generate_systems({}, output, module0_data_dir=tmp_path)
    assert not output.exists()


def test_formation_population_is_independent_of_ledger_grid_across_50_systems():
    import json
    import pytest

    resolutions = (0.28, 0.14, 0.07, 0.035)
    reference = None
    for resolution in resolutions:
        config = settings()
        config["limits"]["max_systems"] = 50
        config["disk"]["radial_resolution_log"] = resolution
        systems = generate_system_population(count=50, root_seed=240128, settings=config)
        observed = [
            (
                tuple(
                    json.dumps(
                        planet.to_dict(), sort_keys=True, separators=(",", ":"),
                        allow_nan=False,
                    )
                    for planet in system.planets
                ),
                tuple(
                    json.dumps(event, sort_keys=True, separators=(",", ":"), allow_nan=False)
                    for event in system.formation_events
                    if event.get("event_type") in {
                        "LOCAL_ANNULUS_EMBRYO_GROWTH",
                        "REDUCED_ORDER_DISK_MIGRATION",
                        "EMBRYO_MERGER_SCREEN",
                        "EMBRYO_RESOLUTION_CAP_REACHED",
                    }
                ),
                sum(planet.mass_earth for planet in system.planets),
            )
            for system in systems
        ]
        if reference is None:
            reference = observed
        else:
            for (planet_rows, formation_events, mass), (reference_planets, reference_events, reference_mass) in zip(observed, reference):
                assert planet_rows == reference_planets
                assert formation_events == reference_events
                assert mass == pytest.approx(reference_mass, rel=0.01, abs=1e-10)


def test_resolution_cap_exactly_at_last_and_one_before_last_formation_bin():
    from module1_world_engine.ensemble_audit import audit_system

    config = settings(disk_ratio=0.1)
    config["disk"]["minimum_embryo_mass_earth"] = 1e-12
    config["disk"]["max_embryos"] = 512
    uncapped = generate_planetary_system(root_seed=4481, system_index=0, settings=config)
    formation_bin_count = uncapped.disk["formation_bin_count"]
    assert uncapped.disk["embryo_count"] == formation_bin_count

    exactly_last_config = settings(disk_ratio=0.1)
    exactly_last_config["disk"]["minimum_embryo_mass_earth"] = 1e-12
    exactly_last_config["disk"]["max_embryos"] = uncapped.disk["embryo_count"]
    exactly_last = generate_planetary_system(
        root_seed=4481, system_index=0, settings=exactly_last_config
    )
    assert exactly_last.disk["embryo_count"] == formation_bin_count
    assert audit_system(exactly_last)["resolution_cap_reported"] is False

    one_before_config = settings(disk_ratio=0.1)
    one_before_config["disk"]["minimum_embryo_mass_earth"] = 1e-12
    one_before_config["disk"]["max_embryos"] = formation_bin_count - 1
    one_before = generate_planetary_system(
        root_seed=4481, system_index=0, settings=one_before_config
    )
    cap = next(
        event for event in one_before.formation_events
        if event.get("event_type") == "EMBRYO_RESOLUTION_CAP_REACHED"
    )
    assert cap["first_unprocessed_formation_bin_index"] == formation_bin_count - 1
    assert audit_system(one_before)["resolution_cap_reported"] is True


def test_ev02_rejects_unique_ids_orbits_and_merge_spacing_tampering():
    from dataclasses import replace
    import pytest
    from module1_world_engine.ensemble_audit import audit_system

    system = generate_planetary_system(root_seed=912, system_index=0, settings=settings())
    assert len(system.planets) > 1
    planets = list(system.planets)
    planets[1] = replace(
        planets[1],
        orbital_au=planets[0].orbital_au,
        formation_mass_fraction=planets[1].formation_mass_fraction,
    )
    with pytest.raises(ValueError):
        audit_system(replace(system, planets=tuple(planets)))


def test_ev02_schema_validates_every_strict_event_variant_and_one_field_tampering():
    import copy
    import json
    import random
    import math
    import jsonschema
    import pytest
    from dataclasses import replace
    from pathlib import Path
    from module1_world_engine.ensemble_audit import audit_system

    system = generate_planetary_system(root_seed=912, system_index=0, settings=settings())
    schema_path = (
        Path(__file__).resolve().parents[3]
        / "contracts" / "schemas" / "planetary_system_formation.schema.json"
    )
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    payload = system.to_dict()
    jsonschema.validate(payload, schema)
    audit_system(system)

    mutations = []

    def event_variant(event_type, field, transform):
        def apply():
            events = copy.deepcopy(system.formation_events)
            event = next(item for item in events if item["event_type"] == event_type)
            event[field] = transform(event[field])
            return replace(system, formation_events=tuple(events))
        mutations.append((f"{event_type}.{field}", apply))

    event_variant("SOLID_MASS_BUDGET", "annulus_ledger_residual_earth", lambda x: x + 0.25)
    event_variant("SOLID_MASS_BUDGET", "event_id", lambda x: "forged-budget-id")
    event_variant("DISK_INITIAL_CONDITIONS", "event_id", lambda x: "forged-disk-id")
    event_variant("LOCAL_ANNULUS_EMBRYO_GROWTH", "event_id", lambda x: "forged-embryo-event-id")
    event_variant("REDUCED_ORDER_DISK_MIGRATION", "event_id", lambda x: "forged-migration-id")
    event_variant("EMBRYO_MERGER_SCREEN", "event_id", lambda x: "forged-merger-id")
    event_variant("ANNULUS_MASS_ACCOUNTING", "event_id", lambda x: "forged-ledger-id")
    event_variant("DISK_INITIAL_CONDITIONS", "migration_log_sigma", lambda x: x + 0.25)
    event_variant("LOCAL_ANNULUS_EMBRYO_GROWTH", "growth_efficiency", lambda x: min(1.0, x + 0.1) if x < 0.9 else x - 0.1)
    event_variant("REDUCED_ORDER_DISK_MIGRATION", "cluster_id", lambda x: "forged-cluster")
    event_variant("REDUCED_ORDER_DISK_MIGRATION", "orbital_factor", lambda x: x * 1.25)
    event_variant("REDUCED_ORDER_DISK_MIGRATION", "model_sigma", lambda x: x + 0.25)
    event_variant("EMBRYO_MERGER_SCREEN", "input_orbits_au", lambda x: [x[0] * 1.1, x[1]])
    event_variant("EMBRYO_MERGER_SCREEN", "combined_mass_earth", lambda x: x * 1.1)
    event_variant("EMBRYO_MERGER_SCREEN", "output_orbit_au", lambda x: x * 1.1)
    event_variant("ANNULUS_MASS_ACCOUNTING", "annulus_midpoint_au", lambda x: x * 1.1)
    event_variant("ANNULUS_MASS_ACCOUNTING", "unprocessed_or_unresolved_solids_earth", lambda x: x + 0.1)

    planet_mutations = [
        ("planet_id", lambda p: {"planet_id": "renamed-without-provenance"}),
        ("mass_earth", lambda p: {"mass_earth": p.mass_earth + 0.01}),
        ("radius_earth_in_range", lambda p: {"radius_earth": p.radius_earth + 0.01}),
        ("radius_mass_exponent", lambda p: {"radius_mass_exponent": 0.30 if p.radius_mass_exponent == 0.27 else 0.27}),
        ("radius_earth", lambda p: {"radius_earth": 1e6}),
        ("orbital_au", lambda p: {"orbital_au": 1e9}),
        ("atm_pressure_in_range", lambda p: {"atm_pressure_atm": p.atm_pressure_atm * (0.99 if p.atm_pressure_atm >= 990.0 else 1.01)}),
        ("atmosphere_pressure_factor", lambda p: {"atmosphere_pressure_factor": p.atmosphere_pressure_factor * 1.25}),
        ("atm_pressure_atm", lambda p: {"atm_pressure_atm": -1.0}),
        ("core_heat_in_range", lambda p: {"core_heat_index": p.core_heat_index - 0.01 if p.core_heat_index >= 1.99 else p.core_heat_index + 0.01}),
        ("core_heat_random_component", lambda p: {"core_heat_random_component": p.core_heat_random_component * 1.25}),
        ("core_heat_index", lambda p: {"core_heat_index": math.nan}),
        ("formation_mass_fraction", lambda p: {"formation_mass_fraction": 7.0}),
        ("formation_stage", lambda p: {"formation_stage": "UNVALIDATED"}),
        ("formation_cluster_id", lambda p: {"formation_cluster_id": "unlinked-cluster"}),
    ]
    for field, mutation in planet_mutations:
        def apply(mutation=mutation):
            planets = list(system.planets)
            planets[0] = replace(planets[0], **mutation(planets[0]))
            return replace(system, planets=tuple(planets))
        mutations.append((f"planet.{field}", apply))

    def mutate_star(field, value):
        star = dict(system.star)
        star[field] = value
        return replace(system, star=star)
    mutations.extend([
        ("star.age_myr", lambda: mutate_star("age_myr", -1.0)),
        ("star.metallicity_dex", lambda: mutate_star("metallicity_dex", 2.0)),
        ("seed", lambda: replace(system, seed="912")),
    ])

    random.Random(20261228).shuffle(mutations)
    for field_name, mutation in mutations:
        forged = mutation()
        with pytest.raises(ValueError):
            audit_system(forged)

    malformed = system.to_dict()
    malformed["disk"]["migration_log_sigma"] = "0.08"
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(malformed, schema)
    malformed = system.to_dict()
    malformed["formation_events"][0]["unrecognized_unvalidated_field"] = True
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(malformed, schema)


def test_ev02_rejects_post_migration_planet_spacing_below_eight_mutual_hill():
    from dataclasses import replace
    import math
    import pytest
    from module1_world_engine.ensemble_audit import audit_system

    system = generate_planetary_system(root_seed=912, system_index=0, settings=settings())
    merger_events = [
        event for event in system.formation_events
        if event.get("event_type") == "EMBRYO_MERGER_SCREEN"
    ]
    consumed = {
        parent_id for event in merger_events
        for parent_id in event["parent_cluster_ids"]
    }
    embryo_ids = {
        event["embryo_id"] for event in system.formation_events
        if event.get("event_type") == "LOCAL_ANNULUS_EMBRYO_GROWTH"
    }
    direct_terminal_ids = embryo_ids - consumed
    pair = next(
        (
            (index, system.planets[index], system.planets[index + 1])
            for index in range(len(system.planets) - 1)
            if system.planets[index].formation_cluster_id in direct_terminal_ids
            and system.planets[index + 1].formation_cluster_id in direct_terminal_ids
        ),
        None,
    )
    assert pair is not None, "fixture seed must contain two adjacent unmerged embryos"
    index, left, right = pair
    stellar_mass = system.star["mass_solar"]
    hill_scale = (
        (left.mass_earth + right.mass_earth) / (3.0 * stellar_mass * 332946.0)
    ) ** (1.0 / 3.0)
    target_gap = 4.0 * hill_scale * left.orbital_au / (1.0 - 2.0 * hill_scale)
    target_orbit = left.orbital_au + target_gap
    assert left.orbital_au < target_orbit < right.orbital_au

    planets = list(system.planets)
    target_pressure = max(
        1e-6,
        min(
            1000.0,
            right.atmosphere_pressure_factor * (right.mass_earth ** 0.25)
            / max(
                0.5,
                math.sqrt(system.star["luminosity_solar"]) * target_orbit ** 0.25,
            ),
        ),
    )
    planets[index + 1] = replace(
        right, orbital_au=target_orbit, atm_pressure_atm=target_pressure
    )
    events = [dict(event) for event in system.formation_events]
    migration = next(
        event for event in events
        if event.get("event_type") == "REDUCED_ORDER_DISK_MIGRATION"
        and event.get("embryo_id") == right.formation_cluster_id
    )
    migration["final_orbit_au"] = target_orbit
    migration["orbital_factor"] = target_orbit / migration["initial_orbit_au"]
    forged = replace(system, planets=tuple(planets), formation_events=tuple(events))
    with pytest.raises(ValueError, match="8-mutual-Hill spacing invariant"):
        audit_system(forged)


def test_ev02_audit_result_schema_forbids_contradictory_pass_flags():
    import json
    import pytest
    import jsonschema
    from pathlib import Path
    from module1_world_engine.ensemble_audit import audit_system

    schema_path = (
        Path(__file__).resolve().parents[3]
        / "contracts" / "schemas" / "ev02_audit_result.schema.json"
    )
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    complete_system = generate_planetary_system(
        root_seed=912, system_index=0, settings=settings()
    )
    trusted_context = {
        "root_seed": 912,
        "system_index": 0,
        "formation_settings": settings(),
    }
    complete = audit_system(
        complete_system, trusted_generation_context=trusted_context
    )
    assert complete["production_eligible"] is True
    jsonschema.validate(complete, schema)

    unverified = audit_system(complete_system)
    assert unverified["status"] == "unverified"
    assert unverified["production_eligible"] is False
    jsonschema.validate(unverified, schema)

    contradictory = dict(complete, status="passed", passed=False)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(contradictory, schema)

    capped_settings = settings()
    capped_settings["disk"]["max_embryos"] = 1
    capped_system = generate_planetary_system(
        root_seed=781, system_index=0, settings=capped_settings
    )
    incomplete = audit_system(
        capped_system,
        trusted_generation_context={
            "root_seed": 781,
            "system_index": 0,
            "formation_settings": capped_settings,
        },
    )
    assert incomplete["status"] == "incomplete"
    assert incomplete["passed"] is False
    jsonschema.validate(incomplete, schema)

    forged_pass = dict(incomplete, status="passed", passed=True)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(forged_pass, schema)


def test_ev02_rejects_duplicate_orbit_after_reconciling_migration_and_pressure():
    from dataclasses import replace
    import math
    import pytest
    from module1_world_engine.ensemble_audit import audit_system

    system = generate_planetary_system(root_seed=912, system_index=0, settings=settings())
    merger_events = [
        event for event in system.formation_events
        if event.get("event_type") == "EMBRYO_MERGER_SCREEN"
    ]
    consumed = {
        parent_id for event in merger_events
        for parent_id in event["parent_cluster_ids"]
    }
    embryo_ids = {
        event["embryo_id"] for event in system.formation_events
        if event.get("event_type") == "LOCAL_ANNULUS_EMBRYO_GROWTH"
    }
    direct_terminal_ids = embryo_ids - consumed
    pair = next(
        (
            (index, system.planets[index], system.planets[index + 1])
            for index in range(len(system.planets) - 1)
            if system.planets[index].formation_cluster_id in direct_terminal_ids
            and system.planets[index + 1].formation_cluster_id in direct_terminal_ids
        ),
        None,
    )
    assert pair is not None
    index, left, right = pair
    duplicate_orbit = left.orbital_au
    pressure = max(
        1e-6,
        min(
            1000.0,
            right.atmosphere_pressure_factor * (right.mass_earth ** 0.25)
            / max(
                0.5,
                math.sqrt(system.star["luminosity_solar"]) * duplicate_orbit ** 0.25,
            ),
        ),
    )
    planets = list(system.planets)
    planets[index + 1] = replace(
        right, orbital_au=duplicate_orbit, atm_pressure_atm=pressure
    )
    events = [dict(event) for event in system.formation_events]
    migration = next(
        event for event in events
        if event.get("event_type") == "REDUCED_ORDER_DISK_MIGRATION"
        and event.get("embryo_id") == right.formation_cluster_id
    )
    migration["final_orbit_au"] = duplicate_orbit
    migration["orbital_factor"] = duplicate_orbit / migration["initial_orbit_au"]
    with pytest.raises(ValueError, match="strictly increasing"):
        audit_system(replace(system, planets=tuple(planets), formation_events=tuple(events)))


def test_ev02_rejects_planet_beyond_disk_after_reconciling_migration_and_pressure():
    from dataclasses import replace
    import math
    import pytest
    from module1_world_engine.ensemble_audit import audit_system

    system = generate_planetary_system(root_seed=912, system_index=0, settings=settings())
    merger_events = [
        event for event in system.formation_events
        if event.get("event_type") == "EMBRYO_MERGER_SCREEN"
    ]
    consumed = {
        parent_id for event in merger_events
        for parent_id in event["parent_cluster_ids"]
    }
    direct_terminal_ids = {
        event["embryo_id"] for event in system.formation_events
        if event.get("event_type") == "LOCAL_ANNULUS_EMBRYO_GROWTH"
    } - consumed
    index = next(
        i for i, planet in enumerate(system.planets)
        if planet.formation_cluster_id in direct_terminal_ids
    )
    planet = system.planets[index]
    outside_orbit = 1.0e9
    outside_pressure = max(
        1e-6,
        min(
            1000.0,
            planet.atmosphere_pressure_factor * (planet.mass_earth ** 0.25)
            / max(
                0.5,
                math.sqrt(system.star["luminosity_solar"]) * outside_orbit ** 0.25,
            ),
        ),
    )
    planets = list(system.planets)
    planets[index] = replace(
        planet, orbital_au=outside_orbit, atm_pressure_atm=outside_pressure
    )
    events = [dict(event) for event in system.formation_events]
    migration = next(
        event for event in events
        if event.get("event_type") == "REDUCED_ORDER_DISK_MIGRATION"
        and event.get("embryo_id") == planet.formation_cluster_id
    )
    migration["final_orbit_au"] = outside_orbit
    migration["orbital_factor"] = outside_orbit / migration["initial_orbit_au"]
    with pytest.raises(ValueError, match="ends outside disk radial bounds"):
        audit_system(replace(system, planets=tuple(planets), formation_events=tuple(events)))


def test_ev02_randomized_single_field_mutation_rejects_every_event_ledger_and_planet_field():
    import copy
    import random
    from dataclasses import replace
    import pytest
    from module1_world_engine.ensemble_audit import audit_system

    complete = generate_planetary_system(
        root_seed=912, system_index=0, settings=settings()
    )
    capped_settings = settings()
    capped_settings["disk"]["max_embryos"] = 1
    capped = generate_planetary_system(
        root_seed=781, system_index=0, settings=capped_settings
    )
    audit_system(complete)
    audit_system(capped)

    def tamper(value):
        if isinstance(value, bool):
            return not value
        if isinstance(value, int):
            return value + 1
        if isinstance(value, float):
            return value + 0.125
        if isinstance(value, str):
            return value + "__tampered"
        if isinstance(value, list):
            changed = copy.deepcopy(value)
            if not changed:
                return [None]
            changed[0] = tamper(changed[0])
            return changed
        return None

    probes = []
    for source_name, system in (("complete", complete), ("capped", capped)):
        for event_index, event in enumerate(system.formation_events):
            for field_name, value in event.items():
                def mutate_event(
                    system=system, event_index=event_index,
                    field_name=field_name, value=value,
                ):
                    events = copy.deepcopy(system.formation_events)
                    events[event_index][field_name] = tamper(value)
                    return replace(system, formation_events=tuple(events))
                probes.append((f"{source_name}.event[{event_index}].{field_name}", mutate_event))

        for planet_index, planet in enumerate(system.planets):
            for field_name, value in planet.to_dict().items():
                def mutate_planet(
                    system=system, planet_index=planet_index,
                    field_name=field_name, value=value,
                ):
                    planets = list(system.planets)
                    planets[planet_index] = replace(
                        planets[planet_index], **{field_name: tamper(value)}
                    )
                    return replace(system, planets=tuple(planets))
                probes.append((f"{source_name}.planet[{planet_index}].{field_name}", mutate_planet))

    random.Random(20261228).shuffle(probes)
    for field_path, mutate in probes:
        with pytest.raises(ValueError):
            audit_system(mutate())
    assert len(probes) >= 100


def test_ev02_rejects_removed_annulus_even_when_budget_counts_and_totals_are_adjusted():
    from dataclasses import replace
    import pytest
    from module1_world_engine.ensemble_audit import audit_system

    system = generate_planetary_system(root_seed=912, system_index=0, settings=settings())
    events = [dict(event) for event in system.formation_events]
    ledger = next(
        event for event in events
        if event.get("event_type") == "ANNULUS_MASS_ACCOUNTING"
    )
    removed_mass = ledger["annulus_solid_mass_earth"]
    removed_index = ledger["annulus_index"]
    events = [
        event for event in events
        if not (
            event.get("event_type") == "ANNULUS_MASS_ACCOUNTING"
            and event.get("annulus_index") == removed_index
        )
    ]
    budget = next(event for event in events if event.get("event_type") == "SOLID_MASS_BUDGET")
    budget["annulus_count"] -= 1
    budget["ledger_annulus_count"] -= 1
    budget["annulus_input_mass_earth"] -= removed_mass
    budget["annulus_ledger_residual_earth"] += removed_mass
    with pytest.raises(ValueError, match="budget annulus count disagrees with independently reconstructed"):
        audit_system(replace(system, formation_events=tuple(events)))


def test_many_seed_batches_pass_the_post_merger_spacing_audit():
    """Regression for merger children that move into the prior neighbour's gap."""
    import pytest
    from module1_world_engine.ensemble_audit import audit_system

    for root_seed, count in ((12345, 500), (222, 138), (7, 100)):
        config = settings()
        config["limits"]["max_systems"] = count
        systems = [
            generate_planetary_system(
                root_seed=root_seed, system_index=index, settings=config
            )
            for index in range(count)
        ]
        assert len(systems) == count
        failures = []
        for index, system in enumerate(systems):
            try:
                audit_system(system)
            except ValueError as exc:
                failures.append((index, system.system_id, str(exc)))
        assert failures == [], (
            f"post-merger spacing audit failed for root seed {root_seed}: "
            f"{failures[:10]}"
        )


def test_large_direct_population_generation_requires_signed_approval():
    import pytest
    from genosx_core.executor import CapabilityExecutionError
    from module1_world_engine.system_generation import generate_system_population

    config = settings()
    config["limits"]["max_systems"] = 51
    with pytest.raises(CapabilityExecutionError, match="production-readiness approval"):
        generate_system_population(count=51, root_seed=7, settings=config)


def test_population_generation_rejects_invalid_boolean_count():
    import pytest
    with pytest.raises(ValueError, match="positive integer"):
        generate_system_population(count=True, root_seed=7, settings=settings())


def test_physical_formation_mesh_sensitivity_is_deterministic_and_not_certified():
    from module1_world_engine.resolution_analysis import analyze_formation_mesh_sensitivity

    config = settings()
    config["limits"]["max_systems"] = 8
    arguments = {
        "root_seed": 22112026,
        "count": 8,
        "settings": config,
        "formation_resolution_log_values": (0.28, 0.14, 0.07),
    }
    first = analyze_formation_mesh_sensitivity(**arguments)
    second = analyze_formation_mesh_sensitivity(**arguments)

    assert first == second
    assert first["analysis_type"] == "formation_mesh_sensitivity"
    assert first["execution_profile"] == "bounded_diagnostic_preview"
    assert first["production_generation"] is False
    assert first["scientific_convergence_certified"] is False
    assert first["certification_scope"] == "formation_mesh_sensitivity_diagnostic_only"
    assert first["requested_system_count"] == 8
    assert first["formation_resolution_order"] == "coarse_to_fine"
    assert [row["formation_resolution_log"] for row in first["runs"]] == [0.28, 0.14, 0.07]
    assert all(row["system_count"] == 8 for row in first["runs"])
    assert all(row["ledger_resolution_log"] == 0.14 for row in first["runs"])
    assert all(row["zero_planet_system_count"] <= 8 for row in first["runs"])
    assert all(
        row["audit_passed_system_count"]
        + row["audit_incomplete_system_count"]
        + row["audit_failed_system_count"]
        + row["audit_unverified_system_count"] == 8
        for row in first["runs"]
    )
    assert first["runs"][-1]["is_finest_reference_mesh"] is True
    assert first["runs"][0]["is_finest_reference_mesh"] is False


def test_formation_mesh_sensitivity_reports_unverified_audits_separately(monkeypatch):
    import json
    import jsonschema
    from pathlib import Path
    import module1_world_engine.resolution_analysis as analysis_module

    original_audit = analysis_module.audit_system

    def unverified_audit(system, *, trusted_generation_context):
        result = original_audit(
            system, trusted_generation_context=trusted_generation_context
        )
        result["production_eligible"] = False
        result["passed"] = False
        return result

    monkeypatch.setattr(analysis_module, "audit_system", unverified_audit)
    config = settings()
    config["limits"]["max_systems"] = 2
    result = analysis_module.analyze_formation_mesh_sensitivity(
        root_seed=781,
        count=2,
        settings=config,
        formation_resolution_log_values=(0.28, 0.07),
    )

    assert result["scientific_convergence_certified"] is False
    for run in result["runs"]:
        assert run["audit_unverified_system_count"] == 2
        assert run["audit_failed_system_count"] == 0
        assert all(system["audit_status"] == "unverified" for system in run["systems"])

    schema_path = (
        Path(__file__).resolve().parents[1]
        / "schemas" / "formation_mesh_sensitivity.schema.json"
    )
    jsonschema.validate(
        result,
        json.loads(schema_path.read_text(encoding="utf-8")),
    )


def test_physical_formation_mesh_sensitivity_rejects_unbounded_or_invalid_requests():
    import pytest
    from module1_world_engine.resolution_analysis import analyze_formation_mesh_sensitivity

    config = settings()
    config["limits"]["max_systems"] = 100
    with pytest.raises(ValueError, match="between 2 and 50"):
        analyze_formation_mesh_sensitivity(
            root_seed=1, count=51, settings=config,
        )
    with pytest.raises(ValueError, match="unique finite positive formation resolutions"):
        analyze_formation_mesh_sensitivity(
            root_seed=1, count=4, settings=config,
            formation_resolution_log_values=(0.14, 0.14),
        )


def test_ev02_replay_rejects_coordinated_system_metadata_rewrite():
    from dataclasses import replace
    import pytest
    from module1_world_engine.ensemble_audit import audit_system

    formation_settings = settings()
    system = generate_planetary_system(
        root_seed=912, system_index=0, settings=formation_settings
    )
    forged_star = dict(system.star)
    # Star age is internally plausible but cannot come from the trusted
    # generation inputs. The previous audit accepted this coordinated rewrite.
    forged_star["age_myr"] += 250.0
    forged = replace(system, star=forged_star)
    with pytest.raises(
        ValueError,
        match="differs from deterministic regeneration using the caller-supplied",
    ):
        audit_system(
            forged,
            trusted_generation_context={
                "root_seed": 912,
                "system_index": 0,
                "formation_settings": formation_settings,
            },
        )


def test_ev02_replay_context_is_mandatory_for_production_eligibility():
    system_settings = settings()
    system = generate_planetary_system(
        root_seed=73, system_index=2, settings=system_settings
    )
    from module1_world_engine.ensemble_audit import audit_system

    result = audit_system(system)
    assert result["embryo_mass_ledger_complete"] is True
    assert result["status"] == "unverified"
    assert result["passed"] is False
    assert result["production_eligible"] is False
    assert result["deterministic_replay"]["status"] == "not_verified"


def test_ev02_trusted_replay_rejects_coordinated_system_tampering():
    """The internal ledger may remain self-consistent; trusted replay must reject origin changes."""
    from dataclasses import replace
    import math
    import pytest
    from module1_world_engine.ensemble_audit import audit_system

    root_seed = 912
    formation_settings = settings()
    formation_settings["disk"]["max_embryos"] = 512
    original = generate_planetary_system(
        root_seed=root_seed, system_index=0, settings=formation_settings
    )
    trusted = {
        "root_seed": root_seed,
        "system_index": 0,
        "formation_settings": formation_settings,
    }
    assert audit_system(
        original, trusted_generation_context=trusted
    )["production_eligible"] is True

    attacks = []

    changed_star = dict(original.star)
    changed_star["age_myr"] += 750.0
    attacks.append(("stellar age", replace(original, star=changed_star)))

    planets = list(original.planets)
    if planets:
        planet = planets[0]
        forged_factor = planet.atmosphere_pressure_factor * 1.2
        forged_pressure = max(
            1e-6,
            min(
                1000.0,
                forged_factor * (planet.mass_earth ** 0.25)
                / max(
                    0.5,
                    math.sqrt(original.star["luminosity_solar"])
                    * planet.orbital_au ** 0.25,
                ),
            ),
        )
        changed_planets = list(planets)
        changed_planets[0] = replace(
            planet,
            atmosphere_pressure_factor=forged_factor,
            atm_pressure_atm=forged_pressure,
        )
        attacks.append((
            "pressure factor and pressure",
            replace(original, planets=tuple(changed_planets)),
        ))

        planet = planets[0]
        forged_component = planet.core_heat_random_component * 1.2
        forged_heat = max(
            0.05,
            min(2.0, 0.25 + 0.30 * math.log1p(planet.mass_earth) + forged_component),
        )
        changed_planets = list(planets)
        changed_planets[0] = replace(
            planet,
            core_heat_random_component=forged_component,
            core_heat_index=forged_heat,
        )
        attacks.append((
            "core heat component and index",
            replace(original, planets=tuple(changed_planets)),
        ))

        planet = planets[0]
        forged_exponent = 0.30 if planet.radius_mass_exponent != 0.30 else 0.27
        forged_radius = max(0.05, planet.mass_earth ** forged_exponent)
        changed_planets = list(planets)
        changed_planets[0] = replace(
            planet,
            radius_mass_exponent=forged_exponent,
            radius_earth=forged_radius,
        )
        attacks.append((
            "radius exponent and radius",
            replace(original, planets=tuple(changed_planets)),
        ))

    other_mesh_settings = settings()
    other_mesh_settings["disk"]["formation_resolution_log"] = 0.035
    other_mesh_settings["disk"]["max_embryos"] = 512
    other_mesh = generate_planetary_system(
        root_seed=root_seed, system_index=0, settings=other_mesh_settings
    )
    assert other_mesh.to_dict() != original.to_dict()
    attacks.append(("formation mesh", other_mesh))

    other_seed_system = generate_planetary_system(
        root_seed=root_seed + 1, system_index=0, settings=formation_settings
    )
    attacks.append(("root seed", other_seed_system))

    for attack_name, forged_system in attacks:
        untrusted = audit_system(forged_system)
        assert untrusted["production_eligible"] is False, attack_name
        assert untrusted["status"] == "unverified", attack_name
        with pytest.raises(ValueError, match="deterministic regeneration"):
            audit_system(
                forged_system,
                trusted_generation_context=trusted,
            )


def test_formation_mesh_diagnostic_marks_capped_resolution_and_failed_audit(monkeypatch):
    from types import SimpleNamespace
    from module1_world_engine import resolution_analysis, system_generation

    systems = [
        SimpleNamespace(
            system_id=f"system_{index:04d}",
            seed=index,
            planets=(),
            disk={
                "formation_bin_count": 256,
                "embryo_count": 0,
                "inner_edge_au": 1.0,
                "outer_edge_au": 100.0,
            },
        )
        for index in (1, 2)
    ]
    monkeypatch.setattr(
        system_generation,
        "generate_system_population",
        lambda **kwargs: systems,
    )
    calls = {"count": 0}

    def audit(system, **kwargs):
        calls["count"] += 1
        if calls["count"] == 1:
            raise RuntimeError("injected audit failure")
        return {
            "production_eligible": True,
            "embryo_mass_ledger_complete": True,
            "resolution_cap_reported": False,
        }

    monkeypatch.setattr(resolution_analysis, "audit_system", audit)
    result = resolution_analysis.analyze_formation_mesh_sensitivity(
        root_seed=7,
        count=2,
        settings=settings(),
        formation_resolution_log_values=(0.01, 0.005),
    )
    for run in result["runs"]:
        assert run["systems"][0]["audit_status"] == "failed"
        assert run["systems"][0]["production_replay_verified"] is False
        assert run["systems"][1]["audit_status"] == "passed"
        assert run["systems"][1]["production_replay_verified"] is True
        assert run["formation_mesh_resolution_cap_reached_system_count"] == 2
        assert all(
            record["formation_mesh_resolution_cap_reached"]
            for record in run["systems"]
        )
        assert run["within_declared_diagnostic_tolerances"] is False


def test_formation_mesh_sweep_reports_requested_and_effective_resolution():
    import math
    import pytest
    from module1_world_engine.resolution_analysis import analyze_formation_mesh_sensitivity

    result = analyze_formation_mesh_sensitivity(
        root_seed=701,
        count=2,
        settings=settings(),
        formation_resolution_log_values=(0.28, 0.14, 0.07, 0.035, 0.0175),
    )
    assert result["tested_formation_resolution_log_values"] == [
        0.28, 0.14, 0.07, 0.035, 0.0175
    ]
    for run in result["runs"]:
        assert run["formation_mesh_resolution_cap_reached_system_count"] >= 0
        for system in run["systems"]:
            expected_effective = system["formation_log_radial_span"] / system["formation_bin_count"]
            assert system["effective_formation_resolution_log"] == pytest.approx(
                expected_effective
            )
            assert system["requested_formation_resolution_log"] == run[
                "formation_resolution_log"
            ]
