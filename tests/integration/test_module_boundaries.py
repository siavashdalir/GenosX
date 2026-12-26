from __future__ import annotations

from pathlib import Path

import pytest

from module0_registry import Module0Registry
from module1_world_engine.m0_adapter import load_module0_context
from module2_chemistry_realm.adapters_m1 import Module1BundleAdapter
from module3_evolution_engine.io_loader import load_world_inputs

ROOT = Path(__file__).resolve().parents[2]
M0_DATA = ROOT / "modules" / "0_registry" / "data"
M1_OUTPUTS = ROOT / "archive" / "v0" / "1_worlds" / "outputs"
M2_OUTPUTS = ROOT / "archive" / "v0" / "2_chemistry" / "outputs"
WORLDS = ("boron_nitrogen", "cryogenic_silane", "earth_prime", "nyx_sterile", "siloxane_dense", "sulfur_chain")


def test_current_module0_registry_loads_without_fallback() -> None:
    snapshot = Module0Registry(M0_DATA).load(strict=True)
    assert snapshot.any_fallback is False
    assert snapshot.state == "ready_immutable"


def test_archived_module1_adapter_reads_current_module0_registry() -> None:
    context = load_module0_context(data_root=M0_DATA)
    assert context.fallback_active is False


@pytest.mark.parametrize("world_id", WORLDS)
def test_module1_output_bundle_is_accepted_by_module2_adapter(world_id: str) -> None:
    bundle = Module1BundleAdapter().load_bundle(M1_OUTPUTS / world_id)
    assert bundle.world_id == world_id
    assert bundle.biomes


@pytest.mark.parametrize("world_id", WORLDS)
def test_module1_and_module2_outputs_join_for_module3a(world_id: str) -> None:
    inputs = load_world_inputs(world_id, M1_OUTPUTS, M2_OUTPUTS)
    assert inputs.world_id == world_id
    assert inputs.biomes
