"""Comprehensive pytest suite for module1_world_engine."""

from __future__ import annotations

import csv
import json
import math
import sys
import types
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType

import pytest


# ---------------------------------------------------------------------------
# Lightweight stub for module0_registry when running tests standalone
# (if real module0_registry is installed in project_root, tests still work)
# ---------------------------------------------------------------------------
def _install_module0_stub_if_missing() -> None:
    if "module0_registry" in sys.modules:
        return
    try:
        import module0_registry  # noqa: F401
        return
    except ImportError:
        pass

    @dataclass(frozen=True)
    class ElementPrimitive:
        id: str
        symbol_or_formula: str
        melt_temp_K: float
        boil_temp_K: float
        pressure_boil_slope: float = 12.0
        density_g_cm3: float = 1.0
        emergent_params: MappingProxyType = field(default_factory=lambda: MappingProxyType({}))

    @dataclass(frozen=True)
    class StateOfMatterPrimitive:
        id: str
        realm_level: str
        pool_archetype: str
        emergent_params: MappingProxyType = field(default_factory=lambda: MappingProxyType({}))

    @dataclass(frozen=True)
    class ChemicalViabilityResult:
        polymer_id: str
        viability_score: float

    @dataclass(frozen=True)
    class PoolVisualBaseline:
        baseline_ref: str

    @dataclass(frozen=True)
    class Snapshot0A:
        elements: dict[str, ElementPrimitive]

    @dataclass(frozen=True)
    class Snapshot0B:
        states: dict[str, StateOfMatterPrimitive]

    @dataclass(frozen=True)
    class Module0Snapshot:
        s0a: Snapshot0A
        s0b: Snapshot0B
        any_fallback: bool = False

    def effective_phase_temps(element: ElementPrimitive, atm_pressure: float) -> tuple[float, float]:
        boil = element.boil_temp_K + element.pressure_boil_slope * math.log(max(atm_pressure, 1e-6))
        return element.melt_temp_K, max(element.melt_temp_K + 1.0, boil)

    def determine_matter_state(element: ElementPrimitive, temp_K: float, atm_pressure: float) -> str:
        crit_t = element.emergent_params.get("critical_temp_K")
        crit_p = element.emergent_params.get("critical_pressure_atm")
        if crit_t and crit_p and temp_K >= crit_t and atm_pressure >= crit_p:
            return "SUPERCRITICAL"
        melt, boil = effective_phase_temps(element, atm_pressure)
        if temp_K < melt:
            return "SOLID"
        if temp_K < boil:
            return "LIQUID"
        return "GAS"

    def discover_viable_chemical_backbones(
        snapshot: Snapshot0A,
        temp_K: float,
        atm_pressure: float,
        available_element_abundances: dict[str, float] | None = None,
        min_viability: float = 0.25,
    ) -> list[ChemicalViabilityResult]:
        abund = available_element_abundances or {}
        if not abund:
            return []
        has_reactive = any(k in abund for k in ("H2O", "C", "H", "O", "O2", "N2", "Hg", "Ga"))
        if not has_reactive:
            return []
        if 210.0 <= temp_K <= 420.0 and atm_pressure >= 0.05:
            return [ChemicalViabilityResult("POLY_CARBON_HYDRO", 0.82)]
        if 250.0 <= temp_K <= 600.0 and "Hg" in abund and atm_pressure >= 0.05:
            return [ChemicalViabilityResult("POLY_METALLO_AMALGAM", 0.58)]
        return []

    def resolve_element_state_primitive(
        snapshot_0b: Snapshot0B, element: ElementPrimitive, phase_label: str
    ) -> StateOfMatterPrimitive:
        mapping = {
            "SOLID": "ST_CRYSTALLINE_SOLID",
            "LIQUID": "ST_POLAR_LIQUID",
            "GAS": "ST_ATMOS_GAS",
            "SUPERCRITICAL": "ST_SUPERCRITICAL_FLUID",
        }
        sid = mapping.get(phase_label, "ST_POLAR_LIQUID")
        return snapshot_0b.states[sid]

    def get_pool_visual_baseline(state: StateOfMatterPrimitive) -> PoolVisualBaseline:
        return PoolVisualBaseline(baseline_ref=f"VIS_{state.pool_archetype}")

    class Module0Registry:
        def __init__(self, data_root: str | Path) -> None:
            self.data_root = Path(data_root)
            self.state = "uninitialized"
            self.snapshot: Module0Snapshot | None = None

        def load(self, strict: bool = False) -> Module0Snapshot:
            elements = {
                "H2O": ElementPrimitive("H2O", "H2O", 273.15, 373.15, 22.0, 1.0, MappingProxyType({"critical_temp_K": 647.1, "critical_pressure_atm": 217.7, "hydrogen_bond_network": True})),
                "N2": ElementPrimitive("N2", "N2", 63.15, 77.36, 8.0, 0.81),
                "O2": ElementPrimitive("O2", "O2", 54.36, 90.2, 8.0, 1.14),
                "CO2": ElementPrimitive("CO2", "CO2", 216.6, 194.7, 15.0, 1.56, MappingProxyType({"sublimation_at_1atm": True, "critical_temp_K": 304.1, "critical_pressure_atm": 72.8})),
                "Hg": ElementPrimitive("Hg", "Hg", 234.32, 629.88, 28.0, 13.53, MappingProxyType({"liquid_metal_solvent": True, "amalgam_capable": True})),
                "Ga": ElementPrimitive("Ga", "Ga", 302.91, 2477.0, 45.0, 5.91, MappingProxyType({"liquid_metal_solvent": True})),
                "S": ElementPrimitive("S", "S", 388.36, 717.8, 30.0, 2.07),
                "He": ElementPrimitive("He", "He", 0.95, 4.22, 1.0, 0.125, MappingProxyType({"superfluid_lambda_K": 2.17})),
                "Ne": ElementPrimitive("Ne", "Ne", 24.56, 27.07, 3.0, 1.2),
                "C": ElementPrimitive("C", "C", 3800.0, 4300.0, 50.0, 2.26),
                "H": ElementPrimitive("H", "H", 14.0, 20.3, 4.0, 0.07),
                "O": ElementPrimitive("O", "O", 54.36, 90.2, 8.0, 1.14),
                "N": ElementPrimitive("N", "N", 63.15, 77.36, 8.0, 0.81),
            }
            states = {
                "ST_CRYSTALLINE_SOLID": StateOfMatterPrimitive("ST_CRYSTALLINE_SOLID", "SOLID", "CRYSTAL_BED"),
                "ST_POLAR_LIQUID": StateOfMatterPrimitive("ST_POLAR_LIQUID", "LIQUID", "OCEAN_BASIN"),
                "ST_ATMOS_GAS": StateOfMatterPrimitive("ST_ATMOS_GAS", "AIR", "VAPOR_CANOPY"),
                "ST_SUPERCRITICAL_FLUID": StateOfMatterPrimitive("ST_SUPERCRITICAL_FLUID", "SUPERCRITICAL", "SC_PLUME", MappingProxyType({"zero_surface_tension": True})),
            }
            self.snapshot = Module0Snapshot(Snapshot0A(elements), Snapshot0B(states), any_fallback=False)
            self.state = "ready_immutable"
            return self.snapshot

        def reload(self, strict: bool = False) -> Module0Snapshot:
            return self.load(strict=strict)

    mod_root = types.ModuleType("module0_registry")
    mod_reg = types.ModuleType("module0_registry.registry")
    mod_0a = types.ModuleType("module0_registry.evaluators_0a")
    mod_0b = types.ModuleType("module0_registry.evaluators_0b")

    mod_reg.Module0Registry = Module0Registry
    mod_0a.effective_phase_temps = effective_phase_temps
    mod_0a.determine_matter_state = determine_matter_state
    mod_0a.discover_viable_chemical_backbones = discover_viable_chemical_backbones
    mod_0b.resolve_element_state_primitive = resolve_element_state_primitive
    mod_0b.get_pool_visual_baseline = get_pool_visual_baseline

    sys.modules["module0_registry"] = mod_root
    sys.modules["module0_registry.registry"] = mod_reg
    sys.modules["module0_registry.evaluators_0a"] = mod_0a
    sys.modules["module0_registry.evaluators_0b"] = mod_0b


