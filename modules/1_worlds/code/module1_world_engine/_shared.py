"""Module 1 v3 deterministic planetary generator.

The implementation is a game-scale physical model. Each approximation and missing
host parameter is carried into assumptions/provenance rather than presented as data.
"""
from __future__ import annotations

import csv
from collections import deque
import hashlib
import heapq
import json
import math
import os
import platform
import shutil
import sys
import time
import tracemalloc
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import numpy as np

from .seeds import derive_seed, seed_tree

G = 6.67430e-11
M_EARTH = 5.9722e24
R_EARTH = 6.371e6
SIGMA = 5.670374419e-8
SOLAR_LUMINOSITY = 3.828e26

REALM_LEVELS = ("AIR", "LIQUID", "SOLID", "PLASMA", "SUPERCRITICAL", "COMPOUND")
VALID_STRATA = {"abyssal", "alpine_ridge", "atmosphere", "coastal", "deep_trench", "lithic", "ocean", "shallow_subsurface", "subsurface", "surface", "vent"}

BIOME_BASE_COLUMNS = ["world_id","biome_id","relief_archetype","lat_deg","lon_deg","elevation_m","local_pressure_atm","temp_night_min_K","temp_day_peak_K","day_length_hours","mountain_shadow_factor","dominant_cycle_mechanism","cycle_frequency_hz_norm","energy_ceiling","stability_index","viable_backbone_count"]
BIOME_APPEND_COLUMNS = ["biome_name_tag","vertical_layer","primary_stratum","area_km2","elevation_min_m","elevation_max_m","temp_mean_K","temp_swing_K","solvent_id","medium_state","state_primitive_id","solvent_depth_ratio","solvent_volatility","radiation_flux","hazard_index","realm_bleed","carrying_capacity_scalar","top_polymer_id","viable_pair_count","biotic_viable","local_abundances_json"]
ADJ_BASE_COLUMNS = ["world_id","from_biome_id","to_biome_id","elevation_delta_m","temp_delta_K","pressure_delta_atm","barrier_difficulty_norm","migration_corridor_type"]
ADJ_APPEND_COLUMNS = ["adjacency_kind","shared_border_km","footprint_overlap_km2","pass_slope_deg","corridor_state","pass_lat_deg","pass_lon_deg"]
POCKET_BASE_COLUMNS = ["world_id","pocket_id","biome_id","realm_level_hint","local_temp_K","local_pressure_atm","em_flux","trace_elements_pipe","habitat_geometry_hint","isolation_shield_score"]
POCKET_APPEND_COLUMNS = ["lat_deg","lon_deg","elevation_m","grid_cell_id","physical_stratum","refugia_type","solvent_id","state_primitive_id","harmonic_freq_hz","formed_period_id","formed_period_index","stability_status"]

CSV_SCHEMAS = {
 "tectonic_plates.csv": ["world_id","plate_id","plate_type","area_fraction","pole_lat_deg","pole_lon_deg","angular_velocity_deg_myr","mean_thickness_km"],
 "tectonic_boundaries.csv": ["world_id","boundary_id","plate_a_id","plate_b_id","boundary_type","length_km","convergence_cm_yr","slip_cm_yr","stress_index"],
 "hydrology_basins.csv": ["world_id","basin_id","solvent_id","basin_type","area_km2","volume_km3","mean_depth_m","outlet_cell_id","drainage_class"],
 "biome_solvent_pools.csv": ["world_id","biome_id","element_id","phase_window","raw_phase","state_primitive_id","pool_abundance","local_temp_K","local_pressure_atm","visual_baseline_ref","special_flags_json"],
 "biome_chemistry_candidates.csv": ["world_id","biome_id","environment_window","rank","polymer_id","solvent_id","solvent_phase","viability_score","backbone_element_ids_json","nerve_signal_velocity_m_s","metabolic_drag_coefficient"],
 "world_geologic_timescale.csv": ["world_id","node_id","level","parent_id","order_index","slot_id","archetype_id","name","start_myr_bp","end_myr_bp","duration_myr","biotic_allowed","biotic_realized","redox_marker","catalytic_marker","redox_score","catalytic_score","boundary_class_at_end","boundary_event_id","is_current","global_temp_mean_K","solvent_level_m"],
 "perturbation_events.csv": ["world_id","event_id","perturbation_id","eon_id","era_id","period_id","start_myr_bp","end_myr_bp","duration_myr","severity","boundary_class","is_boundary_event","affected_strata_json"],
 "perturbation_biome_effects.csv": ["world_id","event_id","biome_id","biome_depth_or_exposure","has_refugia","refugium_type","effective_stress","survival_fraction","connectivity_delta","connectivity_effect","realm_bleed_multiplier"],
 "biome_period_timeseries.csv": ["world_id","timeslice_id","biome_id","exists","temp_day_peak_K","temp_night_min_K","local_pressure_atm","solvent_id","medium_state","solvent_depth_ratio","radiation_flux","hazard_index","solvent_volatility","realm_bleed","viable_backbone_count","top_polymer_id","change_driver","elevation_delta_m","relative_sea_level_delta_m","redox_score","catalytic_score","active_perturbation_ids_json","pocket_count"],
 "biome_adjacency_periods.csv": ["world_id","timeslice_id","from_biome_id","to_biome_id","corridor_state","barrier_difficulty_norm","cause_type","cause_event_ids_json"],
 "pocket_history.csv": ["world_id","pocket_id","history_event","timeslice_id","cause_event_id"],
}

