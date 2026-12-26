"""v3.0 verification gates, run against the real data/0a..0f directory."""

from __future__ import annotations

import collections
import itertools
import json
import math
import random
import shutil
from pathlib import Path

import pytest

from module0_registry import (
    AFFINITY_AXES,
    Module0Registry,
    RegistryLoadError,
    build_environmental_affinity_context,
    compute_ability_layer_budgets,
    compute_iq_and_eq_profile,
    consolidate_organ_slots,
    evaluate_morphology_attractors,
    evaluate_perturbation_stress,
    evaluate_polymer_biomechanics,
    parse_emergent_params,
    resolve_companion_level,
    resolve_contextual_backlash,
    score_and_sample_primitives,
    score_passive_survival_domains,
)

ROOT = Path(__file__).resolve().parents[2] / "modules" / "0_registry"
DATA = ROOT / "data"
DATA_FILES = sorted(p.relative_to(DATA).as_posix() for p in DATA.glob("0*/*.*"))


@pytest.fixture(scope="module")
def snap():
    return Module0Registry.require_live_snapshot(DATA)


def _copy_data(tmp_path: Path) -> Path:
    return Path(shutil.copytree(DATA, tmp_path / "data"))


def _edit_json(path: Path, mutate) -> None:
    doc = json.loads(path.read_text(encoding="utf-8"))
    mutate(doc)
    path.write_text(json.dumps(doc), encoding="utf-8")


# ---------------- strict live loading ----------------
def test_require_live_snapshot_is_clean(snap) -> None:
    assert not snap.any_fallback
    assert snap.cross_ref_warnings == ()


@pytest.mark.parametrize("relative", DATA_FILES)
@pytest.mark.parametrize("damage", ["missing", "corrupt"])
def test_missing_or_corrupt_file_hard_fails(tmp_path: Path, relative: str, damage: str) -> None:
    data = _copy_data(tmp_path)
    target = data / relative
    if damage == "missing":
        target.unlink()
    else:
        target.write_text("{not valid", encoding="utf-8")
    for strict in (True, False):
        with pytest.raises(RegistryLoadError):
            Module0Registry(data).load(strict=strict)
    with pytest.raises(RegistryLoadError):
        Module0Registry.require_live_snapshot(data)


def test_failed_reload_keeps_last_good_snapshot(tmp_path: Path) -> None:
    data = _copy_data(tmp_path)
    registry = Module0Registry(data)
    good = registry.load()
    (data / "0d" / "stat_taxonomy.json").unlink()
    with pytest.raises(RegistryLoadError):
        registry.reload()
    assert registry.snapshot is good
    assert registry.state == "load_failed"


def test_default_load_is_strict_and_lenient_mode_reports(tmp_path: Path) -> None:
    data = _copy_data(tmp_path)
    _edit_json(
        data / "0c" / "exotic_primitives_matrix.json",
        lambda d: d["exotic_primitives"][0].update(affinity_vector=[0.0] * 16),
    )
    with pytest.raises(RegistryLoadError):
        Module0Registry(data).load()
    lenient = Module0Registry(data).load(strict=False)
    assert any("SPATIAL_DISCONTINUITY" in w for w in lenient.cross_ref_warnings)
    assert "SPATIAL_DISCONTINUITY" not in lenient.s0c.exotic_primitives


def test_no_stub_or_fallback_code_remains() -> None:
    banned = ["INJECTED_" + "TEST_SNAPSHOT", "0C" + ".test", "build_" + "fallback",
              "_install_module0_" + "stub"]
    sources = [*ROOT.glob("module0_registry/*.py"), *ROOT.glob("tests/*.py")]
    for path in sources:
        text = path.read_text(encoding="utf-8")
        assert not [b for b in banned if b in text], path.name


# ---------------- affinity vectors ----------------
def test_every_affinity_vector_is_unit_length(snap) -> None:
    records = [*snap.s0a.polymers.values(), *snap.s0c.physical_primitives.values(),
               *snap.s0c.exotic_primitives.values()]
    assert len(records) == 12 + 14 + 11
    for record in records:
        assert len(record.affinity_vector) == 16
        assert math.sqrt(sum(v * v for v in record.affinity_vector)) == pytest.approx(1.0, abs=1e-4)


