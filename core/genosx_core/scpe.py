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


class CoupledSolverPlan(BaseModel):
    """Review-only description of a solver contract for one affected feedback group."""
    model_config = ConfigDict(extra="forbid", frozen=True)
    component_node_ids: tuple[str, ...]
    solver_model_id: str | None = None
    solver_model_version: str | None = None
    status: Literal["planned", "missing_inputs", "unsupported"]
    missing_model_references: tuple[str, ...] = ()
    missing_state_variables: tuple[str, ...] = ()
    missing_initial_conditions: tuple[str, ...] = ()
    missing_boundary_conditions: tuple[str, ...] = ()
    invalid_state_variables: tuple[str, ...] = ()
    invalid_initial_conditions: tuple[str, ...] = ()
    invalid_boundary_conditions: tuple[str, ...] = ()
    entity_scope_valid: bool = True
    reason: str
    execution_enabled: Literal[False] = False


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
    scope_decisions: tuple[str, ...] = ()
    coupled_solver_plans: tuple[CoupledSolverPlan, ...] = ()


class ScientificChangePropagationEngine:
    """Build inspectable impact plans only; this component never executes recomputation."""

    def __init__(self, graph: SQLiteScientificDependencyGraph,
                 model_registry: SQLiteScientificModelRegistry):
        self.graph = graph
        self.model_registry = model_registry

    @staticmethod
    def _edge_applies(edge: dict[str, Any], scope: dict[str, Any]) -> tuple[bool, str]:
        """Evaluate only explicit scope semantics; unknown metadata is included conservatively."""
        decisions = []
        conditions = edge.get("conditions", {})
        supplied_conditions = scope.get("conditions", {})
        for key, expected in sorted(conditions.items()):
            if key not in supplied_conditions:
                decisions.append(f"condition {key}: unknown; conservatively included")
            elif supplied_conditions[key] != expected:
                return False, f"condition {key}: excluded by explicit mismatch"
            else:
                decisions.append(f"condition {key}: matched")

        spatial = edge.get("spatial_scope", {})
        if spatial:
            kind = spatial.get("kind")
            if kind == "global":
                decisions.append("spatial scope: global")
            elif spatial.get("entity_id") is not None:
                requested_entity = scope.get("entity_id")
                if requested_entity is None:
                    decisions.append("spatial entity scope: unknown; conservatively included")
                elif requested_entity != spatial["entity_id"]:
                    return False, "spatial entity scope: excluded by entity mismatch"
                else:
                    decisions.append("spatial entity scope: matched")
            elif spatial.get("region_ids") is not None:
                requested_regions = scope.get("region_ids")
                if requested_regions is None:
                    decisions.append("spatial region scope: unknown; conservatively included")
                elif not set(spatial["region_ids"]).intersection(requested_regions):
                    return False, "spatial region scope: excluded by disjoint regions"
                else:
                    decisions.append("spatial region scope: intersects requested regions")
            else:
                decisions.append("spatial scope: unsupported shape; conservatively included")

        temporal = edge.get("temporal_scope", {})
        if temporal:
            if temporal.get("kind") == "full_history":
                decisions.append("temporal scope: full history")
            elif "start_myr" in temporal and "end_myr" in temporal:
                requested = scope.get("temporal_interval_myr")
                if requested is None:
                    decisions.append("temporal interval: unknown; conservatively included")
                else:
                    left, right = sorted((float(requested[0]), float(requested[1])))
                    edge_left, edge_right = sorted((float(temporal["start_myr"]), float(temporal["end_myr"])))
                    if right < edge_left or left > edge_right:
                        return False, "temporal interval: excluded by disjoint intervals"
                    decisions.append("temporal interval: intersects requested interval")
            else:
                decisions.append("temporal scope: unsupported shape; conservatively included")
        return True, "; ".join(decisions) if decisions else "unscoped dependency: included"

    def _plan_coupled_groups(self, affected_node_ids: set[str]) -> tuple[CoupledSolverPlan, ...]:
        """Resolve exact solver contracts for affected SDDG strongly connected components."""
        nodes = {node["node_id"]: node for node in self.graph.list_nodes()}
        plans: list[CoupledSolverPlan] = []
        for component in self.graph.strongly_connected_components():
            component_set = set(component)
            if not component_set.intersection(affected_node_ids):
                continue
            component_nodes = [nodes[node_id] for node_id in component]
            solver_refs = set()
            malformed_solver_ref = False
            for node in component_nodes:
                metadata = node.get("metadata", {})
                model_id = metadata.get("coupled_solver_model_id")
                version = metadata.get("coupled_solver_model_version")
                if model_id is not None or version is not None:
                    if not model_id or not version:
                        malformed_solver_ref = True
                    else:
                        solver_refs.add((str(model_id), str(version)))

            if malformed_solver_ref or len(solver_refs) != 1:
                plans.append(CoupledSolverPlan(
                    component_node_ids=tuple(component),
                    status="unsupported",
                    reason="Feedback group must declare exactly one complete coupled_solver_model_id/version reference.",
                ))
                continue

            solver_id, solver_version = next(iter(solver_refs))
            try:
                solver = self.model_registry.resolve(solver_id, solver_version)
            except KeyError:
                plans.append(CoupledSolverPlan(
                    component_node_ids=tuple(component),
                    solver_model_id=solver_id,
                    solver_model_version=solver_version,
                    status="unsupported",
                    missing_model_references=(f"{solver_id}@{solver_version}",),
                    reason="The exact coupled solver model version is not registered in SFMR.",
                ))
                continue
            if solver.kind != "solver" or solver.solver_contract is None:
                plans.append(CoupledSolverPlan(
                    component_node_ids=tuple(component),
                    solver_model_id=solver_id,
                    solver_model_version=solver_version,
                    status="unsupported",
                    reason="The referenced SFMR entry is not a solver with a complete coupled solver contract.",
                ))
                continue

            internal_edges = []
            for node_id in component:
                internal_edges.extend(
                    edge for edge in self.graph.edges_for(node_id, "downstream")
                    if edge["target_node_id"] in component_set
                )
            observed_refs = {
                (edge["relationship_id"], edge["relationship_version"])
                for edge in internal_edges
                if edge.get("relationship_id") and edge.get("relationship_version")
            }
            required_refs = {
                (item.model_id, item.version)
                for item in solver.solver_contract.governing_model_refs
            }
            missing_refs = tuple(sorted(
                f"{model_id}@{version}" for model_id, version in required_refs - observed_refs
            ))
            undeclared_refs = tuple(sorted(
                f"{model_id}@{version}" for model_id, version in observed_refs - required_refs
            ))
            component_entity_ids = {node.get("entity_id") for node in component_nodes}
            entity_scope_valid = (
                len(component_entity_ids) == 1
                and None not in component_entity_ids
                and all(node.get("entity_id") in component_entity_ids for node in component_nodes)
            )
            component_entity_id = (
                next(iter(component_entity_ids)) if entity_scope_valid else None
            )

            state_nodes_by_name: dict[str, list[dict[str, Any]]] = {}
            for node in component_nodes:
                state_name = node.get("metadata", {}).get("state_variable")
                if state_name:
                    state_nodes_by_name.setdefault(str(state_name), []).append(node)
            missing_states = []
            invalid_states = []
            for state in solver.solver_contract.state_variables:
                matching_nodes = state_nodes_by_name.get(state.name, [])
                if not matching_nodes:
                    missing_states.append(state.name)
                    continue
                if len(matching_nodes) != 1:
                    invalid_states.append(state.name)
                    continue
                node = matching_nodes[0]
                metadata = node.get("metadata", {})
                if (
                    not entity_scope_valid
                    or node.get("entity_id") != component_entity_id
                    or metadata.get("unit") != state.unit
                    or metadata.get("dimension") != state.dimension
                ):
                    invalid_states.append(state.name)

            def validate_condition(condition):
                source = nodes.get(condition.source_node_id)
                if source is None:
                    return "missing"
                metadata = source.get("metadata", {})
                if (
                    source.get("node_type") not in condition.source_node_types
                    or not entity_scope_valid
                    or source.get("entity_id") != component_entity_id
                    or metadata.get("unit") != condition.unit
                ):
                    return "invalid"
                return "valid"

            missing_initial = []
            invalid_initial = []
            for condition in solver.solver_contract.initial_conditions:
                result = validate_condition(condition)
                if result == "missing":
                    missing_initial.append(condition.name)
                elif result == "invalid":
                    invalid_initial.append(condition.name)

            missing_boundary = []
            invalid_boundary = []
            for condition in solver.solver_contract.boundary_conditions:
                result = validate_condition(condition)
                if result == "missing":
                    missing_boundary.append(condition.name)
                elif result == "invalid":
                    invalid_boundary.append(condition.name)

            invalid_contract_inputs = (
                invalid_states or invalid_initial or invalid_boundary or not entity_scope_valid
            )
            missing_contract_inputs = missing_states or missing_initial or missing_boundary
            if missing_refs or undeclared_refs or invalid_contract_inputs:
                plans.append(CoupledSolverPlan(
                    component_node_ids=tuple(component),
                    solver_model_id=solver_id,
                    solver_model_version=solver_version,
                    status="unsupported",
                    missing_model_references=tuple(sorted(set(missing_refs + undeclared_refs))),
                    missing_state_variables=tuple(sorted(missing_states)),
                    missing_initial_conditions=tuple(sorted(missing_initial)),
                    missing_boundary_conditions=tuple(sorted(missing_boundary)),
                    invalid_state_variables=tuple(sorted(invalid_states)),
                    invalid_initial_conditions=tuple(sorted(invalid_initial)),
                    invalid_boundary_conditions=tuple(sorted(invalid_boundary)),
                    entity_scope_valid=entity_scope_valid,
                    reason=(
                        "The solver contract does not match the feedback group: check exact model references, "
                        "state units/dimensions, source-node type/unit and shared entity ownership."
                    ),
                ))
            elif missing_contract_inputs:
                plans.append(CoupledSolverPlan(
                    component_node_ids=tuple(component),
                    solver_model_id=solver_id,
                    solver_model_version=solver_version,
                    status="missing_inputs",
                    missing_state_variables=tuple(sorted(missing_states)),
                    missing_initial_conditions=tuple(sorted(missing_initial)),
                    missing_boundary_conditions=tuple(sorted(missing_boundary)),
                    entity_scope_valid=entity_scope_valid,
                    reason="The feedback group is mapped to a solver, but required state variables or condition source nodes are missing.",
                ))
            else:
                plans.append(CoupledSolverPlan(
                    component_node_ids=tuple(component),
                    solver_model_id=solver_id,
                    solver_model_version=solver_version,
                    status="planned",
                    entity_scope_valid=True,
                    reason="Exact model versions, state units/dimensions, condition source types/units and shared entity ownership match; execution remains disabled.",
                ))
        return tuple(plans)

    def dry_run(self, request: ScientificChangeRequest | dict[str, Any]) -> ScientificImpactPlan:
        req = request if isinstance(request, ScientificChangeRequest) else ScientificChangeRequest.model_validate(request)
        root = self.graph.get_node(req.target_node_id)
        scope_decisions: list[str] = []
        scope_warnings: set[str] = set()
        active_edge_ids: set[str] = set()
        affected_by_id: dict[str, dict[str, Any]] = {}
        frontier = [req.target_node_id]
        visited = {req.target_node_id}
        while frontier:
            current = frontier.pop(0)
            for edge in self.graph.edges_for(current, "downstream"):
                applies, decision = self._edge_applies(edge, req.scope)
                scope_decisions.append(f"{edge['edge_id']}: {decision}")
                if "unknown" in decision or "unsupported shape" in decision or "conservatively included" in decision:
                    scope_warnings.add("Some dependency scopes are unknown or unsupported; those edges were conservatively included.")
                if not applies:
                    continue
                active_edge_ids.add(edge["edge_id"])
                target = edge["target_node_id"]
                if target not in visited:
                    visited.add(target)
                    node = self.graph.get_node(target)
                    affected_by_id[target] = node
                    frontier.append(target)

        affected = [affected_by_id[key] for key in sorted(affected_by_id)]
        affected_ids = set(affected_by_id)
        affected_artifacts = sorted(
            node["artifact_id"] for node in affected if node.get("artifact_id")
        )
        actions: list[ProposedPropagationAction] = []
        missing_models: set[str] = set()
        warnings: list[str] = sorted(scope_warnings)

        for node in affected:
            incoming = [
                edge for edge in self.graph.edges_for(node["node_id"], "upstream")
                if edge["edge_id"] in active_edge_ids
            ]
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
        coupled_solver_plans = self._plan_coupled_groups(affected_ids)
        if any(plan.status != "planned" for plan in coupled_solver_plans):
            warnings.append("Some affected feedback groups have no complete, compatible coupled solver plan.")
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
            scope_decisions=tuple(scope_decisions),
            coupled_solver_plans=coupled_solver_plans,
        )
