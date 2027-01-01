"""Versioned Scientific Formula and Model Registry (SFMR)."""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator


class ScientificModelError(RuntimeError):
    """Base error for SFMR operations."""


class ScientificModelConflictError(ScientificModelError):
    """An immutable model version was registered with different content."""


class ScientificModelNotFoundError(ScientificModelError, KeyError):
    """The exact requested scientific model version is unavailable."""


class SolverModelReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    model_id: str = Field(pattern=r"^[a-z][a-z0-9_.-]+$")
    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")


class SolverStateVariable(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(min_length=1)
    unit: str = Field(min_length=1)
    dimension: str = Field(min_length=1)
    description: str = ""


class SolverCondition(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(min_length=1)
    unit: str = Field(min_length=1)
    source_node_id: str = Field(min_length=1)
    source_node_types: tuple[
        Literal["source_observation", "generated_primary_input", "assumption"], ...
    ] = ("source_observation", "generated_primary_input", "assumption")


class SolverInvariant(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(min_length=1)
    expression: str = Field(min_length=1)
    unit: str = Field(min_length=1)
    absolute_tolerance: float = Field(gt=0)
    relative_tolerance: float = Field(gt=0)


class SolverTolerances(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    absolute: float = Field(gt=0)
    relative: float = Field(gt=0)
    max_iterations: int | None = Field(default=None, gt=0)
    max_time_steps: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def require_bounded_solver_work(self):
        if self.max_iterations is None and self.max_time_steps is None:
            raise ValueError("Solver tolerances require max_iterations or max_time_steps")
        return self


class CoupledSolverContract(BaseModel):
    """Machine-readable planning contract; it does not authorize solver execution."""
    model_config = ConfigDict(extra="forbid", frozen=True)
    governing_model_refs: tuple[SolverModelReference, ...] = Field(min_length=1)
    state_variables: tuple[SolverStateVariable, ...] = Field(min_length=1)
    initial_conditions: tuple[SolverCondition, ...] = Field(min_length=1)
    boundary_conditions: tuple[SolverCondition, ...] = ()
    numerical_method: str = Field(min_length=1)
    tolerances: SolverTolerances
    convergence_criteria: tuple[str, ...] = Field(min_length=1)
    conservation_checks: tuple[SolverInvariant, ...] = Field(min_length=1)
    uncertainty_method: str = Field(min_length=1)
    output_schema_ref: str = Field(min_length=1)
    validity_domain: dict[str, Any] = Field(default_factory=dict)
    deterministic: bool = True
    missing_input_policy: Literal["block"] = "block"
    failure_policy: Literal["fail_closed"] = "fail_closed"

    @model_validator(mode="after")
    def require_unique_contract_members(self):
        model_refs = [(item.model_id, item.version) for item in self.governing_model_refs]
        state_names = [item.name for item in self.state_variables]
        condition_names = [item.name for item in (*self.initial_conditions, *self.boundary_conditions)]
        if len(model_refs) != len(set(model_refs)):
            raise ValueError("Coupled solver governing model references must be unique")
        if len(state_names) != len(set(state_names)):
            raise ValueError("Coupled solver state variable names must be unique")
        if len(condition_names) != len(set(condition_names)):
            raise ValueError("Coupled solver condition names must be unique")
        return self


class ScientificModelDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    model_id: str = Field(pattern=r"^[a-z][a-z0-9_.-]+$")
    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    name: str = Field(min_length=1)
    domain: str = Field(min_length=1)
    kind: Literal["formula", "empirical_model", "numerical_model", "population_model", "observation_operator", "solver"]
    description: str = Field(min_length=1)
    inputs: tuple[dict[str, Any], ...] = ()
    outputs: tuple[dict[str, Any], ...] = ()
    units: dict[str, str] = Field(default_factory=dict)
    equation: str | None = None
    governing_description: str | None = None
    assumptions: tuple[str, ...] = ()
    validity_domain: dict[str, Any] = Field(default_factory=dict)
    parameters: dict[str, Any] = Field(default_factory=dict)
    uncertainty_method: str = "not_declared"
    references: tuple[str, ...] = ()
    capability_ids: tuple[str, ...] = ()
    implementation_ref: str | None = None
    implementation_blob_sha: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$")
    validation_tests: tuple[str, ...] = ()
    validation_status: Literal["pending", "validated", "rejected"] = "pending"
    executable_authority: bool = False
    solver_contract: CoupledSolverContract | None = None
    propagation_actions: tuple[
        Literal[
            "direct_recalculation", "derived_field_recomputation",
            "constraint_reevaluation", "coupled_solve", "simulation_rerun",
            "stale_mark", "scientific_review", "recalculate_observables",
        ], ...
    ] = ()

    @model_validator(mode="after")
    def executable_models_require_evidence(self):
        if self.executable_authority and (
            self.validation_status != "validated"
            or not self.implementation_ref
            or not self.implementation_blob_sha
            or not self.validation_tests
        ):
            raise ValueError(
                "Executable authority requires validated status, implementation identity and validation tests"
            )
        if self.kind == "formula" and not self.equation:
            raise ValueError("Formula definitions require an equation")
        if self.kind != "formula" and not self.governing_description:
            raise ValueError("Scientific models require a governing description")
        if self.kind == "solver" and self.solver_contract is None:
            raise ValueError("Solver definitions require a complete coupled solver contract")
        if self.kind != "solver" and self.solver_contract is not None:
            raise ValueError("Only solver definitions may declare a coupled solver contract")
        return self


class SQLiteScientificModelRegistry:
    """Append-only, exact-version SFMR catalog stored in the shared GenosX SQLite database."""

    registry_name = "sqlite_sfmr"

    def __init__(self, database_path: str | Path):
        self.database_path = str(Path(database_path).expanduser())
        Path(self.database_path).resolve().parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.database_path, timeout=30.0)) as db, db:
            db.execute("PRAGMA busy_timeout=30000")
            db.execute("""CREATE TABLE IF NOT EXISTS sfmr_models (
                model_id TEXT NOT NULL,
                version TEXT NOT NULL,
                definition_json TEXT NOT NULL,
                content_sha256 TEXT NOT NULL,
                registered_at TEXT NOT NULL,
                PRIMARY KEY(model_id, version)
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_sfmr_content_hash ON sfmr_models(content_sha256)")

    @staticmethod
    def _canonical(value: Any) -> str:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)

    def register_model(self, definition: ScientificModelDefinition | dict[str, Any]):
        try:
            model = definition if isinstance(definition, ScientificModelDefinition) else ScientificModelDefinition.model_validate(definition)
        except ValidationError as exc:
            raise ScientificModelError(f"Invalid scientific model definition: {exc}") from exc
        payload = self._canonical(model.model_dump(mode="json"))
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        with closing(sqlite3.connect(self.database_path, timeout=30.0)) as db, db:
            db.execute("PRAGMA busy_timeout=30000")
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute(
                "SELECT content_sha256 FROM sfmr_models WHERE model_id=? AND version=?",
                (model.model_id, model.version),
            ).fetchone()
            if existing:
                if existing[0] != digest:
                    raise ScientificModelConflictError(
                        f"{model.model_id}@{model.version} is immutable and already has different content"
                    )
                return model
            db.execute(
                "INSERT INTO sfmr_models VALUES(?,?,?,?,?)",
                (model.model_id, model.version, payload, digest, datetime.now(timezone.utc).isoformat()),
            )
        return model

    def load_catalog(self, catalog_path: str | Path):
        data = json.loads(Path(catalog_path).read_text(encoding="utf-8"))
        if data.get("schema_version") != "1.0" or not isinstance(data.get("models"), list):
            raise ScientificModelError("Invalid SFMR catalog envelope")
        return [self.register_model(row) for row in data["models"]]

    def resolve(self, model_id: str, version: str) -> ScientificModelDefinition:
        with closing(sqlite3.connect(self.database_path, timeout=30.0)) as db, db:
            row = db.execute(
                "SELECT definition_json FROM sfmr_models WHERE model_id=? AND version=?",
                (model_id, version),
            ).fetchone()
        if row is None:
            raise ScientificModelNotFoundError(f"{model_id}@{version}")
        return ScientificModelDefinition.model_validate_json(row[0])

    def list_versions(self, model_id: str) -> list[str]:
        with closing(sqlite3.connect(self.database_path, timeout=30.0)) as db, db:
            rows = db.execute(
                "SELECT version FROM sfmr_models WHERE model_id=? ORDER BY version",
                (model_id,),
            ).fetchall()
        return sorted((row[0] for row in rows), key=lambda value: tuple(int(part) for part in value.split(".")))

    def models_for_capability(self, capability_id: str) -> list[ScientificModelDefinition]:
        with closing(sqlite3.connect(self.database_path, timeout=30.0)) as db, db:
            rows = db.execute("SELECT definition_json FROM sfmr_models ORDER BY model_id, version").fetchall()
        models = [ScientificModelDefinition.model_validate_json(row[0]) for row in rows]
        return [model for model in models if capability_id in model.capability_ids]

    def content_hash(self, model_id: str, version: str) -> str:
        with closing(sqlite3.connect(self.database_path, timeout=30.0)) as db, db:
            row = db.execute(
                "SELECT content_sha256 FROM sfmr_models WHERE model_id=? AND version=?",
                (model_id, version),
            ).fetchone()
        if row is None:
            raise ScientificModelNotFoundError(f"{model_id}@{version}")
        return row[0]
