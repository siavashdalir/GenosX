from pathlib import Path
import pytest
from genosx_core import CapabilityExecutionError, CapabilityExecutor, CapabilityRegistry, PayloadValidationError

ROOT = Path(__file__).resolve().parents[2]

@pytest.fixture
def executor():
    return CapabilityExecutor(CapabilityRegistry.load(ROOT / "contracts" / "registry.json"))

def test_executor_invokes_registered_ev01_adapter_and_validates_result(executor):
    result = executor.execute(
        "module1.ev01.catalogue_sizing",
        {"sizing_request": {"canonical_life_enabled_systems": 6}},
        version="1.0.0",
    )
    sizing = result["sizing_result"]
    assert sizing["canonical_life_enabled_systems"] == 6
    assert sizing["full_world_systems"] == 6
    assert sizing["recommended_total_systems"] == 144

def test_executor_blocks_registered_single_system_generator_without_review(executor):
    with pytest.raises(CapabilityExecutionError, match="production-readiness approval"):
        executor.execute(
            "module1.system.generate_single",
            {"request": {"root_seed": 31, "system_index": 0, "settings": {}}},
            version="1.0.0",
        )

def test_executor_rejects_invalid_inputs_before_execution(executor):
    with pytest.raises(PayloadValidationError):
        executor.execute(
            "module1.ev01.catalogue_sizing",
            {"sizing_request": {"canonical_life_enabled_systems": 0}},
        )

def test_executor_rejects_unknown_capabilities(executor):
    with pytest.raises(KeyError):
        executor.execute("module1.not_registered", {})


def test_single_system_adapter_cannot_be_called_around_executor_gate():
    from module1_world_engine.capability_adapters import generate_single_system
    with pytest.raises(CapabilityExecutionError, match="production-readiness approval"):
        generate_single_system(
            inputs={"request": {"root_seed": 1, "system_index": 0, "settings": {}}},
            context={},
        )


def test_ev02_audit_adapter_cannot_be_called_directly_without_review():
    from module1_world_engine.capability_adapters import audit_formation
    with pytest.raises(CapabilityExecutionError, match="production-readiness approval"):
        audit_formation(inputs={}, context={})