_install_module0_stub_if_missing()

from module0_registry.registry import Module0Registry  # noqa: E402
from module1_scenarios import build_sample_scenarios  # noqa: E402
from module1_world_engine import (  # noqa: E402
    CycleTriggerInput,
    PlanetInput,
    StarInput,
    WorldEngine,
    WorldInput,
)
from module1_world_engine.guards import sanitize_emergent_params  # noqa: E402

MODULE0_DATA_ROOT = Path(__file__).resolve().parents[2] / "modules" / "0_registry" / "data"


def test_deterministic_earth_like_serialization(tmp_path: Path) -> None:
    scenarios = build_sample_scenarios()
    earth = scenarios["earth_like"]

    engine = WorldEngine(data_root=MODULE0_DATA_ROOT)
    out1 = tmp_path / "run1"
    out2 = tmp_path / "run2"

    b1 = engine.generate(earth, output_dir=out1)
    b2 = engine.generate(earth, output_dir=out2)

    assert engine.state == "completed_ready"
    assert b1.world_state.world_viability == "VIABLE_LIFE"
    assert len(b1.world_state.biomes) >= 6
    assert len(b1.unique_pockets) == earth.unique_quota

    for fname in ("world_state.json", "biomes_summary.csv", "biome_adjacency.csv", "unique_pockets.csv"):
        assert (out1 / fname).read_text(encoding="utf-8") == (out2 / fname).read_text(encoding="utf-8")

    parsed = json.loads((out1 / "world_state.json").read_text(encoding="utf-8"))
    assert parsed["schema_version"] == "1.0"
    assert parsed["world_id"] == "earth_prime"
    assert len(parsed["biomes"]) == 6

    with (out1 / "biomes_summary.csv").open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
        assert len(rows) == 6