@dataclass(frozen=True)
class WorldGenerationConfig:
    raw: dict[str, Any]
    server_id: str = "server_default"
    grid_rows: int = 96
    grid_cols: int = 192
    biome_target_count: int = 16
    include_early_biosphere: bool = False
    host_star_age_myr: float = 5000.0
    albedo: float = 0.30
    atmosphere_molar_mass_kg_mol: float = 0.029
    atmosphere_cp_j_kg_k: float = 1004.0
    planet_age_myr: float = 5000.0

    @property
    def world_id(self) -> str: return str(self.raw.get("world_id", "world_001"))
    @property
    def seed(self) -> int: return int(self.raw.get("root_seed", self.raw.get("seed", 42)))

    @classmethod
    def from_dict(cls, raw: dict[str, Any], overrides: dict[str, Any] | None = None) -> "WorldGenerationConfig":
        data = dict(raw)
        if overrides: data.update(overrides)
        rows = int(data.get("grid_rows", 96)); cols = int(data.get("grid_cols", 192))
        if rows < 8 or cols < 16 or rows * cols > 2_000_000: raise ValueError("grid resolution must be >=8x16 and <=2M cells")
        count = int(data.get("biome_target_count", 16))
        if not 12 <= count <= 20: raise ValueError("biome_target_count must be in [12,20]")
        host_age = float(data.get("host_star_age_myr", 5000.0))
        planet_age = float(data.get("planet_age_myr", host_age))
        if host_age <= 0 or planet_age <= 0 or planet_age > host_age:
            raise ValueError("planet age must be positive and cannot exceed host-star age")
        return cls(data, str(data.get("server_id", "server_default")), rows, cols, count,
                   bool(data.get("include_early_biosphere", False)),
                   host_age, float(data.get("albedo", 0.30)),
                   float(data.get("atmosphere_molar_mass_kg_mol", 0.029)),
                   float(data.get("atmosphere_cp_j_kg_k", 1004.0)), planet_age)


def _cell_neighbors(i:int,j:int,nr:int,nc:int):
    """Yield four-neighbour grid cells with longitude wrapping."""
    for di,dj in ((-1,0),(1,0),(0,-1),(0,1)):
        ni=i+di; nj=(j+dj)%nc
        if 0<=ni<nr:
            yield ni,nj

def _clip(x, lo, hi): return np.clip(x, lo, hi)
def _f(x: Any, default: float=0.0) -> float:
    try:
        v=float(x)
        return v if math.isfinite(v) else default
    except (TypeError, ValueError): return default
def _hash_file(path: Path) -> str:
    h=hashlib.sha256()
    with path.open('rb') as fh:
        for chunk in iter(lambda:fh.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()
def _jsonable(o: Any) -> Any:
    if isinstance(o, dict): return {str(k):_jsonable(v) for k,v in o.items()}
    if isinstance(o, (list,tuple)): return [_jsonable(v) for v in o]
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (np.floating,)): return float(o)
    if isinstance(o, (np.bool_,)): return bool(o)
    if isinstance(o, float) and not math.isfinite(o): raise ValueError("non-finite number in serialized output")
    return o

def _atomic_json(path: Path, value: Any):
    tmp=path.with_suffix(path.suffix+'.tmp')
    with tmp.open('w',encoding='utf-8') as f: json.dump(_jsonable(value),f,indent=2,ensure_ascii=False,allow_nan=False); f.write('\n')
    tmp.replace(path)

def _atomic_csv(path: Path, columns: list[str], rows: list[dict[str,Any]]):
    tmp=path.with_suffix(path.suffix+'.tmp')
    with tmp.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=columns,extrasaction='ignore'); w.writeheader()
        for row in rows: w.writerow({k: row.get(k, "") for k in columns})
    tmp.replace(path)

def _read_json(p: Path) -> dict[str,Any]:
    with p.open('r',encoding='utf-8') as f: return json.load(f)


def _provenance(snapshot, module0_data_dir: Path, archive_path: Path | None) -> dict[str,Any]:
    expected={"0A":"0A.3.0","0B":"0B.3.0","0C":"0C.3.0","0D":"0D.1.0","0E":"0E.3.0","0F":"0F.1.0"}
    actual={"0A":snapshot.s0a.schema_version,"0B":snapshot.s0b.schema_version,"0C":snapshot.s0c.schema_version,
            "0D":snapshot.s0d.schema_version,"0E":snapshot.s0e.schema_version,"0F":snapshot.s0f.schema_version}
    if actual != expected: raise RuntimeError(f"Module 0 schema version mismatch: expected {expected}, found {actual}")
    return {"registry_state":snapshot.state,"any_fallback":snapshot.any_fallback,"cross_ref_warnings":list(snapshot.cross_ref_warnings),
            "schema_versions":actual,"release_archive_sha256":_hash_file(archive_path) if archive_path and archive_path.is_file() else None,
            "data_dir":str(module0_data_dir.resolve()),"element_ids":sorted(snapshot.s0a.elements),
            "polymer_ids":sorted(snapshot.s0a.polymers),"state_primitive_ids":sorted(snapshot.s0b.states),
            "perturbation_ids":sorted(snapshot.s0b.perturbations)}


