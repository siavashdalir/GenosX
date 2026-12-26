from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Any

import pytest

from module2_chemistry_realm import Module0Adapter, Module2Config, Module2Pipeline


@dataclass(frozen=True)
class FakeElement:
    id: str
    name: str
    melt_K: float
    boil_K: float
    density_g_cm3: float = 1.0


@dataclass(frozen=True)
class FakePolymer:
    id: str
    name: str
    backbone_elements: tuple[str, ...]
    bond_flexibility: float
    structural_tensile: float
    chain_bond_energy: float
    metabolic_rate: float
    thermal_tolerance_min_K: float
    thermal_tolerance_max_K: float
    cohesion_mode: str = ""


@dataclass(frozen=True)
class FakeSolvent:
    id: str
    name: str
    melt_K: float
    boil_K: float
    density_g_cm3: float
    conductivity: float


@dataclass(frozen=True)
class FakeViabilityResult:
    polymer_id: str
    solvent_id: str
    viability_score: float
    backbone_elements: tuple[str, ...]


@dataclass(frozen=True)
class FakeBiomechanics:
    nerve_signal_velocity_m_s: float
    em_shielding_index: float
    em_sensing_index: float
    metabolic_drag_coeff: float
    joint_rigidity_index: float


@dataclass(frozen=True)
class FakeStatePrimitive:
    id: str
    name: str
    state_category: str
    realm_level: str
    constituent_base_states: tuple[str, ...] = ()
    mobility_drag_coeff: float = 0.4
    buoyancy_support_factor: float = 0.6
    em_field_coupling: float = 0.2


@dataclass(frozen=True)
class FakeExoticPrimitive:
    id: str
    name: str
    valid_realm_levels: tuple[str, ...]
    energy_floor: float
    entropy_tax: float = 0.1
    base_range_m: float = 5.0


@dataclass
class FakeS0A:
    elements: dict[str, FakeElement]
    polymers: dict[str, FakePolymer]
    solvents: dict[str, FakeSolvent]


@dataclass
class FakeS0B:
    states: dict[str, FakeStatePrimitive]


@dataclass
class FakeS0C:
    exotic_primitives: dict[str, FakeExoticPrimitive]


@dataclass
class FakeSnapshot:
    s0a: FakeS0A
    s0b: FakeS0B
    s0c: FakeS0C
    any_fallback: bool = False
    cross_ref_warnings: tuple[str, ...] = ()