def test_mercury_metal_tidal_flags_and_basin_trapping(tmp_path: Path) -> None:
    scenarios = build_sample_scenarios()
    mercury = scenarios["mercury_metal_tidal"]

    engine = WorldEngine(data_root=MODULE0_DATA_ROOT)
    bundle = engine.generate(mercury)

    trench = next(b for b in bundle.world_state.biomes if b.relief_archetype == "DEEP_TRENCH_BASIN")
    hg_pools = [p for p in trench.solvent_pools if p.element_id == "Hg"]
    assert hg_pools
    assert any("liquid_metal_solvent" in p.special_flags for p in hg_pools)
    assert len(bundle.unique_pockets) == mercury.unique_quota


def test_sterile_world_gate_without_nudge(tmp_path: Path) -> None:
    scenarios = build_sample_scenarios()
    sterile = scenarios["sterile_void"]

    engine = WorldEngine(data_root=MODULE0_DATA_ROOT)
    bundle = engine.generate(sterile)

    assert bundle.world_state.world_viability == "STERILE_WORLD"
    assert bundle.world_state.emergent_params["nudge_iterations"] == 0
    for b in bundle.world_state.biomes:
        assert b.cycle_driver.tidal_amplitude == 0.0


def test_require_life_nudge_loop_recovers_viable_world(tmp_path: Path) -> None:
    cold_barren = WorldInput(
        seed=77,
        world_id="cold_seed",
        star=StarInput(luminosity_solar=1.0, uv_radiation=0.8, flare_activity=0.05),
        planet=PlanetInput(
            mass_earth=1.0,
            radius_earth=1.0,
            orbital_au=8.5,
            axial_tilt_deg=15.0,
            core_heat_index=0.1,
            atm_pressure_atm=0.005,
            element_abundances={"C": 0.08, "H": 0.3, "N": 0.2, "O": 0.4, "H2O": 0.6, "N2": 0.4},
        ),
        cycle_triggers=CycleTriggerInput(has_moon=True, moon_mass_ratio=0.01, moon_orbit_dist=1.0),
        unique_quota=3,
        require_life=True,
    )

    engine = WorldEngine(data_root=MODULE0_DATA_ROOT)
    bundle = engine.generate(cold_barren)

    assert bundle.world_state.world_viability == "NUDGED_VIABLE"
    assert 1 <= bundle.world_state.emergent_params["nudge_iterations"] <= 16


