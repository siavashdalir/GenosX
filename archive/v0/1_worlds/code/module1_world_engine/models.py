"""Input and output domain models for Module 1."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any

from module1_world_engine.guards import (
    MAX_MASS_EARTH,
    MAX_ORBITAL_AU,
    MAX_PRESSURE_ATM,
    MAX_RADIUS_EARTH,
    MIN_MASS_EARTH,
    MIN_ORBITAL_AU,
    MIN_PRESSURE_ATM,
    MIN_RADIUS_EARTH,
    clamp_finite,
    emergent_to_dict,
    sanitize_emergent_params,
)


@dataclass(frozen=True)
class StarInput:
    luminosity_solar: float = 1.0
    uv_radiation: float = 1.0
    flare_activity: float = 0.1

    def clamped(self) -> StarInput:
        return StarInput(
            luminosity_solar=clamp_finite(self.luminosity_solar, 1e-4, 1e4, 1.0),
            uv_radiation=clamp_finite(self.uv_radiation, 0.0, 100.0, 1.0),
            flare_activity=clamp_finite(self.flare_activity, 0.0, 100.0, 0.1),
        )


@dataclass(frozen=True)
class PlanetInput:
    mass_earth: float = 1.0
    radius_earth: float = 1.0
    orbital_au: float = 1.0
    axial_tilt_deg: float = 23.4
    core_heat_index: float = 1.0
    atm_pressure_atm: float = 1.0
    element_abundances: dict[str, float] = field(default_factory=dict)

    def clamped(self) -> PlanetInput:
        clean_abundances: dict[str, float] = {}
        for elem_id, val in sorted(self.element_abundances.items()):
            clean_val = clamp_finite(val, 0.0, 1.0, 0.0)
            if clean_val > 0.0:
                clean_abundances[str(elem_id)] = clean_val
        return PlanetInput(
            mass_earth=clamp_finite(self.mass_earth, MIN_MASS_EARTH, MAX_MASS_EARTH, 1.0),
            radius_earth=clamp_finite(self.radius_earth, MIN_RADIUS_EARTH, MAX_RADIUS_EARTH, 1.0),
            orbital_au=clamp_finite(self.orbital_au, MIN_ORBITAL_AU, MAX_ORBITAL_AU, 1.0),
            axial_tilt_deg=clamp_finite(self.axial_tilt_deg, 0.0, 90.0, 23.4),
            core_heat_index=clamp_finite(self.core_heat_index, 0.0, 10.0, 1.0),
            atm_pressure_atm=clamp_finite(self.atm_pressure_atm, MIN_PRESSURE_ATM, MAX_PRESSURE_ATM, 1.0),
            element_abundances=clean_abundances,
        )


@dataclass(frozen=True)
class CycleTriggerInput:
    has_moon: bool = True
    moon_mass_ratio: float = 0.0123
    moon_orbit_dist: float = 1.0
    rotation_hours: float = 24.0
    geothermal_vent_density: float = 0.4

    def clamped(self) -> CycleTriggerInput:
        has_moon = bool(self.has_moon)
        orbit_dist = clamp_finite(self.moon_orbit_dist, 0.0, 100.0, 1.0)
        if not has_moon or orbit_dist < 1e-4:
            has_moon = False
            mass_ratio = 0.0
            orbit_dist = 0.0
        else:
            mass_ratio = clamp_finite(self.moon_mass_ratio, 0.0, 1.0, 0.01)
        return CycleTriggerInput(
            has_moon=has_moon,
            moon_mass_ratio=mass_ratio,
            moon_orbit_dist=orbit_dist,
            rotation_hours=clamp_finite(self.rotation_hours, 1.0, 5000.0, 24.0),
            geothermal_vent_density=clamp_finite(self.geothermal_vent_density, 0.0, 5.0, 0.4),
        )


@dataclass(frozen=True)
class WorldInput:
    seed: int = 42
    world_id: str = "world_001"
    star: StarInput = field(default_factory=StarInput)
    planet: PlanetInput = field(default_factory=PlanetInput)
    cycle_triggers: CycleTriggerInput = field(default_factory=CycleTriggerInput)
    unique_quota: int = 4
    require_life: bool = False

    def clamped(self) -> WorldInput:
        clean_id = (self.world_id or f"world_{abs(int(self.seed))}").strip()
        return WorldInput(
            seed=int(self.seed),
            world_id=clean_id,
            star=self.star.clamped(),
            planet=self.planet.clamped(),
            cycle_triggers=self.cycle_triggers.clamped(),
            unique_quota=max(0, min(64, int(self.unique_quota))),
            require_life=bool(self.require_life),
        )


@dataclass(frozen=True)
class PlanetaryGlobals:
    gravity_g: float
    escape_velocity_factor: float
    base_surface_pressure_atm: float
    magnetosphere_strength: float
    radiative_eq_temp_K: float
    axial_tilt_deg: float
    rotation_hours: float
    orbital_au: float

    def to_dict(self) -> dict[str, float]:
        return {
            "gravity_g": round(self.gravity_g, 6),
            "escape_velocity_factor": round(self.escape_velocity_factor, 6),
            "base_surface_pressure_atm": round(self.base_surface_pressure_atm, 8),
            "magnetosphere_strength": round(self.magnetosphere_strength, 6),
            "radiative_eq_temp_K": round(self.radiative_eq_temp_K, 4),
            "axial_tilt_deg": round(self.axial_tilt_deg, 4),
            "rotation_hours": round(self.rotation_hours, 4),
            "orbital_au": round(self.orbital_au, 6),
        }


@dataclass(frozen=True)
class BiomeCoordinates:
    lat_deg: float
    lon_deg: float
    elevation_m: float

    def to_dict(self) -> dict[str, float]:
        return {
            "lat_deg": round(self.lat_deg, 4),
            "lon_deg": round(self.lon_deg, 4),
            "elevation_m": round(self.elevation_m, 2),
        }


@dataclass(frozen=True)
class Microclimate:
    local_pressure_atm: float
    day_length_hours: float
    night_length_hours: float
    temp_day_peak_K: float
    temp_night_min_K: float
    temp_seasonal_swing_K: float
    mountain_shadow_factor: float
    uv_shielding_factor: float
    cloud_condensation_index: float

    def to_dict(self) -> dict[str, float]:
        return {
            "local_pressure_atm": round(self.local_pressure_atm, 8),
            "day_length_hours": round(self.day_length_hours, 4),
            "night_length_hours": round(self.night_length_hours, 4),
            "temp_day_peak_K": round(self.temp_day_peak_K, 4),
            "temp_night_min_K": round(self.temp_night_min_K, 4),
            "temp_seasonal_swing_K": round(self.temp_seasonal_swing_K, 4),
            "mountain_shadow_factor": round(self.mountain_shadow_factor, 6),
            "uv_shielding_factor": round(self.uv_shielding_factor, 6),
            "cloud_condensation_index": round(self.cloud_condensation_index, 6),
        }


@dataclass(frozen=True)
class CycleDriver:
    dominant_mechanism: str
    tidal_amplitude: float
    thermal_swing_amplitude: float
    geothermal_pulse: float
    em_pulse_flux: float
    cycle_frequency_hz_norm: float
    energy_ceiling: float
    stability_index: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "dominant_mechanism": self.dominant_mechanism,
            "tidal_amplitude": round(self.tidal_amplitude, 6),
            "thermal_swing_amplitude": round(self.thermal_swing_amplitude, 6),
            "geothermal_pulse": round(self.geothermal_pulse, 6),
            "em_pulse_flux": round(self.em_pulse_flux, 6),
            "cycle_frequency_hz_norm": round(self.cycle_frequency_hz_norm, 6),
            "energy_ceiling": round(self.energy_ceiling, 6),
            "stability_index": round(self.stability_index, 6),
        }


@dataclass(frozen=True)
class TerrainPhysics:
    erosion_rate: float
    wind_shear: float
    dominant_surface_fluid_density: float
    spire_formation_index: float

    def to_dict(self) -> dict[str, float]:
        return {
            "erosion_rate": round(self.erosion_rate, 6),
            "wind_shear": round(self.wind_shear, 6),
            "dominant_surface_fluid_density": round(self.dominant_surface_fluid_density, 6),
            "spire_formation_index": round(self.spire_formation_index, 6),
        }


@dataclass(frozen=True)
class SolventPool:
    element_id: str
    phase_window: str
    raw_phase: str
    state_primitive_id: str
    pool_abundance: float
    special_flags: tuple[str, ...]
    visual_baseline_ref: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "element_id": self.element_id,
            "phase_window": self.phase_window,
            "raw_phase": self.raw_phase,
            "state_primitive_id": self.state_primitive_id,
            "pool_abundance": round(self.pool_abundance, 6),
            "special_flags": list(self.special_flags),
            "visual_baseline_ref": self.visual_baseline_ref,
        }


@dataclass(frozen=True)
class CommonExoticPool:
    pool_id: str
    realm_level: str
    energy_leak_flux: float
    trace_catalysts: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "pool_id": self.pool_id,
            "realm_level": self.realm_level,
            "energy_leak_flux": round(self.energy_leak_flux, 6),
            "trace_catalysts": list(self.trace_catalysts),
        }


@dataclass(frozen=True)
class ChemicalViabilityPrecheck:
    viable_backbone_count: int
    top_backbone_hint: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "viable_backbone_count": int(self.viable_backbone_count),
            "top_backbone_hint": self.top_backbone_hint,
        }


@dataclass(frozen=True)
class Biome:
    biome_id: str
    relief_archetype: str
    coordinates: BiomeCoordinates
    microclimate: Microclimate
    cycle_driver: CycleDriver
    terrain_physics: TerrainPhysics
    solvent_pools: tuple[SolventPool, ...]
    common_exotic_pools: tuple[CommonExoticPool, ...]
    chemical_viability_precheck: ChemicalViabilityPrecheck
    emergent_params: MappingProxyType[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "biome_id": self.biome_id,
            "relief_archetype": self.relief_archetype,
            "coordinates": self.coordinates.to_dict(),
            "microclimate": self.microclimate.to_dict(),
            "cycle_driver": self.cycle_driver.to_dict(),
            "terrain_physics": self.terrain_physics.to_dict(),
            "solvent_pools": [p.to_dict() for p in self.solvent_pools],
            "common_exotic_pools": [p.to_dict() for p in self.common_exotic_pools],
            "chemical_viability_precheck": self.chemical_viability_precheck.to_dict(),
            "emergent_params": emergent_to_dict(sanitize_emergent_params(self.emergent_params)),
        }


@dataclass(frozen=True)
class BiomeAdjacencyEdge:
    world_id: str
    from_biome_id: str
    to_biome_id: str
    elevation_delta_m: float
    temp_delta_K: float
    pressure_delta_atm: float
    barrier_difficulty_norm: float
    migration_corridor_type: str


@dataclass(frozen=True)
class UniquePocket:
    world_id: str
    pocket_id: str
    biome_id: str
    realm_level_hint: str
    local_temp_K: float
    local_pressure_atm: float
    em_flux: float
    trace_elements_pipe: str
    habitat_geometry_hint: str
    isolation_shield_score: float


@dataclass(frozen=True)
class WorldState:
    schema_version: str
    world_id: str
    seed: int
    world_viability: str
    module0_fallback_active: bool
    planetary_globals: PlanetaryGlobals
    biomes: tuple[Biome, ...]
    emergent_params: MappingProxyType[str, Any] = field(
        default_factory=lambda: MappingProxyType({})
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "world_id": self.world_id,
            "seed": int(self.seed),
            "world_viability": self.world_viability,
            "module0_fallback_active": bool(self.module0_fallback_active),
            "planetary_globals": self.planetary_globals.to_dict(),
            "biomes": [b.to_dict() for b in self.biomes],
            "emergent_params": emergent_to_dict(sanitize_emergent_params(self.emergent_params)),
        }


@dataclass(frozen=True)
class WorldOutputBundle:
    world_state: WorldState
    adjacency_edges: tuple[BiomeAdjacencyEdge, ...]
    unique_pockets: tuple[UniquePocket, ...]
