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
    assert {(model.model_id, model.version) for model in loaded} == {
        ("module1.atmosphere.fixed_column_isothermal_hydrostatic", "1.0.0"),
        ("module1.formation.reduced_order_disk_growth", "2.0.0"),
        ("module1.gravity.newtonian_spherical_surface_gravity", "1.0.0"),
        ("module1.thermal.two_reservoir_heat_budget", "1.0.0"),
        ("module1.thermal.two_reservoir_heat_budget", "1.1.0"),
        ("module1.calibration.earth_reference_long_lived_radiogenic_power", "1.0.0"),
        ("module1.calibration.al26_reference_radiogenic_power", "1.0.0"),
        ("module1.observation.lupus_2016_890um_continuum", "1.0.0"),
        ("module1.observation.kepler_q1_q17_dr25_transit", "1.0.0"),
    }
    reference = registry.resolve(
        "module1.calibration.earth_reference_long_lived_radiogenic_power", "1.0.0"
    )
    assert reference.executable_authority is False
    assert reference.validation_status == "pending"
    al26_reference = registry.resolve(
        "module1.calibration.al26_reference_radiogenic_power", "1.0.0"
    )
    assert al26_reference.executable_authority is False
    assert al26_reference.validation_status == "pending"
    model = registry.resolve("module1.thermal.two_reservoir_heat_budget", "1.0.0")
    assert model.executable_authority is False
    assert model.validation_status == "pending"
    assert registry.list_versions(model.model_id) == ["1.0.0", "1.1.0"]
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


def test_sfmr_registers_bounded_gravity_and_hydrostatic_formulas_without_execution_authority(tmp_path):
    registry = SQLiteScientificModelRegistry(tmp_path / "genosx.sqlite3")
    registry.load_catalog(CATALOG)
    gravity = registry.resolve("module1.gravity.newtonian_spherical_surface_gravity", "1.0.0")
    atmosphere = registry.resolve("module1.atmosphere.fixed_column_isothermal_hydrostatic", "1.0.0")
    assert gravity.equation == "g = G M / R^2"
    assert "fixed atmospheric column mass" in atmosphere.description
    assert gravity.validation_status == atmosphere.validation_status == "pending"
    assert gravity.executable_authority is atmosphere.executable_authority is False
    assert gravity.implementation_blob_sha
    assert atmosphere.implementation_blob_sha


def test_sfmr_solver_kind_requires_complete_contract(tmp_path):
    registry = SQLiteScientificModelRegistry(tmp_path / "genosx.sqlite3")
    invalid = {
        "model_id": "test.coupled_solver",
        "version": "1.0.0",
        "name": "Incomplete solver",
        "domain": "test",
        "kind": "solver",
        "description": "Incomplete solver fixture.",
        "governing_description": "A solver without its planning contract.",
        "validation_status": "pending",
        "executable_authority": False,
    }
    with pytest.raises(ScientificModelError, match="complete coupled solver contract"):
        registry.register_model(invalid)
