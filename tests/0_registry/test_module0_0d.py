"""Pytest verification suite for Module 0D (stats, ecology, capture minigames)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from module0_registry.evaluators_0d import (
    CircularStatDependencyError,
    evaluate_ecological_interaction,
    evaluate_tier_compounding,
    generate_capture_minigame_params,
)
from module0_registry.loader_0d import Module0Registry0D

ROOT_DATA = Path(__file__).resolve().parents[2] / "modules" / "0_registry" / "data"


def test_load_production_0d_cleanly() -> None:
    snap = Module0Registry0D(ROOT_DATA / "0d").load(strict=True)
    assert not snap.is_fallback
    assert len(snap.stats) == 19
    assert "locomotion_speed" in snap.stats and "reaction_time" in snap.stats
    assert len(snap.ecological_rules) == 6
    assert len(snap.minigame_templates) == 18


def test_tier_compounding_high_intel_without_defense_drives_extinction() -> None:
    snap = Module0Registry0D(ROOT_DATA / "0d").load(strict=True)

    vulnerable_genius = evaluate_tier_compounding(
        snap,
        stat_values={
            "intelligence": 220.0,
            "perception": 160.0,
            "evasion": 5.0,
            "strength": 5.0,
            "deception": 5.0,
        },
        metabolic_surplus=0.1,
    )
    balanced_apex = evaluate_tier_compounding(
        snap,
        stat_values={
            "intelligence": 200.0,
            "perception": 180.0,
            "evasion": 160.0,
            "strength": 210.0,
            "deception": 150.0,
            "locomotion_speed": 150.0,
            "reaction_time": 160.0,
        },
        metabolic_surplus=0.8,
    )

    assert vulnerable_genius.extinction_risk > 0.5
    assert balanced_apex.extinction_risk == 0.0
    assert "APEX_PREDATOR_DRIVE" in balanced_apex.activated_macro_traits


def test_dot_product_ecology_and_minigame_scaling() -> None:
    snap = Module0Registry0D(ROOT_DATA / "0d").load(strict=True)
    pred_rule = snap.ecological_rules["PREDATION"]

    outcome = evaluate_ecological_interaction(
        snap,
        pred_rule,
        initiator_stats={"strength": 180.0, "locomotion_speed": 140.0, "reaction_time": 120.0, "perception": 110.0},
        target_stats={"evasion": 40.0, "strength": 30.0},
        attack_vector={"KINETIC_CRUSH": 0.9, "TOXIC_LYSIS": 0.2},
        target_vulnerability={"KINETIC_CRUSH": 0.85, "TOXIC_LYSIS": 0.1},
        initiator_purity={"Predation": 0.85},
    )
    assert outcome.success_probability > 0.80

    t_low = generate_capture_minigame_params(
        snap.minigame_templates["REACT_PARRY_WINDOW"], player_stat_value=10.0, target_difficulty=0.6
    )
    t_high = generate_capture_minigame_params(
        snap.minigame_templates["REACT_PARRY_WINDOW"], player_stat_value=120.0, target_difficulty=0.6
    )
    assert t_high.effective_window_ms > t_low.effective_window_ms
    assert t_high.clue_count > t_low.clue_count


def test_circular_stat_dag_raises_without_fallback(tmp_path: Path) -> None:
    stat_doc = json.loads((ROOT_DATA / "0d" / "stat_taxonomy.json").read_text(encoding="utf-8"))
    # Inject a cycle: mass -> intelligence -> ... -> mass
    stat_doc["stats"][0]["parent_stat_ids"] = ["intelligence"]

    (tmp_path / "stat_taxonomy.json").write_text(json.dumps(stat_doc), encoding="utf-8")
    (tmp_path / "ecological_interaction_rules.json").write_text(
        (ROOT_DATA / "0d" / "ecological_interaction_rules.json").read_text(encoding="utf-8")
    )
    (tmp_path / "capture_minigame_templates.json").write_text(
        (ROOT_DATA / "0d" / "capture_minigame_templates.json").read_text(encoding="utf-8")
    )

    with pytest.raises(CircularStatDependencyError):
        Module0Registry0D(tmp_path).load(strict=True)

    with pytest.raises(CircularStatDependencyError):
        Module0Registry0D(tmp_path).load(strict=False)