def test_medium_affinity_agrees_with_valid_realms(snap) -> None:
    media = {"medium_air_aerosol": "AIR", "medium_liquid_solvent": "LIQUID",
             "medium_solid_lithic": "SOLID", "medium_plasma_em": "PLASMA"}
    for p in [*snap.s0c.physical_primitives.values(), *snap.s0c.exotic_primitives.values()]:
        for axis, realm in media.items():
            if p.affinity_vector[AFFINITY_AXES.index(axis)] > 0:
                assert realm in p.valid_realm_levels, (p.id, realm)


@pytest.mark.parametrize("bad", [[0.0] * 16, [1.0] * 16, [1.0] * 15])
def test_bad_affinity_vectors_are_rejected(tmp_path: Path, bad) -> None:
    data = _copy_data(tmp_path)
    _edit_json(
        data / "0a" / "polymer_chains.json",
        lambda d: d["polymer_families"]["ORGANIC_CARBON"]["polymers"][0].update(affinity_vector=bad),
    )
    with pytest.raises(RegistryLoadError):
        Module0Registry(data).load()


# ---------------- sampling ----------------
NAMED_ENVIRONMENTS = [
    (95, 1.5, "LIQUID"), (290, 1.0, "AIR"), (650, 250.0, "SUPERCRITICAL"),
    (280, 600.0, "SOLID"), (900, 0.05, "PLASMA"),
]


def _grid():
    return [
        build_environmental_affinity_context(*combo)
        for combo in itertools.product(
            (95, 290, 650), (0.01, 1, 300),
            ("AIR", "LIQUID", "SOLID", "PLASMA", "SUPERCRITICAL", "COMPOUND"),
            (20, 180), ("COGNITIVE", "DEFENSIVE", "PREDATORY", "MOBILITY", "BALANCED"), (0.0, 0.9),
        )
    ]


@pytest.mark.parametrize("pool,size", [("PHYSICAL", 14), ("EXOTIC", 11)])
def test_diversity_sweep(snap, pool: str, size: int) -> None:
    contexts = [
        build_environmental_affinity_context(t, p, m, 100, role)
        for (t, p, m) in NAMED_ENVIRONMENTS
        for role in ("COGNITIVE", "DEFENSIVE", "PREDATORY", "MOBILITY")
    ]
    sampled = {
        score_and_sample_primitives(snap, c, pool_type=pool, seed=s)[0].primitive_id
        for c in contexts for s in range(20)
    }
    assert len(sampled) == size

    # Stronger than sampling coverage: every primitive must be the best fit somewhere,
    # and none may be the best fit almost everywhere.
    wins: collections.Counter = collections.Counter()
    grid = _grid()
    for context in grid:
        matches = score_and_sample_primitives(snap, context, pool_type=pool, k=size)
        wins[max(matches, key=lambda m: m.affinity).primitive_id] += 1
    assert len(wins) == size
    assert max(wins.values()) / len(grid) < 0.25


def test_sampler_is_deterministic_pure_and_dampens_repeats(snap) -> None:
    ctx = build_environmental_affinity_context(290, 1, "LIQUID", 80, "PREDATORY")
    state = random.getstate()
    first = score_and_sample_primitives(snap, ctx, seed=7, k=5)
    assert first == score_and_sample_primitives(snap, ctx, seed=7, k=5)
    assert random.getstate() == state
    assert len({m.primitive_id for m in first}) == 5

    ids = ["SONAR_PULSE", "TOXIN_SYNTH", "JET_PROPULSION"]
    assert score_and_sample_primitives(snap, ctx, ids, seed=3, k=3) == \
        score_and_sample_primitives(snap, ctx, ids[::-1], seed=3, k=3)

    def score(selected):
        hits = score_and_sample_primitives(snap, ctx, ids, already_selected_ids=selected, k=3)
        return next(m for m in hits if m.primitive_id == "SONAR_PULSE")

    assert score(["SONAR_PULSE"]).adjusted_score == pytest.approx(score([]).adjusted_score - 0.35)


def test_sampler_raises_instead_of_defaulting(snap) -> None:
    ctx = build_environmental_affinity_context(290, 1, "PLASMA", 80)
    with pytest.raises(ValueError):
        score_and_sample_primitives(snap, ctx, ["NOPE"])
    with pytest.raises(ValueError):
        score_and_sample_primitives(snap, ctx, ["LIFT_SURFACE"], active_realm_level="PLASMA")
    for m in score_and_sample_primitives(snap, ctx, k=25, active_realm_level="PLASMA"):
        assert "PLASMA" in m.valid_realm_levels