def build_fake_snapshot(*, omit_compound_states: bool = False) -> FakeSnapshot:
    elements = {
        "H2O": FakeElement("H2O", "Water", 273.15, 373.15, 1.0),
        "CH4": FakeElement("CH4", "Methane", 90.7, 111.6, 0.42),
        "NH3": FakeElement("NH3", "Ammonia", 195.4, 239.8, 0.68),
        "Ga": FakeElement("Ga", "Gallium", 302.9, 2673.0, 5.91),
        "Si": FakeElement("Si", "Silicon", 1687.0, 3538.0, 2.33),
        "B": FakeElement("B", "Boron", 2349.0, 4200.0, 2.34),
        "S": FakeElement("S", "Sulfur", 388.36, 717.8, 2.07),
        "Fe": FakeElement("Fe", "Iron", 1811.0, 3134.0, 7.87),
    }
    polymers = {
        "POLYPEPTIDE": FakePolymer(
            "POLYPEPTIDE", "Polypeptide", ("C", "N", "O", "H"),
            bond_flexibility=0.78, structural_tensile=0.52, chain_bond_energy=348.0,
            metabolic_rate=0.82, thermal_tolerance_min_K=265.0, thermal_tolerance_max_K=395.0,
            cohesion_mode="ELASTIC_POLYMER",
        ),
        "POLYSACCHARIDE": FakePolymer(
            "POLYSACCHARIDE", "Polysaccharide", ("C", "O", "H"),
            bond_flexibility=0.62, structural_tensile=0.64, chain_bond_energy=360.0,
            metabolic_rate=0.68, thermal_tolerance_min_K=260.0, thermal_tolerance_max_K=380.0,
            cohesion_mode="ELASTIC_POLYMER",
        ),
        "SILOXANE": FakePolymer(
            "SILOXANE", "Siloxane", ("Si", "O", "C"),
            bond_flexibility=0.55, structural_tensile=0.85, chain_bond_energy=452.0,
            metabolic_rate=0.45, thermal_tolerance_min_K=280.0, thermal_tolerance_max_K=620.0,
            cohesion_mode="RIGID_LATTICE",
        ),
        "POLYSILANE": FakePolymer(
            "POLYSILANE", "Polysilane", ("Si", "H"),
            bond_flexibility=0.48, structural_tensile=0.58, chain_bond_energy=226.0,
            metabolic_rate=0.35, thermal_tolerance_min_K=80.0, thermal_tolerance_max_K=150.0,
            cohesion_mode="ELASTIC_POLYMER",
        ),
        "BORON_NITRIDE_CHAIN": FakePolymer(
            "BORON_NITRIDE_CHAIN", "Boron Nitride Chain", ("B", "N"),
            bond_flexibility=0.32, structural_tensile=0.92, chain_bond_energy=520.0,
            metabolic_rate=0.50, thermal_tolerance_min_K=220.0, thermal_tolerance_max_K=850.0,
            cohesion_mode="CRYSTALLINE",
        ),
    }
    solvents = {
        "H2O": FakeSolvent("H2O", "Water", 273.15, 373.15, 1.0, 0.25),
        "CH4": FakeSolvent("CH4", "Liquid Methane", 90.7, 111.6, 0.42, 0.05),
        "NH3": FakeSolvent("NH3", "Liquid Ammonia", 195.4, 239.8, 0.68, 0.35),
        "Ga": FakeSolvent("Ga", "Liquid Gallium", 302.9, 2673.0, 6.09, 0.96),
    }
    states = {
        "SOLID_CRYSTAL": FakeStatePrimitive("SOLID_CRYSTAL", "Solid Crystal", "BASE", "SOLID"),
        "LIQUID_AQUEOUS": FakeStatePrimitive("LIQUID_AQUEOUS", "Liquid Aqueous", "BASE", "LIQUID"),
        "LIQUID_CRYO": FakeStatePrimitive("LIQUID_CRYO", "Liquid Cryo", "BASE", "LIQUID"),
        "AIR_DENSE": FakeStatePrimitive("AIR_DENSE", "Air Dense", "BASE", "AIR"),
        "PLASMA_ARC": FakeStatePrimitive("PLASMA_ARC", "Plasma Arc", "BASE", "PLASMA"),
        "SUPERCRITICAL_FLUID": FakeStatePrimitive("SUPERCRITICAL_FLUID", "Supercritical Fluid", "BASE", "SUPERCRITICAL"),
    }
    if not omit_compound_states:
        states.update(
            {
                "COLLOID_SOLID_LIQUID": FakeStatePrimitive(
                    "COLLOID_SOLID_LIQUID", "Colloid Solid Liquid", "COMPOUND", "COMPOUND", ("SOLID", "LIQUID")
                ),
                "AEROSOL_GAS_PLASMA": FakeStatePrimitive(
                    "AEROSOL_GAS_PLASMA", "Aerosol Gas Plasma", "COMPOUND", "COMPOUND", ("AIR", "PLASMA")
                ),
                "MAGNETIC_FERROFLUID": FakeStatePrimitive(
                    "MAGNETIC_FERROFLUID", "Magnetic Ferrofluid", "COMPOUND", "COMPOUND", ("LIQUID", "SOLID")
                ),
                "CRYSTAL_SOLVENT_GEL": FakeStatePrimitive(
                    "CRYSTAL_SOLVENT_GEL", "Crystal Solvent Gel", "COMPOUND", "COMPOUND", ("SOLID", "LIQUID")
                ),
            }
        )

    exotics = {
        "EX_AERO_WAVE": FakeExoticPrimitive("EX_AERO_WAVE", "Aero Wave", ("AIR", "COMPOUND"), energy_floor=0.10),
        "EX_HYDRO_PHASE": FakeExoticPrimitive("EX_HYDRO_PHASE", "Hydro Phase", ("LIQUID", "COMPOUND"), energy_floor=0.15),
        "EX_LATTICE_ECHO": FakeExoticPrimitive("EX_LATTICE_ECHO", "Lattice Echo", ("SOLID", "COMPOUND"), energy_floor=0.20),
        "EX_PLASMA_LANCE": FakeExoticPrimitive("EX_PLASMA_LANCE", "Plasma Lance", ("PLASMA", "COMPOUND"), energy_floor=0.45),
        "EX_SUPER_TUNNEL": FakeExoticPrimitive("EX_SUPER_TUNNEL", "Supercritical Tunnel", ("SUPERCRITICAL", "COMPOUND"), energy_floor=0.35),
        "EX_HIGH_FLOOR_IMPOSSIBLE": FakeExoticPrimitive("EX_HIGH_FLOOR_IMPOSSIBLE", "Hyper Void", ("AIR", "LIQUID"), energy_floor=999.0),
    }
    return FakeSnapshot(
        s0a=FakeS0A(elements=elements, polymers=polymers, solvents=solvents),
        s0b=FakeS0B(states=states),
        s0c=FakeS0C(exotic_primitives=exotics),
    )


