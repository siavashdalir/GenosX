import pytest

from genosx_core.sddg import (
    GraphConflictError,
    GraphError,
    MissingGraphNodeError,
    SQLiteScientificDependencyGraph,
)


def test_sddg_persists_typed_edges_and_dependency_traversal(tmp_path):
    path = tmp_path / "genosx.sqlite3"
    graph = SQLiteScientificDependencyGraph(path)
    graph.add_node(node_id="source:mass", node_type="generated_primary_input", metadata={"unit": "kg"})
    graph.add_node(node_id="datum:gravity", node_type="derived_datum", metadata={"unit": "m/s2"})
    graph.add_node(node_id="artifact:world", node_type="artifact_revision")
    graph.add_node(node_id="unrelated:climate", node_type="artifact_revision")
    graph.add_edge(
        source_node_id="source:mass", target_node_id="datum:gravity",
        relationship_type="mathematical_dependency", relationship_id="gravity.surface",
        relationship_version="1.0.0",
    )
    graph.add_edge(
        source_node_id="datum:gravity", target_node_id="artifact:world",
        relationship_type="computational_input",
    )

    reopened = SQLiteScientificDependencyGraph(path)
    assert [node["node_id"] for node in reopened.downstream("source:mass")] == [
        "artifact:world", "datum:gravity"
    ]
    assert [node["node_id"] for node in reopened.upstream("artifact:world")] == [
        "datum:gravity", "source:mass"
    ]
    assert [node["node_id"] for node in reopened.impact_query("source:mass")] == [
        "artifact:world", "datum:gravity"
    ]
    assert reopened.edges_for("datum:gravity", "both")
    assert [node["node_id"] for node in reopened.direct_dependencies("datum:gravity")] == ["source:mass"]
    assert [node["node_id"] for node in reopened.direct_dependents("datum:gravity")] == ["artifact:world"]


def test_sddg_rejects_missing_nodes_and_immutable_identity_conflicts(tmp_path):
    graph = SQLiteScientificDependencyGraph(tmp_path / "graph.sqlite3")
    graph.add_node(node_id="a", node_type="source_observation", metadata={"value": 1})
    with pytest.raises(MissingGraphNodeError):
        graph.add_edge(source_node_id="a", target_node_id="missing", relationship_type="computational_input")
    with pytest.raises(GraphConflictError):
        graph.add_node(node_id="a", node_type="source_observation", metadata={"value": 2})


def test_sddg_reports_feedback_cycles_without_rejecting_them(tmp_path):
    graph = SQLiteScientificDependencyGraph(tmp_path / "graph.sqlite3")
    for node in ("a", "b", "c"):
        graph.add_node(node_id=node, node_type="derived_datum")
    graph.add_edge(source_node_id="a", target_node_id="b", relationship_type="physical_chemical_influence")
    graph.add_edge(source_node_id="b", target_node_id="c", relationship_type="physical_chemical_influence")
    graph.add_edge(source_node_id="c", target_node_id="a", relationship_type="physical_chemical_influence")
    assert graph.strongly_connected_components() == [["a", "b", "c"]]


def test_sddg_rejects_unknown_relationship_types(tmp_path):
    graph = SQLiteScientificDependencyGraph(tmp_path / "graph.sqlite3")
    graph.add_node(node_id="a", node_type="source_observation")
    graph.add_node(node_id="b", node_type="derived_datum")
    with pytest.raises(GraphError, match="Unsupported SDDG relationship type"):
        graph.add_edge(source_node_id="a", target_node_id="b", relationship_type="depends_on")
