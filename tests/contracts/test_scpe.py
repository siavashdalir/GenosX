from genosx_core.sddg import SQLiteScientificDependencyGraph
from genosx_core.sfmr import SQLiteScientificModelRegistry
from genosx_core.scpe import ScientificChangePropagationEngine


CATALOG = "modules/1_worlds/contracts/scientific_models.json"


def test_scpe_dry_run_uses_sddg_and_sfmr_and_preserves_unaffected_artifacts(tmp_path):
    database = tmp_path / "genosx.sqlite3"
    graph = SQLiteScientificDependencyGraph(database)
    graph.add_node(node_id="input:mass", node_type="generated_primary_input", entity_id="world-1")
    graph.add_node(node_id="artifact:affected", node_type="artifact_revision",
                   artifact_id="artifact-affected", entity_id="world-1")
    graph.add_node(node_id="artifact:unaffected", node_type="artifact_revision",
                   artifact_id="artifact-unaffected", entity_id="world-1")
    graph.add_edge(
        source_node_id="input:mass", target_node_id="artifact:affected",
        relationship_type="computational_input",
        relationship_id="module1.systems.generate", relationship_version="1.0.0",
    )
    registry = SQLiteScientificModelRegistry(database)
    registry.load_catalog(CATALOG)
    engine = ScientificChangePropagationEngine(graph, registry)
    before = [node["node_id"] for node in graph.list_nodes()]

    plan = engine.dry_run({
        "change_id": "gravity-change-001",
        "target_node_id": "input:mass",
        "change_type": "physical_scenario_change",
        "reason": "Test-only impact analysis",
        "proposed_value": 6.0,
        "units": "earth_mass",
    })

    assert plan.execution_enabled is False
    assert plan.status == "review_required"
    assert plan.affected_artifact_ids == ("artifact-affected",)
    assert plan.reusable_artifact_ids == ("artifact-unaffected",)
    assert any(action.action == "scientific_review" for action in plan.actions)
    assert any(action.action == "simulation_rerun" and not action.model_authorized for action in plan.actions)
    assert [node["node_id"] for node in graph.list_nodes()] == before


def test_scpe_marks_unmapped_dependencies_unsupported_and_keeps_hypothetical_changes_isolated(tmp_path):
    database = tmp_path / "genosx.sqlite3"
    graph = SQLiteScientificDependencyGraph(database)
    graph.add_node(node_id="input:x", node_type="generated_primary_input")
    graph.add_node(node_id="artifact:y", node_type="artifact_revision", artifact_id="artifact-y")
    graph.add_edge(
        source_node_id="input:x", target_node_id="artifact:y",
        relationship_type="computational_input", relationship_id="unknown.capability",
    )
    registry = SQLiteScientificModelRegistry(database)
    engine = ScientificChangePropagationEngine(graph, registry)

    plan = engine.dry_run({
        "change_id": "hypothesis-001", "target_node_id": "input:x",
        "change_type": "hypothetical_branch", "reason": "What-if analysis",
    })
    assert plan.publication_mode == "hypothetical_branch"
    assert plan.actions[0].action == "unsupported"
    assert plan.missing_model_references == ("unknown.capability",)


