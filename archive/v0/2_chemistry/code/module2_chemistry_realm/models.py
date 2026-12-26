from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Literal

WorldViability = Literal["VIABLE_LIFE", "STERILE_WORLD", "NUDGED_VIABLE"]
PhaseWindow = Literal["DAY_PEAK", "NIGHT_MIN", "CONTINUOUS"]
CohesionMode = Literal["ELASTIC_POLYMER", "RIGID_LATTICE", "FLUID_AMALGAM", "CRYSTALLINE"]
RealmLevel = Literal["AIR", "LIQUID", "SOLID", "PLASMA", "SUPERCRITICAL", "COMPOUND"]

REALM_LEVEL_ORDER: tuple[RealmLevel, ...] = (
    "AIR",
    "LIQUID",
    "SOLID",
    "PLASMA",
    "SUPERCRITICAL",
    "COMPOUND",
)


# ----------------------------
# Parsed Module 1 Input Models
# ----------------------------

@dataclass(frozen=True, slots=True)
class PlanetaryGlobals:
    gravity_g: float
    escape_velocity_factor: float
    base_surface_pressure_atm: float
    magnetosphere_strength: float
    radiative_eq_temp_K: float
    axial_tilt_deg: float
    rotation_hours: float
    orbital_au: float


@dataclass(frozen=True, slots=True)
class BiomeMicroclimate:
    local_pressure_atm: float
    day_length_hours: float
    night_length_hours: float
    temp_day_peak_K: float
    temp_night_min_K: float
    temp_seasonal_swing_K: float
    mountain_shadow_factor: float
    uv_shielding_factor: float
    cloud_condensation_index: float


@dataclass(frozen=True, slots=True)
class CycleDriver:
    dominant_mechanism: str
    tidal_amplitude: float
    thermal_swing_amplitude: float
    geothermal_pulse: float
    em_pulse_flux: float
    cycle_frequency_hz_norm: float
    energy_ceiling: float
    stability_index: float


@dataclass(frozen=True, slots=True)
class TerrainPhysics:
    erosion_rate: float
    wind_shear: float
    dominant_surface_fluid_density: float
    spire_formation_index: float


@dataclass(frozen=True, slots=True)
class SolventPool:
    element_id: str
    phase_window: str
    raw_phase: str
    state_primitive_id: str
    pool_abundance: float
    special_flags: tuple[str, ...]
    visual_baseline_ref: str


@dataclass(frozen=True, slots=True)
class CommonExoticPool:
    pool_id: str
    realm_level: str
    energy_leak_flux: float
    trace_catalysts: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ChemicalViabilityPrecheck:
    viable_backbone_count: int
    top_backbone_hint: str


@dataclass(frozen=True, slots=True)
class Module1Biome:
    biome_id: str
    relief_archetype: str
    lat_deg: float
    lon_deg: float
    elevation_m: float
    microclimate: BiomeMicroclimate
    cycle_driver: CycleDriver
    terrain_physics: TerrainPhysics
    solvent_pools: tuple[SolventPool, ...]
    common_exotic_pools: tuple[CommonExoticPool, ...]
    chemical_viability_precheck: ChemicalViabilityPrecheck
    emergent_params: MappingProxyType[str, Any]


@dataclass(frozen=True, slots=True)
class BiomeAdjacencyEdge:
    world_id: str
    from_biome_id: str
    to_biome_id: str
    elevation_delta_m: float
    temp_delta_K: float
    pressure_delta_atm: float
    barrier_difficulty_norm: float
    migration_corridor_type: str


@dataclass(frozen=True, slots=True)
class UniquePocket:
    world_id: str
    pocket_id: str
    biome_id: str
    realm_level_hint: str
    local_temp_K: float
    local_pressure_atm: float
    em_flux: float
    trace_elements: tuple[str, ...]
    habitat_geometry_hint: str
    isolation_shield_score: float


@dataclass(frozen=True, slots=True)
class Module1WorldBundle:
    schema_version: str
    world_id: str
    seed: int
    world_viability: WorldViability
    module0_fallback_active: bool
    planetary_globals: PlanetaryGlobals
    biomes: tuple[Module1Biome, ...]
    adjacency_edges: tuple[BiomeAdjacencyEdge, ...]
    unique_pockets: tuple[UniquePocket, ...]
    emergent_params: MappingProxyType[str, Any]


# ----------------------------
# Module 2 Output Models
# ----------------------------

@dataclass(frozen=True, slots=True)
class PhysicalChemistryVector:
    bond_flexibility: float
    structural_tensile: float
    metabolic_rate: float
    mass_density_g_cm3: float
    conductivity: float
    nerve_signal_velocity_m_s: float
    em_shielding_index: float
    em_sensing_index: float
    metabolic_drag_coeff: float
    joint_rigidity_index: float
    thermal_tolerance_min_K: float
    thermal_tolerance_max_K: float
    cohesion_mode: CohesionMode


@dataclass(frozen=True, slots=True)
class ViableBackboneEntry:
    rank: int
    polymer_id: str
    solvent_id: str
    solvent_state_primitive_id: str
    phase_window: PhaseWindow
    viability_score: float
    cycle_modulated_score: float
    physical_chemistry_vector: PhysicalChemistryVector
    emergent_params: MappingProxyType[str, Any]


@dataclass(frozen=True, slots=True)
class BiomeChemistryProfile:
    biome_id: str
    viable_backbones: tuple[ViableBackboneEntry, ...]
    emergent_params: MappingProxyType[str, Any]


@dataclass(frozen=True, slots=True)
class MigrationChemistryDelta:
    from_biome_id: str
    to_biome_id: str
    shared_solvent: bool
    shared_polymer: bool
    thermal_adaptation_gap_K: float
    pressure_adaptation_ratio: float
    chemical_barrier_difficulty: float


@dataclass(frozen=True, slots=True)
class RealmLayerSpec:
    cohesion_mode: str
    coupling_to_physical: float
    cross_level_bleed: float
    energy_leak_budget: float
    available_state_primitives: tuple[str, ...]
    allowed_exotic_primitive_ids: tuple[str, ...]
    common_pools: tuple[MappingProxyType[str, Any], ...]


@dataclass(frozen=True, slots=True)
class UniqueSolventRecipe:
    world_id: str
    solvent_id: str
    pocket_id: str
    biome_id: str
    realm_level: str
    state_primitive_id: str
    base_carrier_element: str
    trace_catalysts_pipe: str
    harmonic_freq_hz: float
    p_min_atm: float
    p_max_atm: float
    t_min_K: float
    t_max_K: float
    unlocked_exotic_primitives_pipe: str
    habitat_geometry_hint: str
    isolation_shield_score: float
    recipe_hash: str


@dataclass(frozen=True, slots=True)
class WorldRealmPair:
    schema_version: str
    world_id: str
    seed: int
    world_viability: WorldViability
    biome_chemistries: tuple[BiomeChemistryProfile, ...]
    migration_chemistry_deltas: tuple[MigrationChemistryDelta, ...]
    realm_layers: MappingProxyType[str, RealmLayerSpec]
    unique_solvents: tuple[UniqueSolventRecipe, ...]
    emergent_params: MappingProxyType[str, Any] = field(default_factory=lambda: MappingProxyType({}))
