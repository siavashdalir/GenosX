import json

import pytest

from genosx_core.sfmr import (
    ScientificModelConflictError,
    ScientificModelError,
    ScientificModelNotFoundError,
    SQLiteScientificModelRegistry,
)


CATALOG = "modules/1_worlds/contracts/scientific_models.json"


def test_sfmr_loads_module_owned_models_with_exact_versions(tmp_path):
    registry = SQLiteScientificModelRegistry(tmp_path / "genosx.sqlite3")
    loaded = registry.load_catalog(CATALOG)
    assert len(loaded) == 2
    model = registry.resolve("module1.thermal.two_reservoir_heat_budget", "1.0.0")
    assert model.executable_authority is False
    assert model.validation_status == "pending"
    assert registry.list_versions(model.model_id) == ["1.0.0"]
    assert registry.models_for_capability("module1.systems.generate")


def test_sfmr_versions_are_immutable_and_registration_is_idempotent(tmp_path):
    registry = SQLiteScientificModelRegistry(tmp_path / "genosx.sqlite3")
    registry.load_catalog(CATALOG)
    original = registry.resolve("module1.thermal.two_reservoir_heat_budget", "1.0.0")
    assert registry.register_model(original) == original
    changed = original.model_copy(update={"description": "silently changed definition"})
    with pytest.raises(ScientificModelConflictError):
        registry.register_model(changed)


def test_sfmr_requires_exact_version_and_rejects_unvalidated_execution_authority(tmp_path):
    registry = SQLiteScientificModelRegistry(tmp_path / "genosx.sqlite3")
    registry.load_catalog(CATALOG)
    with pytest.raises(ScientificModelNotFoundError):
        registry.resolve("module1.thermal.two_reservoir_heat_budget", "2.0.0")
    invalid = {
        "model_id": "test.model", "version": "1.0.0", "name": "Unsafe",
        "domain": "test", "kind": "numerical_model", "description": "test",
        "governing_description": "test", "executable_authority": True,
        "validation_status": "pending",
    }
    with pytest.raises(ScientificModelError, match="Executable authority requires"):
        registry.register_model(invalid)