def test_scpe_gravity_chain_distinguishes_direct_hydrostatic_and_unsupported_coupled_steps(tmp_path):
    database = tmp_path / "genosx.sqlite3"
    graph = SQLiteScientificDependencyGraph(database)
    nodes = [
        ("input:mass", "generated_primary_input", None),
        ("input:radius", "generated_primary_input", None),
        ("derived:gravity", "derived_datum", None),
        ("derived:scale-height", "derived_datum", None),
        ("artifact:pressure-profile", "artifact_revision", "pressure-profile-r1"),
        ("artifact:climate", "artifact_revision", "climate-r1"),
        ("artifact:unrelated", "artifact_revision", "unrelated-r1"),
    ]
    for node_id, node_type, artifact_id in nodes:
        graph.add_node(node_id=node_id, node_type=node_type, artifact_id=artifact_id,
                       entity_id="planet-A")
    graph.add_edge(source_node_id="input:mass", target_node_id="derived:gravity",
                   relationship_type="mathematical_dependency",
                   relationship_id="module1.gravity.newtonian_spherical_surface_gravity",
                   relationship_version="1.0.0")
    graph.add_edge(source_node_id="input:radius", target_node_id="derived:gravity",
                   relationship_type="mathematical_dependency",
                   relationship_id="module1.gravity.newtonian_spherical_surface_gravity",
                   relationship_version="1.0.0")
    graph.add_edge(source_node_id="derived:gravity", target_node_id="derived:scale-height",
                   relationship_type="mathematical_dependency",
                   relationship_id="module1.atmosphere.fixed_column_isothermal_hydrostatic",
                   relationship_version="1.0.0")
    graph.add_edge(source_node_id="derived:gravity", target_node_id="artifact:pressure-profile",
                   relationship_type="mathematical_dependency",
                   relationship_id="module1.atmosphere.fixed_column_isothermal_hydrostatic",
                   relationship_version="1.0.0")
    graph.add_edge(source_node_id="artifact:pressure-profile", target_node_id="artifact:climate",
                   relationship_type="physical_chemical_influence",
                   relationship_id="module1.atmosphere.coupled_climate_response",
                   conditions={"atmosphere_mass_can_evolve": True},
                   spatial_scope={"kind": "global"},
                   temporal_scope={"kind": "full_history"})
    registry = SQLiteScientificModelRegistry(database)
    registry.load_catalog(CATALOG)
    engine = ScientificChangePropagationEngine(graph, registry)

    plan = engine.dry_run({
        "change_id": "gravity-proof-001", "target_node_id": "input:mass",
        "change_type": "physical_scenario_change",
        "reason": "Bounded mass perturbation for gravity propagation proof",
        "proposed_value": 1.1, "units": "earth_mass",
        "scope": {"entity_id": "planet-A"},
    })

    assert plan.execution_enabled is False
    assert set(plan.affected_node_ids) == {
        "derived:gravity", "derived:scale-height", "artifact:pressure-profile", "artifact:climate"
    }
    assert set(plan.affected_artifact_ids) == {"pressure-profile-r1", "climate-r1"}
    assert "unrelated-r1" in plan.reusable_artifact_ids
    assert any(a.model_id == "module1.gravity.newtonian_spherical_surface_gravity"
               and a.action == "direct_recalculation" for a in plan.actions)
    assert any(a.model_id == "module1.atmosphere.fixed_column_isothermal_hydrostatic"
               and a.action == "derived_field_recomputation" for a in plan.actions)
    assert any(a.action == "unsupported" for a in plan.actions)
    assert "module1.atmosphere.coupled_climate_response" in plan.missing_model_references
    assert any("not authorization" in warning for warning in plan.warnings)


def test_scpe_excludes_proven_disjoint_conditional_spatial_and_temporal_edges(tmp_path):
    database = tmp_path / "genosx.sqlite3"
    graph = SQLiteScientificDependencyGraph(database)
    graph.add_node(node_id="input:scenario", node_type="generated_primary_input", entity_id="planet-A")
    cases = [
        ("artifact:wrong-condition", {"phase": "ocean"}, {}, {}, "condition"),
        ("artifact:wrong-region", {}, {"region_ids": ["north"]}, {}, "region"),
        ("artifact:wrong-time", {}, {}, {"start_myr": 100.0, "end_myr": 200.0}, "time"),
        ("artifact:in-scope", {"phase": "dry"}, {"region_ids": ["south"]},
         {"start_myr": 10.0, "end_myr": 40.0}, "included"),
    ]
    for node_id, conditions, spatial, temporal, _ in cases:
        graph.add_node(node_id=node_id, node_type="artifact_revision",
                       artifact_id=node_id, entity_id="planet-A")
        graph.add_edge(
            source_node_id="input:scenario", target_node_id=node_id,
            relationship_type="conditional_influence", relationship_id="test.unmapped",
            conditions=conditions, spatial_scope=spatial, temporal_scope=temporal,
        )
    engine = ScientificChangePropagationEngine(
        graph, SQLiteScientificModelRegistry(database)
    )
    plan = engine.dry_run({
        "change_id": "scoped-change", "target_node_id": "input:scenario",
        "change_type": "physical_scenario_change", "reason": "scope filtering proof",
        "scope": {
            "entity_id": "planet-A", "conditions": {"phase": "dry"},
            "region_ids": ["south"], "temporal_interval_myr": [0.0, 50.0],
        },
    })
    assert plan.affected_node_ids == ("artifact:in-scope",)
    assert plan.affected_artifact_ids == ("artifact:in-scope",)
    assert any("excluded by explicit mismatch" in decision for decision in plan.scope_decisions)
    assert any("disjoint regions" in decision for decision in plan.scope_decisions)
    assert any("disjoint intervals" in decision for decision in plan.scope_decisions)


