from __future__ import annotations

import math
from pathlib import Path
from types import MappingProxyType

import pytest

from module0_registry import (
    Module0Registry,
    consolidate_organ_slots,
    resolve_companion_level_by_xp,
    resolve_contextual_backlash,
)

DATA = Path(__file__).resolve().parents[2] / "modules" / "0_registry" / "data"


@pytest.fixture(scope="module")
def snap():
    return Module0Registry.require_live_snapshot(DATA)


def test_gemini_backlash_compatibility_is_fused_and_immutable(snap):
    assert len(snap.s0c.backlash_families) == 10
    family = snap.s0c.backlash_families["EM_EDDY_LAG"]
    assert family.name == "Inductive Electromagnetic Eddy Lag"
    assert family.legacy_category == "THERMAL_SPIKE"
    assert family.recovery_cooldown_s > 0
    assert isinstance(family.emergent_params, MappingProxyType)

    assert set(snap.s0c.polymer_modifiers) == set(snap.s0a.polymers)
    assert set(snap.s0c.medium_modifiers) == {"AIR", "LIQUID", "SOLID", "PLASMA", "SUPERCRITICAL", "COMPOUND"}
    assert all(len(row) == 10 and all(value > 0 for value in row) for row in snap.s0c.polymer_modifiers.values())

    # Gemini's wider candidate sets are merged with the prior per-primitive weights.
    kinetic = snap.s0c.physical_primitives["KINETIC_BURST"]
    assert len(kinetic.backlash_candidates) >= 3
    outcome = resolve_contextual_backlash(
        snap, "KINETIC_BURST", "POLYPEPTIDE", "H2O", "AIR", seed=13
    )
    assert outcome.family_id in snap.s0c.backlash_families
    assert outcome.recovery_cooldown_s > 0
    assert math.isclose(sum(p for _, p in outcome.candidate_probabilities), 1.0, abs_tol=1e-5)


def test_canonical_eon_archetypes_and_richer_perturbation_labels(snap):
    archetypes = snap.s0b.timescale.canonical_eon_archetypes
    assert len(archetypes) == 4
    assert [item.order_index for item in archetypes] == [0, 1, 2, 3]
    assert archetypes[0].abiotic_to_biotic_gate is False
    assert archetypes[-1].abiotic_to_biotic_gate is True
    assert archetypes[0].name.startswith("Hadean")

    tidal = snap.s0b.perturbations["TIDAL_DISRUPTION"]
    assert tidal.name
    assert "INTERTIDAL" in tidal.source_affected_biome_strata
    assert "coastal" in tidal.affected_biome_strata
    assert tidal.source_duration_myr_range is not None
    assert tidal.source_refugia_survival_bias is not None
    assert isinstance(tidal.emergent_params, MappingProxyType)


def test_companion_xp_curve_and_role_to_organ_slot_routing(snap):
    assert resolve_companion_level_by_xp(snap, 0).level == 1
    assert resolve_companion_level_by_xp(snap, 399).level == 2
    assert resolve_companion_level_by_xp(snap, 400).level == 3
    level6 = resolve_companion_level_by_xp(snap, 2200)
    assert level6.level == 6
    assert level6.organ_slot_bonus == 10
    assert level6.stat_multiplier == pytest.approx(1.48)

    rules = snap.s0d.progression.organ_multiplexing
    assert rules.role_to_organ_slot["STEALTH_CONCEALMENT"] == "SENSORY_CLUSTER"
    # This role mapping intentionally supersedes the broad CAMOUFLAGE mechanism route.
    result = consolidate_organ_slots(snap, ["CHROMA_SHIFT"])
    assert result.organs_by_slot == {"SENSORY_CLUSTER": 1}


def test_passive_and_flora_semantic_descriptors_are_retained(snap):
    thermo = snap.s0d.passive_domains["THERMOREGULATION"]
    assert thermo.name == "Homeostatic Thermoregulation"
    assert thermo.description
    assert "radiation_flux" in thermo.physical_trigger_weights
    assert isinstance(thermo.emergent_params, MappingProxyType)

    microbial = snap.s0d.progression.flora_strata["MICROBIAL_MAT_BIOFILM"]
    carnivore = snap.s0d.progression.flora_strata["ACTIVE_DEFENSE_CARNIVOROUS"]
    assert microbial.name.startswith("Chemogenic")
    assert "METABOLIC_ENGINE" in microbial.primary_functional_nodes
    assert microbial.max_organs == 6
    assert carnivore.min_layer1_defense_abilities >= 4
    assert carnivore.max_organs == 18
    assert isinstance(microbial.emergent_params, MappingProxyType)


def test_all_merged_affinity_vectors_remain_l2_normalized(snap):
    records = [*snap.s0a.polymers.values(), *snap.s0c.physical_primitives.values(), *snap.s0c.exotic_primitives.values()]
    assert len(records) == 37
    for record in records:
        norm = math.sqrt(sum(value * value for value in record.affinity_vector))
        assert norm == pytest.approx(1.0, abs=1e-4), record.id