def test_require_life_nudge_cap_on_uninhabitable_elements(tmp_path: Path) -> None:
    noble_only = WorldInput(
        seed=13,
        world_id="noble_cap",
        star=StarInput(luminosity_solar=0.5, uv_radiation=2.0, flare_activity=0.5),
        planet=PlanetInput(
            orbital_au=9.0,
            atm_pressure_atm=0.01,
            element_abundances={"He": 0.5, "Ne": 0.5},
        ),
        unique_quota=8,  # Exceeds 6 biomes -> exercises deterministic_pocket_subdivision
        require_life=True,
    )

    engine = WorldEngine(data_root=MODULE0_DATA_ROOT)
    bundle = engine.generate(noble_only)

    assert bundle.world_state.world_viability == "STERILE_WORLD"
    assert bundle.world_state.emergent_params["nudge_cap_reached"] is True
    assert bundle.world_state.emergent_params["nudge_iterations"] == 16
    assert len(bundle.unique_pockets) == 8


def test_adversarial_nan_zero_orbit_and_fallback_propagation(tmp_path: Path) -> None:
    base_snap = Module0Registry(tmp_path).load(strict=False)
    fallback_snap = types.SimpleNamespace(
        s0a=base_snap.s0a,
        s0b=base_snap.s0b,
        any_fallback=True,
    )

    extreme = WorldInput(
        seed=5,
        world_id="extreme_nan",
        star=StarInput(luminosity_solar=float("nan"), uv_radiation=float("inf"), flare_activity=1e6),
        planet=PlanetInput(
            mass_earth=-2.0,
            radius_earth=0.0,
            orbital_au=0.0,
            atm_pressure_atm=-5.0,
            element_abundances={"H2O": 1.0},
        ),
        cycle_triggers=CycleTriggerInput(has_moon=True, moon_mass_ratio=0.1, moon_orbit_dist=0.0, rotation_hours=0.0),
        unique_quota=2,
        require_life=False,
    )

    engine = WorldEngine(snapshot=fallback_snap)
    bundle = engine.generate(extreme, output_dir=tmp_path / "extreme")

    assert bundle.world_state.module0_fallback_active is True
    pg = bundle.world_state.planetary_globals
    assert math.isfinite(pg.gravity_g) and pg.gravity_g > 0.0
    assert math.isfinite(pg.radiative_eq_temp_K) and pg.radiative_eq_temp_K >= 1.0
    for b in bundle.world_state.biomes:
        assert math.isfinite(b.microclimate.temp_day_peak_K)
        assert math.isfinite(b.cycle_driver.em_pulse_flux)


def test_emergent_params_guards() -> None:
    sanitized = sanitize_emergent_params({"ok": 1.5, "bad": float("nan"), "nested": {"x": 2}})
    assert isinstance(sanitized, MappingProxyType)
    assert "bad" not in sanitized
    assert sanitized["ok"] == 1.5

    with pytest.raises(ValueError):
        sanitize_emergent_params({"a": {"b": {"c": {"d": {"e": 1}}}}})