def _physics(cfg: WorldGenerationConfig) -> dict[str,float]:
    d=cfg.raw; star=d.get('star',{}); p=d.get('planet',{}); cyc=d.get('cycle_triggers',{})
    mass=_f(p.get('mass_earth'),1.0)*M_EARTH; radius=_f(p.get('radius_earth'),1.0)*R_EARTH
    lum=_f(star.get('luminosity_solar'),1.0)*SOLAR_LUMINOSITY; au=max(.01,_f(p.get('orbital_au'),1.0))*1.495978707e11
    g=G*mass/(radius*radius); escape=math.sqrt(2*G*mass/radius); density=mass/(4/3*math.pi*radius**3)
    albedo=cfg.albedo
    teq=(lum*(1-albedo)/(16*math.pi*SIGMA*au*au))**0.25
    pressure=max(1e-8,_f(p.get('atm_pressure_atm'),1.0))
    # Compact grey greenhouse calibration: log-pressure response capped to avoid runaway.
    greenhouse=min(180.0, 43.2*math.log1p(pressure)/math.log(2.0)*min(2.0,cfg.atmosphere_molar_mass_kg_mol/0.029))
    core=max(0,_f(p.get('core_heat_index'),1.0)); rot=max(1,_f(cyc.get('rotation_hours'),24))
    moons=d.get('moons',cyc.get('moons'))
    if isinstance(moons,list):
      tide=sum(max(0.0,_f(m.get('mass_ratio',m.get('mass_planet_ratio',0.0)),0.0)) /
               max(0.1,_f(m.get('orbital_distance_earth_moon',m.get('distance_earth_moon',1.0)),1.0))**3
               for m in moons if isinstance(m,dict))
      moon_count=len(moons)
    else:
      moon_mass=max(0,_f(cyc.get('moon_mass_ratio'),0.0)) if cyc.get('has_moon',False) else 0.0
      moon_dist=max(.1,_f(cyc.get('moon_orbit_dist'),1.0)) if moon_mass else 1e6
      tide=moon_mass/(moon_dist**3); moon_count=1 if moon_mass else 0
    tidally_locked=bool(p.get('tidally_locked',cyc.get('tidally_locked',False)))
    solar_cycle=max(.01,_f(cyc.get('orbital_period_hours',p.get('orbital_period_hours',rot)),rot)) if tidally_locked else rot
    magneto=max(0.0,min(3.0,core*(mass/M_EARTH)**0.6*(24/rot)**0.35))
    internal=max(0.0,core*(mass/M_EARTH)**0.65 + 0.8*tide)
    age=cfg.host_star_age_myr
    # Surface gravity in Earth-g and legacy escape factor.
    return {"gravity_g":g/9.80665,"escape_velocity_factor":escape/math.sqrt(2*G*M_EARTH/R_EARTH),
        "escape_velocity_m_s":escape,"mean_density_kg_m3":density,"mean_density_g_cm3":density/1000,
        "base_surface_pressure_atm":pressure,"magnetosphere_strength":magneto,"radiative_eq_temp_K":teq,
        "equilibrium_temp_greenhouse_K":teq+greenhouse,"greenhouse_delta_K":greenhouse,"axial_tilt_deg":_f(p.get('axial_tilt_deg'),23.4),
        "rotation_hours":rot,"solar_cycle_hours":solar_cycle,"tidally_locked":tidally_locked,"moon_count":moon_count,"orbital_au":au/1.495978707e11,"mass_kg":mass,"radius_m":radius,
        "luminosity_solar":lum/SOLAR_LUMINOSITY,"host_star_age_myr":age,"planet_age_myr":cfg.planet_age_myr,"tidal_heating_index":tide,
        "internal_heat_index":internal,"oblateness":min(.08,0.00335*(rot/24)**-2*(1/max(.05,g/9.80665))),
        "triaxiality":min(.04,0.001*(mass/M_EARTH)**-0.35),"max_relief_m":20000*max(1e-4,g/9.80665)**-0.35}

__all__ = [name for name in globals() if not name.startswith("__")]

def resolve_external_artifact_path(
    output_path: str | Path,
    repository_root: str | Path,
) -> Path:
    """Resolve a writable artifact location outside the immutable source tree."""
    repository = Path(repository_root).expanduser().resolve()
    destination = Path(output_path).expanduser().resolve()
    if destination == repository or destination.is_relative_to(repository):
        raise ValueError(
            f"Generation output must be outside the GenosX source checkout: {destination}"
        )
    return destination
