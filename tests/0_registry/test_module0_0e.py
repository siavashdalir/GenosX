"""Pytest verification suite for Module 0E (anatomy_bias_db)."""

from __future__ import annotations

from pathlib import Path

from module0_registry.evaluators_0e import evaluate_morphology_attractors
from module0_registry.loader_0d import Module0Registry0D
from module0_registry.loader_0e import Module0Registry0E

ROOT_DATA = Path(__file__).resolve().parents[2] / "modules" / "0_registry" / "data"


def test_load_production_0e_with_0d_cross_refs() -> None:
    snap_0d = Module0Registry0D(ROOT_DATA / "0d").load(strict=True)
    snap_0e = Module0Registry0E(
        ROOT_DATA / "0e",
        valid_0d_stats=set(snap_0d.stats.keys()),
        valid_0d_purity_axes=set(snap_0d.purity_axes),
    ).load(strict=True)

    assert not snap_0e.is_fallback
    assert len(snap_0e.bias_profiles) == 3
    assert len(snap_0e.hero_archetypes) == 5
    assert snap_0e.human_host_archetype.predator_seed_enabled is True
    assert snap_0e.bias_profiles["EARTH_STRICT"].flora_defaults.matte_shading_enforced is True


def test_morphology_attractors_earth_vs_unbiased() -> None:
    snap_0e = Module0Registry0E(ROOT_DATA / "0e").load(strict=True)
    purity = {
        "Predation": 0.85,
        "Evasion": 0.60,
        "Environmental": 0.50,
        "Social_Mutual": 0.70,
        "Realm": 0.30,
    }

    earth = evaluate_morphology_attractors(
        snap_0e, "EARTH_STRICT", purity, neuromuscular_coordination_norm=0.80, hero_archetype_id="Quadruped_Mammal"
    )
    alien = evaluate_morphology_attractors(
        snap_0e, "UNBIASED_ALIEN", purity, neuromuscular_coordination_norm=0.80, hero_archetype_id="Arthropod"
    )

    assert earth.effective_shrinkwrap_pull > alien.effective_shrinkwrap_pull
    assert earth.meets_beauty_floor is True
    assert len(alien.recommended_gait_phases) == 6