def build_fake_evaluators(*, nan_biomechanics: bool = False, zero_viable_biomes: bool = False) -> dict[str, Any]:
    def effective_phase_temps(element: Any, atm_pressure: float) -> tuple[float, float]:
        melt = float(getattr(element, "melt_K", 273.15))
        boil = float(getattr(element, "boil_K", 373.15)) + max(0.0, atm_pressure - 1.0) * 1.5
        return melt, boil

    def determine_matter_state(element: Any, temp_K: float, atm_pressure: float) -> str:
        melt, boil = effective_phase_temps(element, atm_pressure)
        if atm_pressure >= 50.0 and temp_K >= boil:
            return "SUPERCRITICAL"
        if temp_K < melt:
            return "SOLID"
        if temp_K <= boil:
            return "LIQUID"
        return "GAS"

    def evaluate_polymer_biomechanics(polymer: Any, solvent: Any, backbone_elements: list[str], temp_K: float) -> FakeBiomechanics:
        if nan_biomechanics:
            return FakeBiomechanics(
                nerve_signal_velocity_m_s=float("nan"),
                em_shielding_index=float("inf"),
                em_sensing_index=0.65,
                metabolic_drag_coeff=0.2,
                joint_rigidity_index=0.3,
            )
        pid = getattr(polymer, "id", str(polymer))
        sid = getattr(solvent, "id", str(solvent))
        vel = 85.0 if sid == "Ga" else (35.0 if pid == "POLYPEPTIDE" else 18.0)
        em_sense = 0.85 if sid == "Ga" else 0.35
        em_shield = 0.72 if pid in ("BORON_NITRIDE_CHAIN", "SILOXANE") or sid == "Ga" else 0.25
        return FakeBiomechanics(
            nerve_signal_velocity_m_s=vel,
            em_shielding_index=em_shield,
            em_sensing_index=em_sense,
            metabolic_drag_coeff=0.25 if sid == "H2O" else 0.40,
            joint_rigidity_index=0.35 if pid == "POLYPEPTIDE" else 0.65,
        )

    def discover_viable_chemical_backbones(
        s0a: FakeS0A,
        temp_K: float,
        atm_pressure: float,
        abundances: dict[str, float] | None = None,
        min_viability: float = 0.25,
    ) -> list[FakeViabilityResult]:
        if zero_viable_biomes:
            return []
        abund = abundances or {"H2O": 1.0}
        results: list[FakeViabilityResult] = []
        if "H2O" in abund and 265.0 <= temp_K <= 385.0:
            results.append(FakeViabilityResult("POLYPEPTIDE", "H2O", 0.90, ("C", "N", "O", "H")))
            results.append(FakeViabilityResult("POLYSACCHARIDE", "H2O", 0.78, ("C", "O", "H")))
        if "CH4" in abund and 85.0 <= temp_K <= 135.0:
            results.append(FakeViabilityResult("POLYSILANE", "CH4", 0.84, ("Si", "H")))
        if "Ga" in abund and 300.0 <= temp_K <= 650.0:
            results.append(FakeViabilityResult("SILOXANE", "Ga", 0.82, ("Si", "O", "C")))
            results.append(FakeViabilityResult("BORON_NITRIDE_CHAIN", "Ga", 0.76, ("B", "N")))
        return [r for r in results if r.viability_score >= min_viability]

    def resolve_element_state_primitive(s0b: FakeS0B, element: Any, phase_label: str) -> FakeStatePrimitive:
        norm = "AIR" if phase_label.upper() == "GAS" else phase_label.upper()
        for st in s0b.states.values():
            if st.realm_level == norm:
                return st
        return next(iter(s0b.states.values()))

    return {
        "effective_phase_temps": effective_phase_temps,
        "determine_matter_state": determine_matter_state,
        "evaluate_polymer_biomechanics": evaluate_polymer_biomechanics,
        "discover_viable_chemical_backbones": discover_viable_chemical_backbones,
        "resolve_element_state_primitive": resolve_element_state_primitive,
    }


