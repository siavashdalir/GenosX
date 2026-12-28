from pathlib import Path
import pytest
from genosx_core import CapabilityRegistry, PayloadValidationError
ROOT=Path(__file__).resolve().parents[2]

def test_module_owned_contracts_and_capabilities_load():
    r=CapabilityRegistry.load(ROOT/"contracts"/"registry.json")
    assert set(r.modules)=={"0_registry","1_worlds"}
    assert len(r.list_capabilities())==12

def test_versioned_resolution_does_not_import_implementation():
    r=CapabilityRegistry.load(ROOT/"contracts"/"registry.json")
    assert r.implementation_target("module1.ev01.catalogue_sizing","1.0.0")==("module1_world_engine.capability_adapters","calculate_catalogue_sizing")
    with pytest.raises(LookupError): r.resolve("module1.ev01.catalogue_sizing","2.0.0")
    with pytest.raises(KeyError): r.resolve("module1.unknown")

def test_ev01_schema_validation_and_required_ports():
    r=CapabilityRegistry.load(ROOT/"contracts"/"registry.json")
    r.validate_payload("module1.ev01.catalogue_sizing","inputs",{"sizing_request":{"canonical_life_enabled_systems":6}})
    with pytest.raises(PayloadValidationError): r.validate_payload("module1.ev01.catalogue_sizing","inputs",{"sizing_request":{"canonical_life_enabled_systems":0}})
    with pytest.raises(PayloadValidationError): r.validate_payload("module1.ev01.catalogue_sizing","inputs",{})