def test_scpe_unknown_scope_is_conservatively_included_and_reported(tmp_path):
    database = tmp_path / "genosx.sqlite3"
    graph = SQLiteScientificDependencyGraph(database)
    graph.add_node(node_id="input:x", node_type="generated_primary_input")
    graph.add_node(node_id="artifact:y", node_type="artifact_revision", artifact_id="artifact-y")
    graph.add_edge(
        source_node_id="input:x", target_node_id="artifact:y",
        relationship_type="conditional_influence", relationship_id="unknown.capability",
        conditions={"requires_ocean": True},
        spatial_scope={"region_ids": ["basin-1"]},
        temporal_scope={"start_myr": 10.0, "end_myr": 20.0},
    )
    engine = ScientificChangePropagationEngine(
        graph, SQLiteScientificModelRegistry(database)
    )
    plan = engine.dry_run({
        "change_id": "unknown-scope", "target_node_id": "input:x",
        "change_type": "physical_scenario_change", "reason": "missing scope context",
    })
    assert plan.affected_artifact_ids == ("artifact-y",)
    assert any("unknown or unsupported" in warning for warning in plan.warnings)
    assert any("conservatively included" in decision for decision in plan.scope_decisions)


def _coupled_solver_definition():
    return {
        "model_id": "module1.solver.coupled_thermal_atmosphere",
        "version": "1.0.0",
        "name": "Coupled thermal-atmosphere planning solver",
        "domain": "planetary_system_coupling",
        "kind": "solver",
        "description": "Review-only solver contract fixture.",
        "governing_description": "Couples thermal and hydrostatic atmosphere state variables.",
        "solver_contract": {
            "governing_model_refs": [
                {"model_id": "module1.thermal.two_reservoir_heat_budget", "version": "1.0.0"},
                {"model_id": "module1.atmosphere.fixed_column_isothermal_hydrostatic", "version": "1.0.0"},
            ],
            "state_variables": [
                {"name": "temperature", "unit": "K", "dimension": "temperature"},
                {"name": "pressure", "unit": "Pa", "dimension": "pressure"},
            ],
            "initial_conditions": [
                {"name": "initial_thermal_state", "unit": "mixed_SI", "source_node_id": "input:initial"},
            ],
            "boundary_conditions": [
                {"name": "surface_flux", "unit": "W/m2", "source_node_id": "input:surface-flux"},
            ],
            "numerical_method": "implicit_backward_euler_fixture",
            "tolerances": {"absolute": 1e-8, "relative": 1e-6, "max_iterations": 100},
            "convergence_criteria": ["normalized_state_residual <= 1"],
            "conservation_checks": [
                {
                    "name": "energy_balance",
                    "expression": "energy_in - energy_out - delta_stored_energy",
                    "unit": "J",
                    "absolute_tolerance": 1e10,
                    "relative_tolerance": 1e-6,
                }
            ],
            "uncertainty_method": "ensemble_covariance_fixture",
            "output_schema_ref": "contracts/schemas/coupled_solver_result.schema.json",
            "validity_domain": {"temperature_K": [100, 8000]},
            "deterministic": True,
        },
        "validation_status": "pending",
        "executable_authority": False,
    }


def _coupled_solver_graph(
    database, *, include_boundary=True, include_pressure_state=True,
    initial_entity_id="planet-A", boundary_unit="W/m2",
    temperature_unit="K", pressure_unit="Pa",
):
    graph = SQLiteScientificDependencyGraph(database)
    graph.add_node(node_id="input:mass", node_type="generated_primary_input", entity_id="planet-A")
    graph.add_node(
        node_id="input:initial", node_type="source_observation", entity_id=initial_entity_id,
        metadata={"unit": "mixed_SI"},
    )
    if include_boundary:
        graph.add_node(
            node_id="input:surface-flux", node_type="source_observation", entity_id="planet-A",
            metadata={"unit": boundary_unit},
        )
    solver_id = "module1.solver.coupled_thermal_atmosphere"
    solver_metadata = {
        "coupled_solver_model_id": solver_id,
        "coupled_solver_model_version": "1.0.0",
    }
    graph.add_node(
        node_id="state:temperature", node_type="derived_datum", entity_id="planet-A",
        metadata={
            **solver_metadata, "state_variable": "temperature",
            "unit": temperature_unit, "dimension": "temperature",
        },
    )
    pressure_metadata = dict(solver_metadata)
    if include_pressure_state:
        pressure_metadata.update({
            "state_variable": "pressure", "unit": pressure_unit, "dimension": "pressure"
        })
    graph.add_node(
        node_id="state:pressure", node_type="derived_datum", entity_id="planet-A",
        metadata=pressure_metadata,
    )
    graph.add_edge(
        source_node_id="input:mass", target_node_id="state:temperature",
        relationship_type="computational_input", relationship_id="test.mass_input",
    )
    graph.add_edge(
        source_node_id="state:temperature", target_node_id="state:pressure",
        relationship_type="physical_chemical_influence",
        relationship_id="module1.thermal.two_reservoir_heat_budget", relationship_version="1.0.0",
    )
    graph.add_edge(
        source_node_id="state:pressure", target_node_id="state:temperature",
        relationship_type="physical_chemical_influence",
        relationship_id="module1.atmosphere.fixed_column_isothermal_hydrostatic", relationship_version="1.0.0",
    )
    return graph


