from pathlib import Path
import pytest
from genosx_core import CapabilityRegistry, PayloadValidationError
ROOT=Path(__file__).resolve().parents[2]

def test_module_owned_contracts_and_capabilities_load():
    r=CapabilityRegistry.load(ROOT/"contracts"/"registry.json")
    assert set(r.modules)=={"0_registry","1_worlds"}
    assert len(r.list_capabilities())==13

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


def test_ev05_kepler_contour_builder_contract_is_registered_and_validated():
    r = CapabilityRegistry.load(ROOT/"contracts"/"registry.json")
    assert r.implementation_target(
        "module1.ev05.kepler_dr25_contour.generate", "1.0.0"
    ) == (
        "module1_world_engine.capability_adapters",
        "build_kepler_dr25_contour",
    )
    r.validate_payload(
        "module1.ev05.kepler_dr25_contour.generate",
        "inputs",
        {
            "contour_request": {
                "target_id": "3429335",
                "target_parameters": {
                    "stellar_radius_solar": 0.798,
                    "logg_cgs": 4.578,
                    "effective_temperature_K": 5554.0,
                    "cdpp_slope_long": -0.4564,
                    "cdpp_slope_short": -0.7051,
                    "duty_cycle": 0.874,
                    "data_span_days": 1458.93,
                    "limb_darkening_coefficients": [0.4869, 0.0534, 0.5129, -0.3007],
                },
                "data_root": "/srv/genosx/kepler-dr25",
                "period_days": [1.0, 10.0],
                "planet_radius_earth": [1.0, 2.0],
                "numpy_random_seed": 20261228,
            }
        },
    )
    with pytest.raises(PayloadValidationError):
        r.validate_payload(
            "module1.ev05.kepler_dr25_contour.generate",
            "inputs",
            {"contour_request": {
                "target_id": "KIC-3429335",
                "target_parameters": {},
                "data_root": "/srv/genosx/kepler-dr25",
                "period_days": [1.0, 1.0],
                "planet_radius_earth": [1.0, 2.0],
                "numpy_random_seed": -1,
            }},
        )


def test_ev05_kepler_asset_acquisition_contract_is_registered_and_validated():
    r = CapabilityRegistry.load(ROOT/"contracts"/"registry.json")
    assert r.implementation_target(
        "module1.ev05.kepler_dr25_assets.acquire", "1.0.0"
    ) == (
        "module1_world_engine.capability_adapters",
        "acquire_kepler_dr25_source_assets",
    )
    r.validate_payload(
        "module1.ev05.kepler_dr25_assets.acquire",
        "inputs",
        {"acquisition_request": {
            "target_id": "3429335",
            "destination_directory": "/srv/genosx/kepler-dr25/kic-3429335",
            "timeout_seconds": 45.0,
        }},
    )
    with pytest.raises(PayloadValidationError):
        r.validate_payload(
            "module1.ev05.kepler_dr25_assets.acquire",
            "inputs",
            {"acquisition_request": {
                "target_id": "not-a-kic",
                "destination_directory": "/srv/genosx/kepler-dr25",
                "timeout_seconds": 999,
            }},
        )