# ---------------- backlash ----------------
def test_backlash_depends_on_host_and_medium(snap) -> None:
    hosts = {
        "POLYPEPTIDE": ("H2O", "LIQUID"),
        "SILOXANE_POLYMER": ("H2SO4", "SUPERCRITICAL"),
        "LIQUID_METAL_AMALGAM_NETWORK": ("Hg", "PLASMA"),
        "SULFUR_CHAIN_CHALCOGENIDE": ("H2S", "SOLID"),
    }
    primitives = [*snap.s0c.physical_primitives, *snap.s0c.exotic_primitives]
    profiles = {}
    for polymer, (solvent, medium) in hosts.items():
        outcomes = [resolve_contextual_backlash(snap, p, polymer, solvent, medium) for p in primitives]
        assert all(0.0 < o.severity <= 1.0 for o in outcomes)
        assert len({o.family_id for o in outcomes}) >= 4
        profiles[polymer] = tuple(o.candidate_probabilities for o in outcomes)
    assert len(set(profiles.values())) == len(hosts)

    def odds(polymer, solvent, medium):
        out = resolve_contextual_backlash(snap, "ENTROPY_SIPHON", polymer, solvent, medium)
        return dict(out.candidate_probabilities)

    assert odds("POLYPEPTIDE", "H2O", "LIQUID")["THERMAL_DENATURATION"] > \
        odds("SILOXANE_POLYMER", "H2O", "LIQUID")["THERMAL_DENATURATION"]
    assert odds("SILOXANE_POLYMER", "H2O", "LIQUID")["MEMBRANE_POROSITY"] > \
        odds("POLYPEPTIDE", "H2O", "LIQUID")["MEMBRANE_POROSITY"]

    def eddy(polymer, solvent):
        out = resolve_contextual_backlash(snap, "ELECTRO_DISCHARGE", polymer, solvent, "LIQUID")
        return dict(out.candidate_probabilities)["EM_EDDY_LAG"]

    assert eddy("LIQUID_METAL_AMALGAM_NETWORK", "Hg") > eddy("POLYPEPTIDE", "H2O")
    a = resolve_contextual_backlash(snap, "ELECTRO_DISCHARGE", "POLYPEPTIDE", "H2O", "LIQUID", seed=4)
    assert a == resolve_contextual_backlash(
        snap, "ELECTRO_DISCHARGE", "POLYPEPTIDE", "H2O", "LIQUID", seed=4)


# ---------------- geology ----------------
def test_timescale_and_all_perturbations(snap) -> None:
    ts = snap.s0b.timescale
    assert ts.eon_count_range == (3, 4) and len(ts.eon_slots) == 4
    assert len(snap.s0b.perturbations) == 8
    for pid, desc in snap.s0b.perturbations.items():
        severity = sum(desc.severity_range) / 2
        open_ = evaluate_perturbation_stress(snap, pid, severity, 0.0)
        deep = evaluate_perturbation_stress(snap, pid, severity, 1.0, has_refugia=True)
        assert 0.0 <= deep.effective_stress < open_.effective_stress <= 1.0
    with pytest.raises(ValueError):
        evaluate_perturbation_stress(snap, "IMPACT_BOTTLENECK", 0.2, 0.0)
    assert evaluate_perturbation_stress(snap, "IMPACT_BOTTLENECK", 0.9, 0).boundary_class == "EON"


# ---------------- passive domains ----------------
def test_all_sixteen_domains_respond_to_environment(snap) -> None:
    stats = dict(snap.s0e.human_host_archetype.baseline_stats)
    rng = random.Random(1)
    seen: dict[str, set] = collections.defaultdict(set)
    for medium in ("AIR", "LIQUID", "SOLID", "PLASMA", "SUPERCRITICAL", "COMPOUND"):
        for _ in range(10):
            env = {"temp_swing_K": rng.uniform(0, 120), "pressure_atm": 10 ** rng.uniform(-2, 3),
                   "radiation_flux": rng.random(), "hazard_index": rng.random(),
                   "solvent_volatility": rng.random(), "realm_bleed": rng.random(),
                   "medium_state": medium}
            for r in score_passive_survival_domains(snap, env, stats, "POLYPEPTIDE"):
                if r.supported:
                    seen[r.domain_id].add(r.score)
    assert len(seen) == 16
    assert all(len(v) > 1 for v in seen.values())
    assert len(score_passive_survival_domains(snap, env, stats, "POLYPEPTIDE", top_k=3)) == 3