def test_scpe_plans_exact_registered_solver_for_affected_feedback_group(tmp_path):
    database = tmp_path / "genosx.sqlite3"
    graph = _coupled_solver_graph(database)
    registry = SQLiteScientificModelRegistry(database)
    registry.load_catalog(CATALOG)
    registry.register_model(_coupled_solver_definition())
    engine = ScientificChangePropagationEngine(graph, registry)

    plan = engine.dry_run({
        "change_id": "coupled-solver-plan",
        "target_node_id": "input:mass",
        "change_type": "physical_scenario_change",
        "reason": "Verify review-only coupled solver planning.",
        "scope": {"entity_id": "planet-A"},
    })

    assert len(plan.coupled_solver_plans) == 1
    solver_plan = plan.coupled_solver_plans[0]
    assert solver_plan.status == "planned"
    assert solver_plan.component_node_ids == ("state:pressure", "state:temperature")
    assert solver_plan.solver_model_id == "module1.solver.coupled_thermal_atmosphere"
    assert solver_plan.execution_enabled is False
    assert plan.execution_enabled is False


def test_scpe_reports_missing_solver_state_and_boundary_inputs(tmp_path):
    database = tmp_path / "genosx.sqlite3"
    graph = _coupled_solver_graph(
        database, include_boundary=False, include_pressure_state=False
    )
    registry = SQLiteScientificModelRegistry(database)
    registry.load_catalog(CATALOG)
    registry.register_model(_coupled_solver_definition())
    engine = ScientificChangePropagationEngine(graph, registry)

    plan = engine.dry_run({
        "change_id": "coupled-solver-missing-inputs",
        "target_node_id": "input:mass",
        "change_type": "physical_scenario_change",
        "reason": "Verify missing coupled state and boundary input reporting.",
        "scope": {"entity_id": "planet-A"},
    })

    solver_plan = plan.coupled_solver_plans[0]
    assert solver_plan.status == "missing_inputs"
    assert solver_plan.missing_state_variables == ("pressure",)
    assert solver_plan.missing_boundary_conditions == ("surface_flux",)
    assert solver_plan.execution_enabled is False



def test_scpe_rejects_solver_sources_from_another_entity_or_with_wrong_units(tmp_path):
    database = tmp_path / "wrong-source-entity.sqlite3"
    graph = _coupled_solver_graph(database, initial_entity_id="planet-B")
    registry = SQLiteScientificModelRegistry(database)
    registry.load_catalog(CATALOG)
    registry.register_model(_coupled_solver_definition())
    plan = ScientificChangePropagationEngine(graph, registry).dry_run({
        "change_id": "wrong-source-entity",
        "target_node_id": "input:mass",
        "change_type": "physical_scenario_change",
        "reason": "Source data must belong to the same generated planet.",
        "scope": {"entity_id": "planet-A"},
    })
    solver_plan = plan.coupled_solver_plans[0]
    assert solver_plan.status == "unsupported"
    assert solver_plan.invalid_initial_conditions == ("initial_thermal_state",)

    database = tmp_path / "wrong-source-unit.sqlite3"
    graph = _coupled_solver_graph(database, boundary_unit="Pa")
    registry = SQLiteScientificModelRegistry(database)
    registry.load_catalog(CATALOG)
    registry.register_model(_coupled_solver_definition())
    plan = ScientificChangePropagationEngine(graph, registry).dry_run({
        "change_id": "wrong-source-unit",
        "target_node_id": "input:mass",
        "change_type": "physical_scenario_change",
        "reason": "Boundary-condition units must match the registered solver contract.",
        "scope": {"entity_id": "planet-A"},
    })
    solver_plan = plan.coupled_solver_plans[0]
    assert solver_plan.status == "unsupported"
    assert solver_plan.invalid_boundary_conditions == ("surface_flux",)

    database = tmp_path / "wrong-state-unit.sqlite3"
    graph = _coupled_solver_graph(database, temperature_unit="degC")
    registry = SQLiteScientificModelRegistry(database)
    registry.load_catalog(CATALOG)
    registry.register_model(_coupled_solver_definition())
    plan = ScientificChangePropagationEngine(graph, registry).dry_run({
        "change_id": "wrong-state-unit",
        "target_node_id": "input:mass",
        "change_type": "physical_scenario_change",
        "reason": "State-variable units must match the registered solver contract.",
        "scope": {"entity_id": "planet-A"},
    })
    solver_plan = plan.coupled_solver_plans[0]
    assert solver_plan.status == "unsupported"
    assert solver_plan.invalid_state_variables == ("temperature",)
