from __future__ import annotations

import math
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

import pytest

from module0_registry import (
    AFFINITY_AXES,
    Module0Registry,
    RegistryLoadError,
    build_environmental_affinity_context,
    compute_iq_and_eq_profile,
    score_and_sample_primitives,
    score_passive_survival_domains,
)
from module0_registry.validators import parse_emergent_params

DATA = Path(__file__).resolve().parents[2] / "modules" / "0_registry" / "data"


def test_live_snapshot_and_all_affinity_vectors_are_canonical() -> None:
    snap = Module0Registry.require_live_snapshot(DATA)
    assert snap.state == "ready_immutable"
    assert snap.any_fallback is False
    assert snap.cross_ref_warnings == ()
    assert snap.s0c.affinity_axes == AFFINITY_AXES
    assert len(snap.s0a.polymers) == 12
    assert len(snap.s0c.physical_primitives) == 14
    assert len(snap.s0c.exotic_primitives) == 11

    vectors = [p.affinity_vector for p in snap.s0a.polymers.values()]
    vectors += [p.affinity_vector for p in snap.s0c.physical_primitives.values()]
    vectors += [p.affinity_vector for p in snap.s0c.exotic_primitives.values()]
    assert all(len(v) == 16 and math.isclose(math.sqrt(sum(x*x for x in v)), 1.0, abs_tol=1e-4) for v in vectors)


def test_nested_emergent_params_are_recursively_immutable() -> None:
    frozen, warning = parse_emergent_params({"nested": {"values": [1, 2, 3]}})
    assert warning is None
    assert isinstance(frozen, MappingProxyType)
    assert isinstance(frozen["nested"], MappingProxyType)
    assert frozen["nested"]["values"] == (1, 2, 3)
    with pytest.raises(TypeError):
        frozen["nested"]["new"] = True


def test_sampler_accepts_both_supported_calling_conventions() -> None:
    snap = Module0Registry.require_live_snapshot(DATA)
    context = build_environmental_affinity_context(
        temp_K=245.0,
        pressure_atm=0.8,
        medium_state="LIQUID",
        metabolic_rate=80.0,
        role_intent="MOBILITY",
        realm_bleed_level=0.1,
    )
    a = score_and_sample_primitives(snap, context, seed=17, k=4)
    b = score_and_sample_primitives(context, snapshot=snap, seed=17, k=4)
    c = score_and_sample_primitives(snapshot=snap, context_vector=context, seed=17, k=4)
    assert [x.primitive_id for x in a] == [x.primitive_id for x in b] == [x.primitive_id for x in c]
    assert all(0.0 <= x.probability <= 1.0 for x in a)


def test_geology_uses_physical_habitat_strata_and_progression_contracts() -> None:
    snap = Module0Registry.require_live_snapshot(DATA)
    assert len(snap.s0b.perturbations) == 8
    assert len(snap.s0d.passive_domains) == 16
    assert len(snap.s0d.progression.flora_strata) == 6
    assert snap.s0d.progression.ability_layers[2].min_abilities == 2
    invalid = {"AIR", "LIQUID", "SOLID", "PLASMA", "SUPERCRITICAL", "COMPOUND"}
    for item in snap.s0b.perturbations.values():
        assert item.affected_biome_strata
        assert not (set(item.affected_biome_strata) & invalid)
        assert isinstance(item.refugia_survival_bias, Mapping)
        assert item.biome_connectivity_mode in {"OPEN", "CLOSE", "NEUTRAL"}


def test_polymer_based_iq_profile_derives_module0a_biomechanics() -> None:
    snap = Module0Registry.require_live_snapshot(DATA)
    stats = dict(snap.s0d.progression.neural_profile.reference_stats)
    result = compute_iq_and_eq_profile(
        snap, stats, "POLYPEPTIDE", {}, solvent_id="H2O"
    )
    assert result.polymer_id == "POLYPEPTIDE"
    assert result.nerve_signal_velocity_m_s > 0
    assert result.metabolic_drag_coefficient >= 0
    assert result.iq_equivalent == pytest.approx(99.6, abs=0.02)


def test_required_stat_vectors_reject_missing_values() -> None:
    snap = Module0Registry.require_live_snapshot(DATA)
    with pytest.raises(ValueError, match="missing required stats"):
        compute_iq_and_eq_profile(snap, {}, "POLYPEPTIDE", {}, solvent_id="H2O")

    env = {
        "temp_swing_K": 25.0,
        "pressure_atm": 1.0,
        "radiation_flux": 0.1,
        "hazard_index": 0.1,
        "solvent_volatility": 0.1,
        "realm_bleed": 0.1,
        "medium_state": "LIQUID",
    }
    with pytest.raises(ValueError, match="missing required stats"):
        score_passive_survival_domains(snap, env, {}, "POLYPEPTIDE")


def test_strict_registry_rejects_truncated_unreferenced_inventory(tmp_path: Path) -> None:
    import csv
    import shutil

    data = Path(shutil.copytree(DATA, tmp_path / "data"))
    material_file = data / "0f" / "tailoring_materials.csv"
    with material_file.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
        fieldnames = list(rows[0])
    # Removing a valid, unreferenced catalogue row must still be detected.
    with material_file.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows[:-1])

    with pytest.raises(RegistryLoadError, match="inventory 0F tailoring materials: expected 6, found 5"):
        Module0Registry(data).load(strict=True)

    lenient = Module0Registry(data).load(strict=False)
    assert lenient.state == "quarantined_data"
    assert any("inventory 0F tailoring materials" in item for item in lenient.cross_ref_warnings)
    with pytest.raises(RegistryLoadError):
        Module0Registry.require_live_snapshot(data)


def test_sampler_realm_gate_only_returns_valid_primitives() -> None:
    snap = Module0Registry.require_live_snapshot(DATA)
    context = build_environmental_affinity_context(
        temp_K=290.0,
        pressure_atm=1.0,
        medium_state="AIR",
        metabolic_rate=50.0,
        role_intent="MOBILITY",
    )
    matches = score_and_sample_primitives(
        snap, context, active_realm_level="AIR", seed=9, k=6
    )
    assert matches
    assert all("AIR" in item.valid_realm_levels for item in matches)

    chosen_id = next(iter(snap.s0c.physical_primitives))
    valid = snap.s0c.physical_primitives[chosen_id].valid_realm_levels
    invalid_realm = next(level for level in ("SOLID", "LIQUID", "AIR", "PLASMA", "SUPERCRITICAL", "COMPOUND") if level not in valid)
    with pytest.raises(ValueError, match="No eligible primitives"):
        score_and_sample_primitives(
            snap, context, candidate_ids=[chosen_id],
            active_realm_level=invalid_realm, seed=9,
        )