# ---------------- neural profile ----------------
def test_compensation_carries_high_drag_polymer_past_100(snap) -> None:
    polymer = snap.s0a.polymers["SILOXANE_POLYMER"]
    bio = evaluate_polymer_biomechanics(
        polymer, snap.s0a.elements["H2SO4"],
        tuple(snap.s0a.elements[i] for i in polymer.backbone_element_ids), temp_K=450)
    stats = {"intelligence": 140, "tech_potential": 160, "perception": 130,
             "neuromuscular_coordination": 130, "charisma_social": 130}
    args = (snap, stats, bio.nerve_signal_velocity_m_s, bio.metabolic_drag_coefficient)
    plain = compute_iq_and_eq_profile(*args)
    adapted = compute_iq_and_eq_profile(*args, 0.9, 0.9, 0.9)
    assert plain.iq_equivalent < 100 <= adapted.iq_equivalent
    assert not plain.tech_capable_flag and adapted.tech_capable_flag

    host = compute_iq_and_eq_profile(snap, dict(snap.s0d.progression.neural_profile.reference_stats),
                                     57.0, 0.114)
    assert host.iq_equivalent == pytest.approx(100.0)


# ---------------- progression and flora ----------------
def test_ability_pyramid_organs_and_companions(snap) -> None:
    for stress in (0.0, 0.5, 1.0, 2.0):
        counts = [b.ability_count for b in compute_ability_layer_budgets(snap, stress, stress)]
        assert counts == sorted(counts, reverse=True)
        assert counts[0] >= 4 and counts[5] <= 3
    assert compute_ability_layer_budgets(snap, 0, 0)[0].ability_count == 4
    assert compute_ability_layer_budgets(snap, 1, 1)[0].ability_count == 12
    assert compute_ability_layer_budgets(snap, 2, 2)[0].ability_count > 12

    organs = consolidate_organ_slots(
        snap, [*snap.s0c.physical_primitives, *snap.s0c.exotic_primitives])
    assert sum(len(v) for v in organs.primitives_by_slot.values()) == 25
    assert organs.total_organs <= 24

    assert resolve_companion_level(snap, 0.0).unlocked_layers == (1,)
    assert resolve_companion_level(snap, 1.0).level == 6


def test_six_flora_strata(snap) -> None:
    flora = snap.s0d.progression.flora_strata
    assert len(flora) == 6
    assert flora["ACTIVE_DEFENSE_CARNIVOROUS"].min_layer1_defense_abilities >= 4
    assert all(f.max_organs <= 24 for f in flora.values())


# ---------------- 0E ----------------
@pytest.mark.parametrize("mode,floor", [
    ("EARTH_STRICT", 0.72), ("RELATABLE_ALIEN", 0.60), ("UNBIASED_ALIEN", 0.48)])
def test_grace_floors(snap, tmp_path: Path, mode: str, floor: float) -> None:
    result = evaluate_morphology_attractors(snap.s0e, mode, {}, 0.5)
    assert result.beauty_critic_grace_floor == floor
    data = _copy_data(tmp_path)
    _edit_json(
        data / "0e" / "anatomy_bias_db.json",
        lambda d: d["bias_modes"][mode]["kinematic_and_grace_attractors"].update(
            beauty_critic_grace_floor=floor - 0.01))
    with pytest.raises(RegistryLoadError):
        Module0Registry(data).load()


def test_avian_uses_its_own_gait(snap) -> None:
    avian = evaluate_morphology_attractors(snap.s0e, "EARTH_STRICT", {}, 0.5, "Avian")
    assert avian.recommended_gait_phases == (0.0, 0.0, 0.5, 0.5)


# ---------------- immutability and guards ----------------
def test_new_tables_are_read_only(snap) -> None:
    for table in (snap.s0b.perturbations, snap.s0c.backlash_families, snap.s0d.passive_domains,
                  snap.s0d.progression.flora_strata):
        with pytest.raises(TypeError):
            table["X"] = None


def test_emergent_params_byte_limit_applies_to_objects() -> None:
    parsed, warning = parse_emergent_params({"blob": "x" * 9000})
    assert dict(parsed) == {} and "byte limit" in warning