def write_module1_bundle(
    root: Path,
    *,
    world_id: str = "test_earth",
    seed: int = 42,
    world_viability: str = "VIABLE_LIFE",
    biomes: list[dict[str, Any]] | None = None,
    adjacency_rows: list[list[Any]] | None = None,
    pocket_rows: list[list[Any]] | None = None,
) -> Path:
    bundle_dir = root / world_id
    bundle_dir.mkdir(parents=True, exist_ok=True)

    default_biomes = biomes or [
        {
            "biome_id": "temperate_shelf",
            "relief_archetype": "COASTAL_SHELF",
            "coordinates": {"lat_deg": 20.0, "lon_deg": 10.0, "elevation_m": -50.0},
            "microclimate": {
                "local_pressure_atm": 1.0,
                "day_length_hours": 12.0,
                "night_length_hours": 12.0,
                "temp_day_peak_K": 305.0,
                "temp_night_min_K": 280.0,
                "temp_seasonal_swing_K": 15.0,
                "mountain_shadow_factor": 0.25,
                "uv_shielding_factor": 0.75,
                "cloud_condensation_index": 0.60,
            },
            "cycle_driver": {
                "dominant_mechanism": "DIURNAL_TIDAL",
                "tidal_amplitude": 0.55,
                "thermal_swing_amplitude": 0.30,
                "geothermal_pulse": 0.25,
                "em_pulse_flux": 0.40,
                "cycle_frequency_hz_norm": 0.65,
                "energy_ceiling": 0.45,
                "stability_index": 0.85,
            },
            "terrain_physics": {
                "erosion_rate": 0.4,
                "wind_shear": 0.3,
                "dominant_surface_fluid_density": 1.0,
                "spire_formation_index": 0.1,
            },
            "solvent_pools": [
                {
                    "element_id": "H2O",
                    "phase_window": "CONTINUOUS",
                    "raw_phase": "LIQUID",
                    "state_primitive_id": "LIQUID_AQUEOUS",
                    "pool_abundance": 0.90,
                    "special_flags": [],
                    "visual_baseline_ref": "ocean_blue",
                }
            ],
            "common_exotic_pools": [
                {"pool_id": "POOL_LIQ_1", "realm_level": "LIQUID", "energy_leak_flux": 0.35, "trace_catalysts": ["Fe", "Si"]},
                {"pool_id": "POOL_CMP_1", "realm_level": "COMPOUND", "energy_leak_flux": 0.45, "trace_catalysts": ["B", "Fe"]},
            ],
            "chemical_viability_precheck": {"viable_backbone_count": 2, "top_backbone_hint": "POLYPEPTIDE"},
            "emergent_params": {"coastal_upwelling": True},
        },
        {
            "biome_id": "geothermal_ga_basin",
            "relief_archetype": "VOLCANIC_RIFT",
            "coordinates": {"lat_deg": -5.0, "lon_deg": 72.0, "elevation_m": 450.0},
            "microclimate": {
                "local_pressure_atm": 4.5,
                "day_length_hours": 12.0,
                "night_length_hours": 12.0,
                "temp_day_peak_K": 420.0,
                "temp_night_min_K": 340.0,
                "temp_seasonal_swing_K": 10.0,
                "mountain_shadow_factor": 0.65,
                "uv_shielding_factor": 0.50,
                "cloud_condensation_index": 0.25,
            },
            "cycle_driver": {
                "dominant_mechanism": "GEOTHERMAL_PULSE",
                "tidal_amplitude": 0.15,
                "thermal_swing_amplitude": 0.45,
                "geothermal_pulse": 0.85,
                "em_pulse_flux": 0.70,
                "cycle_frequency_hz_norm": 0.40,
                "energy_ceiling": 0.80,
                "stability_index": 0.60,
            },
            "terrain_physics": {
                "erosion_rate": 0.6,
                "wind_shear": 0.5,
                "dominant_surface_fluid_density": 6.0,
                "spire_formation_index": 0.8,
            },
            "solvent_pools": [
                {
                    "element_id": "Ga",
                    "phase_window": "CONTINUOUS",
                    "raw_phase": "LIQUID",
                    "state_primitive_id": "LIQUID_AQUEOUS",
                    "pool_abundance": 0.85,
                    "special_flags": ["LIQUID_METAL"],
                    "visual_baseline_ref": "mercury_sheen",
                }
            ],
            "common_exotic_pools": [
                {"pool_id": "POOL_PLA_1", "realm_level": "PLASMA", "energy_leak_flux": 0.60, "trace_catalysts": ["Ga", "Si"]}
            ],
            "chemical_viability_precheck": {"viable_backbone_count": 2, "top_backbone_hint": "SILOXANE"},
            "emergent_params": {"metallic_rift": True},
        },
    ]

    world_state = {
        "schema_version": "1.0",
        "world_id": world_id,
        "seed": seed,
        "world_viability": world_viability,
        "module0_fallback_active": False,
        "planetary_globals": {
            "gravity_g": 1.0,
            "escape_velocity_factor": 1.0,
            "base_surface_pressure_atm": 1.0,
            "magnetosphere_strength": 0.9,
            "radiative_eq_temp_K": 290.0,
            "axial_tilt_deg": 23.4,
            "rotation_hours": 24.0,
            "orbital_au": 1.0,
        },
        "biomes": default_biomes,
        "emergent_params": {"test_fixture": True},
    }
    (bundle_dir / "world_state.json").write_text(json.dumps(world_state, indent=2), encoding="utf-8")

    with (bundle_dir / "biomes_summary.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "world_id", "biome_id", "relief_archetype", "lat_deg", "lon_deg", "elevation_m",
                "local_pressure_atm", "temp_night_min_K", "temp_day_peak_K", "day_length_hours",
                "mountain_shadow_factor", "dominant_cycle_mechanism", "cycle_frequency_hz_norm",
                "energy_ceiling", "stability_index", "viable_backbone_count",
            ]
        )
        for b in default_biomes:
            mc = b["microclimate"]
            cd = b["cycle_driver"]
            w.writerow(
                [
                    world_id, b["biome_id"], b["relief_archetype"],
                    b["coordinates"]["lat_deg"], b["coordinates"]["lon_deg"], b["coordinates"]["elevation_m"],
                    mc["local_pressure_atm"], mc["temp_night_min_K"], mc["temp_day_peak_K"],
                    mc["day_length_hours"], mc["mountain_shadow_factor"], cd["dominant_mechanism"],
                    cd["cycle_frequency_hz_norm"], cd["energy_ceiling"], cd["stability_index"],
                    b["chemical_viability_precheck"]["viable_backbone_count"],
                ]
            )

    with (bundle_dir / "biome_adjacency.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "world_id", "from_biome_id", "to_biome_id", "elevation_delta_m",
                "temp_delta_K", "pressure_delta_atm", "barrier_difficulty_norm", "migration_corridor_type",
            ]
        )
        rows = adjacency_rows if adjacency_rows is not None else [
            [world_id, "temperate_shelf", "geothermal_ga_basin", 500.0, 90.0, 3.5, 0.65, "THERMAL_VENT_CORRIDOR"]
        ]
        for row in rows:
            w.writerow(row)

    with (bundle_dir / "unique_pockets.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "world_id", "pocket_id", "biome_id", "realm_level_hint", "local_temp_K",
                "local_pressure_atm", "em_flux", "trace_elements_pipe",
                "habitat_geometry_hint", "isolation_shield_score",
            ]
        )
        p_rows = pocket_rows if pocket_rows is not None else [
            [world_id, "PKT_01", "temperate_shelf", "COMPOUND", 310.0, 12.0, 0.55, "Si|B|Fe", "HYDROTHERMAL_CHIMNEY", 0.78],
            [world_id, "PKT_02", "geothermal_ga_basin", "SUPERCRITICAL", 520.0, 85.0, 0.85, "Ga|Si|S", "MAGMA_CRUCIBLE", 0.91],
        ]
        for row in p_rows:
            w.writerow(row)

    return bundle_dir


@dataclass
class MockOutcomeDataclass:
    """Alternate evaluator result shape used by Module 3A adapter tests."""
    success_probability: float
    initiator_wins: bool
    mass_transfer: float
    purity_gain: float
