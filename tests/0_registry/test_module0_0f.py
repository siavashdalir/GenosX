"""Pytest verification suite for Module 0F (tailoring_material_catalog)."""

from __future__ import annotations

from pathlib import Path

import pytest

from module0_registry.evaluators_0f import evaluate_tailored_garment
from module0_registry.loader_0a import Module0Registry0A
from module0_registry.loader_0e import Module0Registry0E
from module0_registry.loader_0f import Module0Registry0F

ROOT_DATA = Path(__file__).resolve().parents[2] / "modules" / "0_registry" / "data"


def test_load_production_0f_with_0a_and_0e_cross_refs() -> None:
    snap_0a = Module0Registry0A(ROOT_DATA / "0a").load(strict=True)
    snap_0e = Module0Registry0E(ROOT_DATA / "0e").load(strict=True)
    snap_0f = Module0Registry0F(
        ROOT_DATA / "0f",
        valid_0a_polymer_ids=set(snap_0a.polymers.keys()),
        valid_0e_hero_ids=set(snap_0e.hero_archetypes.keys()),
    ).load(strict=True)

    assert not snap_0f.is_fallback
    assert len(snap_0f.materials) == 6
    assert len(snap_0f.components) == 9
    assert set(snap_0f.fur_grooming_profiles.keys()) == {"PUFFED", "OILED_SLICK"}


def test_tailoring_loadout_and_grooming_states() -> None:
    snap_0f = Module0Registry0F(ROOT_DATA / "0f").load(strict=True)

    puffed = evaluate_tailored_garment(
        snap_0f,
        material_id="BIO_HIDE",
        component_ids=("TORSO_SHELL_PANEL", "COLLAR_LAPEL", "FOOTWEAR_BOOT"),
        grooming_state="PUFFED",
        hero_archetype_id="Humanoid",
    )
    slick = evaluate_tailored_garment(
        snap_0f,
        material_id="ORGANOMETALLIC_ALLOY",
        component_ids=("TORSO_SHELL_PANEL", "FASTENER_MAGNETIC"),
        grooming_state="OILED_SLICK",
        hero_archetype_id="Cetacean",
    )

    assert puffed.effective_fur_volume_scale > slick.effective_fur_volume_scale
    assert slick.effective_armor > puffed.effective_armor

    with pytest.raises(ValueError):
        evaluate_tailored_garment(
            snap_0f,
            material_id="BIO_HIDE",
            component_ids=("FOOTWEAR_BOOT",),
            grooming_state="PUFFED",
            hero_archetype_id="Cetacean",
        )
