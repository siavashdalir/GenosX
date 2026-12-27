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
