from __future__ import annotations
import json
import os
from pathlib import Path
import pytest

try:
    from module0_registry import Module0Registry
except ModuleNotFoundError:
    Module0Registry = None

ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]

def module0_data_dir() -> Path:
    candidates = [os.environ.get("MODULE0_DATA_DIR"),
                  str(ROOT.parent / "0_registry" / "data"),
                  str(ROOT / "module0" / "module0_v3_best" / "data"),
                  str(ROOT / "module0" / "data")]
    for candidate in candidates:
        if candidate and (Path(candidate) / "0a" / "elements_db.csv").is_file():
            return Path(candidate)
    pytest.skip("Set MODULE0_DATA_DIR to the extracted authoritative Module 0 v3 data directory")

@pytest.fixture(scope="session")
def m0_data():
    return module0_data_dir()

@pytest.fixture(scope="session")
def m0_snapshot(m0_data):
    if Module0Registry is None:
        pytest.skip("Install the required sibling Module 0 package on PYTHONPATH")
    return Module0Registry.require_live_snapshot(m0_data)

@pytest.fixture(scope="session")
def configs():
    out = {}
    for path in sorted((REPO_ROOT / "fixtures" / "scenarios" / "six_worlds").glob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        out[str(raw["world_id"])] = raw
    return out

@pytest.fixture(scope="session")
def six_world_outputs(tmp_path_factory, configs, m0_snapshot, m0_data):
    from genosx_core import executor as executor_module
    from module1_world_engine.worldgen import generate_world

    # A test-only trust stub is limited to fixture setup and immediately restored.
    original_verifier = executor_module.verify_production_readiness_approval
    executor_module.verify_production_readiness_approval = (
        lambda approval, expected_commit_sha=None, **kwargs: {
            "reviewer": "test-fixture",
            "decision": "test_only",
            "signature_verified": True,
            "working_tree_clean": True,
            "running_commit_sha": "0" * 40,
        }
    )
    try:
        root = tmp_path_factory.mktemp("module1-v3-six-worlds")
        out = {}
        for world_id, config in configs.items():
            result = generate_world(
                config, root / world_id, snapshot=m0_snapshot,
                module0_data_dir=m0_data, grid_override=(64, 128),
                production_approval={"test_fixture": True},
            )
            out[world_id] = Path(result["output_dir"])
        return out
    finally:
        executor_module.verify_production_readiness_approval = original_verifier

@pytest.fixture
def allow_test_world_generation(monkeypatch):
    """Scoped fake approval used only by direct world-generation unit tests."""
    from genosx_core import executor as executor_module

    monkeypatch.setattr(
        executor_module,
        "verify_production_readiness_approval",
        lambda approval, expected_commit_sha=None, **kwargs: {
            "reviewer": "test-fixture",
            "decision": "test_only",
            "signature_verified": True,
            "working_tree_clean": True,
            "running_commit_sha": "0" * 40,
        },
    )
