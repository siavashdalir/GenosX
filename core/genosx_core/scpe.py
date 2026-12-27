"""Dry-run scientific change impact and recomputation planning (SCPE)."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from .sddg import SQLiteScientificDependencyGraph
from .sfmr import SQLiteScientificModelRegistry


class ChangePlanningError(ValueError):
    """A scientific change request cannot be planned safely."""


class ScientificChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    change_id: str = Field(min_length=1, max_length=128)
    target_node_id: str = Field(min_length=1)
    change_type: Literal[
        "physical_scenario_change", "source_data_correction",
        "formula_model_correction", "assumption_prior_change",
        "schema_migration", "hypothetical_branch",
    ]
    reason: str = Field(min_length=1)
    proposed_value: Any = None
    units: str | None = None
    scope: dict[str, Any] = Field(default_factory=dict)


class ProposedPropagationAction(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    node_id: str
    node_type: str
    artifact_id: str | None = None
    action: Literal[
        "direct_recalculation", "derived_field_recomputation",
        "constraint_reevaluation", "coupled_solve", "simulation_rerun",
        "stale_mark", "scientific_review", "unsupported",
    ]
    model_id: str | None = None
    model_version: str | None = None
    model_authorized: bool = False
    reason: str


class ScientificImpactPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    change_id: str
    target_node_id: str
    change_type: str
    status: Literal["no_downstream_dependents", "review_required"]
    publication_mode: Literal["canonical_candidate", "hypothetical_branch"]
    execution_enabled: Literal[False] = False
    affected_node_ids: tuple[str, ...]
    affected_artifact_ids: tuple[str, ...]
    reusable_artifact_ids: tuple[str, ...]
    missing_model_references: tuple[str, ...]
    actions: tuple[ProposedPropagationAction, ...]
    warnings: tuple[str, ...] = ()


class ScientificChangePropagationEngine:
    """Build inspectable impact plans only; this component never executes recomputation."""

    def __init__(self, graph: SQLiteScientificDependencyGraph,
                 model_registry: SQLiteScientificModelRegistry):
        self.graph = graph
        self.model_registry = model_registry

    def dry_run(self, request: ScientificChangeRequest | dict[str, Any]) -> ScientificImpactPlan:
        req = request if isinstance(request, ScientificChangeRequest) else ScientificChangeRequest.model_validate(request)
        root = self.graph.get_node(req.target_node_id)
        affected = self.graph.impact_query(req.target_node_id)
        affected_ids = {node["node_id"] for node in affected}
        affected_artifacts = sorted(
            node["artifact_id"] for node in affected if node.get("artifact_id")
        )
        actions: list[ProposedPropagationAction] = []
        missing_models: set[str] = set()
        warnings: list[str] = []

        for node in affected:
            incoming = self.graph.edges_for(node["node_id"], "upstream")
            models = {}
            for edge in incoming:
                relationship_id = edge.get("relationship_id")
                if not relationship_id:
                    continue
                version = edge.get("relationship_version")
                if version:
                    try:
                        model = self.model_registry.resolve(relationship_id, version)
                        models[(model.model_id, model.version)] = model
                    except KeyError:
                        pass
                for model in self.model_registry.models_for_capability(relationship_id):
                    models[(model.model_id, model.version)] = model
            node_metadata = node.get("metadata", {})
            if node_metadata.get("model_id") and node_metadata.get("model_version"):
                try:
                    model = self.model_registry.resolve(
                        node_metadata["model_id"], node_metadata["model_version"]
                    )
                    models[(model.model_id, model.version)] = model
                except KeyError:
                    missing_models.add(
                        f"{node_metadata['model_id']}@{node_metadata['model_version']}"
                    )

            if not models:
                ref = incoming[0].get("relationship_id") if incoming else "no declared model edge"
                missing_models.add(str(ref))
                actions.append(ProposedPropagationAction(
                    node_id=node["node_id"], node_type=node["node_type"],
                    artifact_id=node.get("artifact_id"), action="unsupported",
                    reason="No exact SFMR model or capability-to-model mapping is registered for this dependency.",
                ))
                continue

            for model in models.values():
                authorized = (
                    model.executable_authority and model.validation_status == "validated"
                )
                for propagation_action in model.propagation_actions:
                    actions.append(ProposedPropagationAction(
                        node_id=node["node_id"], node_type=node["node_type"],
                        artifact_id=node.get("artifact_id"), action=propagation_action,
                        model_id=model.model_id, model_version=model.version,
                        model_authorized=authorized,
                        reason=(
                            "Model metadata declares this propagation action."
                            if authorized else
                            "Model is registered but is not approved as executable scientific authority."
                        ),
                    ))
                if not authorized:
                    actions.append(ProposedPropagationAction(
                        node_id=node["node_id"], node_type=node["node_type"],
                        artifact_id=node.get("artifact_id"), action="scientific_review",
                        model_id=model.model_id, model_version=model.version,
                        model_authorized=False,
                        reason="Independent scientific validation evidence is required before recomputation.",
                    ))

        if missing_models:
            warnings.append("Some affected dependencies have no exact, executable SFMR mapping.")
        if any(not action.model_authorized for action in actions):
            warnings.append("This dry-run plan is not authorization to execute any recomputation.")
        all_artifacts = self.graph.list_nodes(node_type="artifact_revision")
        excluded = affected_ids | {req.target_node_id}
        reusable = sorted(
            node["artifact_id"] for node in all_artifacts
            if node["node_id"] not in excluded and node.get("artifact_id")
            and (
                root.get("entity_id") is None
                or node.get("entity_id") in {None, root.get("entity_id")}
            )
        )
        return ScientificImpactPlan(
            change_id=req.change_id,
            target_node_id=req.target_node_id,
            change_type=req.change_type,
            status="review_required" if affected else "no_downstream_dependents",
            publication_mode=(
                "hypothetical_branch" if req.change_type == "hypothetical_branch"
                else "canonical_candidate"
            ),
            affected_node_ids=tuple(sorted(affected_ids)),
            affected_artifact_ids=tuple(affected_artifacts),
            reusable_artifact_ids=tuple(reusable),
            missing_model_references=tuple(sorted(missing_models)),
            actions=tuple(actions),
            warnings=tuple(warnings),
        )
