"""End-to-end integration and thread-safety tests for Module 0 (0A-0G)."""

from __future__ import annotations

import threading
from pathlib import Path

from module0_registry import (
    Module0Registry,
    compute_mobility_and_buoyancy,
    discover_viable_chemical_backbones,
    evaluate_ecological_interaction,
    evaluate_exotic_activation,
    evaluate_morphology_attractors,
    evaluate_tailored_garment,
    evaluate_tier_compounding,
    generate_capture_minigame_params,
    resolve_element_state_primitive,
)

ROOT_DATA = Path(__file__).resolve().parents[2] / "modules" / "0_registry" / "data"


def test_master_registry_loads_and_cross_validates_strictly() -> None:
    reg = Module0Registry(ROOT_DATA)
    snap = reg.load(strict=True)

    assert reg.state == "ready_immutable"
    assert not snap.any_fallback
    assert snap.cross_ref_warnings == ()
    assert len(snap.s0a.elements) == 26
    assert len(snap.s0b.states) == 11
    assert len(snap.s0c.exotic_primitives) == 11
    assert len(snap.s0d.stats) == 19
    assert len(snap.s0e.bias_profiles) == 3
    assert len(snap.s0f.materials) == 6


def test_end_to_end_downstream_simulation_pipeline() -> None:
    snap = Module0Registry(ROOT_DATA).load(strict=True)

    # Module 1 -> Module 2: Discover chemical backbones on a warm high-pressure CO2/H2SO4 world
    viables = discover_viable_chemical_backbones(snap.s0a, temp_K=330.0, atm_pressure=80.0)
    assert len(viables) > 0
    top = viables[0]

    # Map solvent to 0B state & compute mobility
    solvent = snap.s0a.elements[top.solvent_id]
    state_0b = resolve_element_state_primitive(snap.s0b, solvent, top.solvent_phase)
    mob = compute_mobility_and_buoyancy(
        state_0b,
        creature_density_g_cm3=snap.s0a.polymers[top.polymer_id].polymer_density_g_cm3,
        medium_density_g_cm3=solvent.density_g_cm3,
    )
    assert mob.net_locomotion_efficiency > 0.0

    # Module 3: Evaluate exotic activation, compounding, ecology, and capture minigame
    exotic_res = evaluate_exotic_activation(
        snap.s0c.exotic_primitives["ENTROPY_SIPHON"],
        mass_kg=45.0,
        complexity_tier=3,
        realm_purity=0.75,
        active_realm_level=state_0b.realm_level,
        available_energy=100.0,
        satisfied_preconditions=frozenset({"LINE_OF_SIGHT"}),
    )
    assert exotic_res.allowed

    comp = evaluate_tier_compounding(
        snap.s0d,
        stat_values={"intelligence": 140.0, "perception": 120.0, "evasion": 110.0, "strength": 130.0},
        metabolic_surplus=0.65,
    )
    assert comp.extinction_risk == 0.0

    eco = evaluate_ecological_interaction(
        snap.s0d,
        snap.s0d.ecological_rules["TAMING_SOCIAL"],
        initiator_stats={"charisma_social": 160.0, "intelligence": 150.0, "perception": 130.0},
        target_stats={"charisma_social": 40.0, "intelligence": 50.0},
        attack_vector={"SENSORY_OVERLOAD": 0.2},
        target_vulnerability={"SENSORY_OVERLOAD": 0.3},
        initiator_purity={"Social_Mutual": 0.8},
    )
    assert 0.0 < eco.success_probability < 1.0

    minigame = generate_capture_minigame_params(
        snap.s0d.minigame_templates["CHARISMA_HARMONY_CALL"],
        player_stat_value=95.0,
        target_difficulty=0.5,
    )
    assert minigame.effective_window_ms > 500.0

    # Module 4/5/7: Evaluate morphology grace & tailored garment
    morph = evaluate_morphology_attractors(
        snap.s0e,
        bias_mode="RELATABLE_ALIEN",
        purity_scores={"Predation": 0.5, "Evasion": 0.7, "Environmental": 0.8, "Social_Mutual": 0.8, "Realm": 0.75},
        neuromuscular_coordination_norm=0.75,
        hero_archetype_id="Humanoid",
    )
    garment = evaluate_tailored_garment(
        snap.s0f,
        material_id="REALM_MEMBRANE",
        component_ids=("TORSO_SHELL_PANEL", "COLLAR_LAPEL"),
        grooming_state="OILED_SLICK",
        hero_archetype_id=morph.hero_archetype_id,
    )
    assert garment.effective_armor > 0.0


def test_atomic_reload_is_thread_safe_for_concurrent_readers() -> None:
    reg = Module0Registry(ROOT_DATA)
    reg.load(strict=True)
    errors: list[Exception] = []

    def reader() -> None:
        try:
            for _ in range(25):
                snap = reg.snapshot
                assert len(snap.s0a.elements) == 26
        except Exception as exc:
            errors.append(exc)

    def reloader() -> None:
        try:
            for _ in range(5):
                reg.reload(strict=True)
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=reader) for _ in range(4)] + [
        threading.Thread(target=reloader)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert errors == []
