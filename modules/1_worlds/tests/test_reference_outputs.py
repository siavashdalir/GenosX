from __future__ import annotations
import csv, hashlib, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "docs" / "final_six_world_summary.json"


def test_final_reference_matrix_covers_all_six_worlds():
    report = json.loads(REFERENCE.read_text(encoding="utf-8"))
    worlds = {w["world_id"]: w for w in report["worlds"]}
    assert set(worlds) == {"earth_prime", "boron_nitrogen", "cryogenic_silane", "siloxane_dense", "sulfur_chain", "nyx_sterile"}
    assert worlds["earth_prime"]["viability"] == "STERILE_WORLD"
    assert worlds["nyx_sterile"]["viability"] == "STERILE_WORLD"
    for wid in ("boron_nitrogen", "cryogenic_silane", "siloxane_dense", "sulfur_chain"):
        assert worlds[wid]["viability"] == "VIABLE_LIFE"


def test_viability_requires_redox_and_catalyst_gate():
    report = json.loads(REFERENCE.read_text(encoding="utf-8"))
    worlds = {w["world_id"]: w for w in report["worlds"]}
    earth = worlds["earth_prime"]
    assert earth["gate"] is False
    assert earth["gate_metrics"]["catalytic_score"] == 0.0
    nyx = worlds["nyx_sterile"]
    assert nyx["gate"] is False
    assert nyx["gate_metrics"]["redox_score"] == 0.0


def test_pocket_counts_are_physics_selected_not_quota_claims():
    report = json.loads(REFERENCE.read_text(encoding="utf-8"))
    for world in report["worlds"]:
        assert world["pockets"] <= 360
        if world["world_id"] == "nyx_sterile":
            assert world["pockets"] == 0
    assert report["worlds"][[w["world_id"] for w in report["worlds"]].index("earth_prime")]["pockets"] == 36


def test_module2_compatibility_report_has_all_worlds():
    path = ROOT / "docs" / "module2_compatibility_results.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data
    raw = json.dumps(data).lower()
    for wid in ("earth_prime", "boron_nitrogen", "cryogenic_silane", "siloxane_dense", "sulfur_chain", "nyx_sterile"):
        assert wid in raw