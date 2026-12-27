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
