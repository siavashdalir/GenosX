"""Domain subsystem extracted without changing the validated v3.0 algorithms."""
from __future__ import annotations
from ._shared import *
from .geology import _period_tables


def _world_character_inventory(cfg, biomes, timescale):
    """Classify present-day scenic and hazardous regions from modeled biome evidence."""
    policy = cfg.raw.get("world_generation_biases", {}).get(
        "present_day_scenic_and_dangerous_regions", {}
    )
    enabled = bool(policy.get("enabled", False))
    scenic_regions = []
    dangerous_regions = []
    scenic_archetypes = {"ALPINE_PEAK", "MOUNTAIN_RIDGE", "LOWLAND_COAST", "MID_PLATEAU"}
    for biome in biomes:
        if biome.get("vertical_layer") != "SURFACE":
            continue
        relief_span = max(0.0, float(biome.get("elevation_max_m", 0.0)) - float(biome.get("elevation_min_m", 0.0)))
        relief_score = float(np.clip(relief_span / 8000.0, 0.0, 1.0))
        solvent_score = float(np.clip(biome.get("solvent_depth_ratio", 0.0), 0.0, 1.0)) if biome.get("solvent_id") else 0.0
        moisture_score = float(np.clip(biome.get("cloud_condensation_index", 0.0), 0.0, 1.0))
        archetype_score = 0.8 if biome.get("relief_archetype") in scenic_archetypes else 0.35
        scenic_score = float(np.clip(0.40 * relief_score + 0.30 * solvent_score + 0.20 * moisture_score + 0.10 * archetype_score, 0.0, 1.0))
        scenic_tags = []
        archetype = str(biome.get("relief_archetype", ""))
        if archetype in {"ALPINE_PEAK", "MOUNTAIN_RIDGE"}:
            scenic_tags.append("dramatic_high_relief")
        if archetype == "LOWLAND_COAST" and biome.get("solvent_id"):
            scenic_tags.append("coastline_or_solvent_shore")
        if archetype == "DEEP_TRENCH_BASIN":
            scenic_tags.append("deep_trench_landscape")
        if archetype == "MID_PLATEAU" and relief_score >= 0.15:
            scenic_tags.append("broad_open_plateau_landscape")
        if moisture_score >= 0.45:
            scenic_tags.append("moisture_and_cloud_features")
        if relief_score >= 0.55:
            scenic_tags.append("strong_topographic_contrast")
        if scenic_score >= 0.18 and scenic_tags:
            scenic_regions.append({
                "biome_id": biome["biome_id"],
                "coordinates": {"latitude_deg": float(biome["lat_deg"]), "longitude_deg": float(biome["lon_deg"])},
                "spatial_reference": {"grid_file": "world_geography_grid.npz", "cell_map": "biome_index_map", "legend_file": "biome_index_legend.json", "biome_id": biome["biome_id"]},
                "scenic_score": scenic_score,
                "feature_tags": scenic_tags,
                "evidence": {
                    "relief_span_m": relief_span,
                    "relief_score": relief_score,
                    "solvent_id": str(biome.get("solvent_id", "")),
                    "solvent_depth_ratio": solvent_score,
                    "cloud_condensation_index": moisture_score,
                    "relief_archetype": archetype,
                },
            })

        hazard_score = float(np.clip(biome.get("hazard_index", 0.0), 0.0, 1.0))
        hazard_tags = []
        terrain_hazard_score = 0.0
        if float(biome.get("radiation_flux", 0.0)) >= 2.0:
            hazard_tags.append("high_radiation_exposure")
        if float(biome.get("temp_day_peak_K", 0.0)) >= 330.0 or float(biome.get("temp_night_min_K", 1e9)) <= 180.0:
            hazard_tags.append("extreme_thermal_conditions")
        if float(biome.get("wind_shear", 0.0)) >= 0.70:
            hazard_tags.append("severe_wind_corridor")
        if float(biome.get("geothermal_flux", 0.0)) >= 0.75:
            hazard_tags.append("intense_geothermal_activity")
        if archetype == "DEEP_TRENCH_BASIN":
            hazard_tags.append("deep_trench_exposure")
            terrain_hazard_score = max(terrain_hazard_score, 0.22)
        if archetype in {"ALPINE_PEAK", "MOUNTAIN_RIDGE"}:
            hazard_tags.append("steep_high_altitude_terrain")
            terrain_hazard_score = max(terrain_hazard_score, 0.18 * relief_score)
        if str(biome.get("primary_stratum", "")) in {"vent", "deep_trench", "alpine_ridge"}:
            hazard_tags.append("tectonically_complex_terrain")
            terrain_hazard_score = max(terrain_hazard_score, 0.18)
        if float(biome.get("local_pressure_atm", 1.0)) < 0.02:
            hazard_tags.append("near_vacuum_surface_pressure")
        hazard_score = max(hazard_score, terrain_hazard_score)
        if hazard_score >= 0.15 and hazard_tags:
            dangerous_regions.append({
                "biome_id": biome["biome_id"],
                "coordinates": {"latitude_deg": float(biome["lat_deg"]), "longitude_deg": float(biome["lon_deg"])},
                "spatial_reference": {"grid_file": "world_geography_grid.npz", "cell_map": "biome_index_map", "legend_file": "biome_index_legend.json", "biome_id": biome["biome_id"]},
                "hazard_score": hazard_score,
                "feature_tags": hazard_tags,
                "evidence": {
                    "hazard_index": float(np.clip(biome.get("hazard_index", 0.0), 0.0, 1.0)),
                    "terrain_hazard_score": terrain_hazard_score,
                    "temperature_day_peak_K": float(biome.get("temp_day_peak_K", 0.0)),
                    "temperature_night_min_K": float(biome.get("temp_night_min_K", 0.0)),
                    "pressure_atm": float(biome.get("local_pressure_atm", 0.0)),
                    "radiation_flux_proxy": float(biome.get("radiation_flux", 0.0)),
                    "wind_shear_proxy": float(biome.get("wind_shear", 0.0)),
                    "geothermal_flux_proxy": float(biome.get("geothermal_flux", 0.0)),
                },
            })
    scenic_regions.sort(key=lambda row: row["scenic_score"], reverse=True)
    dangerous_regions.sort(key=lambda row: row["hazard_score"], reverse=True)
    life_eligible = bool(timescale.get("abiotic_to_biotic_gate", False))
    require_both = enabled and life_eligible
    met = bool(scenic_regions and dangerous_regions)
    status = "not_required" if not require_both else ("met" if met else "unmet")
    return {
        "schema_version": "1.0",
        "scope": "present_day_current_state_only",
        "current_period_id": next((node["node_id"] for node in timescale.get("nodes", []) if node.get("level") == "PERIOD" and node.get("is_current")), None),
        "environmentally_eligible": life_eligible,
        "bias_enabled": enabled,
        "requires_scenic_and_dangerous_regions": require_both,
        "design_bias_status": status,
        "beautiful_regions": scenic_regions,
        "terrifying_regions": dangerous_regions,
        "prior_epochs_backfilled": False,
        "interpretation": "Relative spatial classifications derived from current-state modeled environmental fields; not calibrated aesthetic judgments or hazard probabilities.",
        "limitations": [
            "A scenic or dangerous classification is only emitted when supported by present-day biome evidence.",
            "The scores are engineering indices and are not observationally calibrated.",
            "Earlier eons and epochs are not assigned these present-day classifications.",
        ],
    }

def _serialize_bundle(out: Path, cfg, physics, grid, climate, hydro, biomes, surface_map, adjacency, plates, timescale, pockets, pocket_history, budget, provenance, seeds, assumptions, viability, nudges_applied=None):
    out.mkdir(parents=True,exist_ok=True)
    # Convert ndarray-backed masks to pure values only for final JSON; masks remain internal.
    state_biomes=[]
    for b in biomes:
      bi={k:v for k,v in b.items() if k!="mask" and not isinstance(v,np.ndarray)}
      coords={"lat_deg":b['lat_deg'],"lon_deg":b['lon_deg'],"elevation_m":b['elevation_m']}
      bi.update({"coordinates":coords,"microclimate":{"local_pressure_atm":b['local_pressure_atm'],"pressure_atm":b['local_pressure_atm'],
        "temperature_K":b['temp_mean_K'],"day_length_hours":b['day_length_hours'],"night_length_hours":b['night_length_hours'],
        "temp_day_peak_K":b['temp_day_peak_K'],"temp_night_min_K":b['temp_night_min_K'],"temp_seasonal_swing_K":b.get('temp_seasonal_swing_K',0.0),
        "mountain_shadow_factor":b['mountain_shadow_factor'],"uv_shielding_factor":b['uv_shielding_factor'],"cloud_condensation_index":b['cloud_condensation_index']},
        "cycle_driver":b['cycle_driver'],"terrain_physics":b['terrain_physics'],"solvent_pools":b['solvent_pools'],"common_exotic_pools":b['common_exotic_pools'],
        "chemical_viability_precheck":b['chemical_viability_precheck'],"emergent_params":{"geochemical_setting":b['geochemical_setting'],"physical_strata":b['physical_strata'],"region_cell_count":int(b['mask'].sum())}})
      state_biomes.append(bi)
    globals_out={k:physics[k] for k in ("gravity_g","escape_velocity_factor","base_surface_pressure_atm","magnetosphere_strength","radiative_eq_temp_K","axial_tilt_deg","rotation_hours","orbital_au")}
    globals_out.update({k:v for k,v in physics.items() if k not in globals_out})
    global_cycles={"TIDAL":physics['tidal_heating_index'],"THERMAL":float(np.mean([b['cycle_driver']['thermal_swing_amplitude'] for b in biomes])),
      "GEOTHERMAL":physics['internal_heat_index'],"ELECTROMAGNETIC":physics['magnetosphere_strength']}
    shape={"radius_m":physics['radius_m'],"mass_kg":physics['mass_kg'],"mean_density_kg_m3":physics['mean_density_kg_m3'],"oblateness":physics['oblateness'],
      "triaxiality":physics['triaxiality'],"max_relief_m":physics['max_relief_m'],"solvent_sea_level_m":hydro['sea_level_m'],
      "hydrologic_coverage_fraction":float(np.mean(hydro['solvent_mask'])),"tectonic_regime":grid['tectonic_regime'],"plate_count":len(plates),
      "grid_shape":[cfg.grid_rows,cfg.grid_cols],"area_total_km2":float(grid['cell_area_km2'].sum())}
    timeline_summary={"eon_count":sum(n['level']=="EON" for n in timescale['nodes']),"era_count":sum(n['level']=="ERA" for n in timescale['nodes']),
      "period_count":sum(n['level']=="PERIOD" for n in timescale['nodes']),"duration_myr":sum(n['duration_myr'] for n in timescale['nodes'] if n['level']=="EON"),
      "abiotic_to_biotic_gate":timescale['abiotic_to_biotic_gate'],"gate_metrics":timescale['gate_metrics'],
      "gate_semantics":"environmental_potential_only_not_evidence_of_life",
      "legacy_structural_timeline":True,
      "legacy_structural_timeline_role":"compatibility_only_not_authoritative",
      "current_period_id":""}
    # Fix current period expression separately, maintaining no temporal data leakage.
    timeline_summary['current_period_id']=next((n['node_id'] for n in timescale['nodes'] if n['level']=="PERIOD" and n['is_current']),
  next((n['node_id'] for n in timescale['nodes'] if n['level']=="EON" and n['is_current']),""))
    world_character = _world_character_inventory(cfg, biomes, timescale)
    world_state={"schema_version":"3.2","world_id":cfg.world_id,"seed":cfg.seed,
      "world_design_seed":cfg.raw.get("world_design_seed", cfg.seed),
      "world_generation_profile":cfg.raw.get("world_generation_profile", "unbiased"),
      "world_generation_profile_completeness":cfg.raw.get("world_generation_profile_completeness", {}),
      "world_generation_biases":cfg.raw.get("world_generation_biases", {}),
      "biosphere_design_bias":cfg.raw.get("biosphere_design_bias"),
      "world_viability":("NUDGED_VIABLE" if timescale['abiotic_to_biotic_gate'] and nudges_applied else ("VIABLE_LIFE" if timescale['abiotic_to_biotic_gate'] else "STERILE_WORLD")),
      "environmental_eligibility":("ELIGIBLE" if timescale['abiotic_to_biotic_gate'] else "NOT_ESTABLISHED"),
      "world_viability_semantics":"environmental_eligibility_only",
      "life_presence":"NOT_ASSERTED",
      "module0_fallback_active":False,"planetary_globals":globals_out,"biomes":state_biomes,"emergent_params":{"biome_count":len(biomes),"surface_biome_count":sum(b['vertical_layer']=="SURFACE" for b in biomes),
        "nudge_iterations":len([n for n in (nudges_applied or []) if n.get('status')=='APPLIED']),"history_gate_passed":timescale['abiotic_to_biotic_gate']},"module0_provenance":provenance,"seed_provenance":seeds,
      "world_shape_spec":shape,"timescale_summary":timeline_summary,"world_cycle_drivers":global_cycles,
      "world_character":world_character,"contract_warnings":[]}
    _atomic_json(out/"world_state.json",world_state)
    _atomic_json(out/"world_shape_spec.json",shape)
    _atomic_json(out/"world_character.json",world_character)
    # Stable row maps and legacy compatible CSVs.
    biome_rows=[]
    for b in biomes:
      top=b['viability_ranked_backbones'][0]['polymer_id'] if b['viability_ranked_backbones'] else "NONE"
      row={"world_id":cfg.world_id,"biome_id":b['biome_id'],"relief_archetype":b['relief_archetype'],"lat_deg":b['lat_deg'],"lon_deg":b['lon_deg'],"elevation_m":b['elevation_m'],
        "local_pressure_atm":b['local_pressure_atm'],"temp_night_min_K":b['temp_night_min_K'],"temp_day_peak_K":b['temp_day_peak_K'],"day_length_hours":b['day_length_hours'],
        "mountain_shadow_factor":b['mountain_shadow_factor'],"dominant_cycle_mechanism":b['cycle_driver']['dominant_mechanism'],"cycle_frequency_hz_norm":b['cycle_driver']['cycle_frequency_hz_norm'],
        "energy_ceiling":b['cycle_driver']['energy_ceiling'],"stability_index":b['cycle_driver']['stability_index'],"viable_backbone_count":b['chemical_viability_precheck']['viable_backbone_count'],
        "biome_name_tag":b['primary_stratum'].upper()+"_"+b['relief_archetype'],"vertical_layer":b['vertical_layer'],"primary_stratum":b['primary_stratum'],"area_km2":b['area_km2'],
        "elevation_min_m":b['elevation_min_m'],"elevation_max_m":b['elevation_max_m'],"temp_mean_K":b['temp_mean_K'],"temp_swing_K":b['temp_swing_K'],"solvent_id":b['solvent_id'],
        "medium_state":b['env_profile']['medium_state'],"state_primitive_id":b['solvent_pools'][0]['state_primitive_id'] if b['solvent_pools'] else "SOLID_CRYSTAL",
        "solvent_depth_ratio":b['solvent_depth_ratio'],"solvent_volatility":b['solvent_volatility'],"radiation_flux":b['radiation_flux'],"hazard_index":b['hazard_index'],"realm_bleed":b['realm_bleed'],
        "carrying_capacity_scalar":float(np.clip(b['area_km2']/max(1,float(np.max([x['area_km2'] for x in biomes]))),0,1)),"top_polymer_id":top,
        "viable_pair_count":b['chemical_viability_precheck']['viable_backbone_count'],"biotic_viable":bool(timescale['abiotic_to_biotic_gate'] and b['chemical_viability_precheck']['viable_backbone_count']),
        "local_abundances_json":json.dumps(b['local_abundances'],sort_keys=True,separators=(',',':'))}
      biome_rows.append(row)
    _atomic_csv(out/"biomes_summary.csv",BIOME_BASE_COLUMNS+BIOME_APPEND_COLUMNS,biome_rows)
    adj_rows=adjacency
    _atomic_csv(out/"biome_adjacency.csv",ADJ_BASE_COLUMNS+ADJ_APPEND_COLUMNS,adj_rows)
    pocket_rows=pockets
    _atomic_csv(out/"unique_pockets.csv",POCKET_BASE_COLUMNS+POCKET_APPEND_COLUMNS,pocket_rows)
    # New normalized tables.
    _atomic_csv(out/"tectonic_plates.csv",CSV_SCHEMAS['tectonic_plates.csv'],[{"world_id":cfg.world_id,**x} for x in plates])
    _atomic_csv(out/"tectonic_boundaries.csv",CSV_SCHEMAS['tectonic_boundaries.csv'],[{"world_id":cfg.world_id,**x} for x in grid['boundaries']])
    _atomic_csv(out/"hydrology_basins.csv",CSV_SCHEMAS['hydrology_basins.csv'],[{"world_id":cfg.world_id,**x} for x in hydro['basins']])
    pool_rows=[]; candidate_rows=[]
    for b in biomes:
      for x in b['solvent_pools']:
        pool_rows.append({"world_id":cfg.world_id,"biome_id":b['biome_id'],"element_id":x['element_id'],"phase_window":x.get('phase_window','DAY_PEAK'),"raw_phase":x['raw_phase'],"state_primitive_id":x['state_primitive_id'],"pool_abundance":x['pool_abundance'],"local_temp_K":x.get('local_temp_K',b['temp_mean_K']),"local_pressure_atm":x.get('local_pressure_atm',b['local_pressure_atm']),"visual_baseline_ref":x['visual_baseline_ref'],"special_flags_json":json.dumps(x['special_flags'])})
      for x in b['viability_ranked_backbones']:
        candidate_rows.append({"world_id":cfg.world_id,"biome_id":b['biome_id'],"environment_window":x['environment_window'],"rank":x['rank'],"polymer_id":x['polymer_id'],"solvent_id":x['solvent_id'],"solvent_phase":x['solvent_phase'],"viability_score":x['viability_score'],"backbone_element_ids_json":json.dumps(x['backbone_element_ids']),"nerve_signal_velocity_m_s":x['biomechanics']['nerve_signal_velocity_m_s'],'metabolic_drag_coefficient':x['biomechanics']['metabolic_drag_coefficient']})
    _atomic_csv(out/"biome_solvent_pools.csv",CSV_SCHEMAS['biome_solvent_pools.csv'],pool_rows)
    _atomic_csv(out/"biome_chemistry_candidates.csv",CSV_SCHEMAS['biome_chemistry_candidates.csv'],candidate_rows)
    _atomic_csv(out/"world_geologic_timescale.csv",CSV_SCHEMAS['world_geologic_timescale.csv'],timescale['timeline_rows'])
    _atomic_csv(out/"perturbation_events.csv",CSV_SCHEMAS['perturbation_events.csv'],timescale['events'])
    _atomic_csv(out/"perturbation_biome_effects.csv",CSV_SCHEMAS['perturbation_biome_effects.csv'],timescale['effects'])
    tsrows,adjperiods=_period_tables(cfg,biomes,adjacency,timescale,pockets)
    _atomic_csv(out/"biome_period_timeseries.csv",CSV_SCHEMAS['biome_period_timeseries.csv'],tsrows)
    _atomic_csv(out/"biome_adjacency_periods.csv",CSV_SCHEMAS['biome_adjacency_periods.csv'],adjperiods)
    _atomic_csv(out/"pocket_history.csv",CSV_SCHEMAS['pocket_history.csv'],pocket_history)
    # Grid arrays and manifests; no object dtypes and -1 is the overlay sentinel.
    blegend={"index_to_biome_id":{},"surface_index_to_biome_id":{},"overlay_index_to_biome_id":{}}
    bindex=np.full(surface_map.shape,-1,dtype=np.int16); atmindex=np.full(surface_map.shape,-1,dtype=np.int16); subindex=np.full(surface_map.shape,-1,dtype=np.int16)
    for idx,b in enumerate(biomes):
      blegend['index_to_biome_id'][str(idx)]=b['biome_id']
      if b['vertical_layer']=="SURFACE":
        sidx=int(b['biome_id'].split('::')[-1].split('_b')[1].split('_')[0])-1; blegend['surface_index_to_biome_id'][str(sidx)]=b['biome_id']; bindex[b['mask']]=sidx
      elif b['vertical_layer']=="ATMOSPHERIC":
        oidx=len([x for x in biomes[:idx] if x['vertical_layer']=="ATMOSPHERIC"]); atmindex[b['mask']]=oidx; blegend['overlay_index_to_biome_id'][f"atmosphere_{oidx}"]=b['biome_id']
      else:
        oidx=len([x for x in biomes[:idx] if x['vertical_layer']=="SUBSURFACE"]); subindex[b['mask']]=oidx; blegend['overlay_index_to_biome_id'][f"subsurface_{oidx}"]=b['biome_id']
    arrays={"cell_id":np.arange(surface_map.size,dtype=np.int32).reshape(surface_map.shape),"lat_deg":grid['lat_deg'].astype(np.float32),"lon_deg":grid['lon_deg'].astype(np.float32),"cell_area_km2":grid['cell_area_km2'].astype(np.float64),
      "elevation_m":grid['elevation_m'].astype(np.float32),"plate_id_map":grid['plate_id_map'].astype(np.int16),"boundary_type_map":grid['boundary_type_map'].astype(np.int8),
      "biome_index_map":bindex,"atmosphere_biome_index_map":atmindex,"subsurface_biome_index_map":subindex,"solvent_mask":hydro['solvent_mask'].astype(np.uint8),
      "solvent_depth_m":hydro['solvent_depth_m'].astype(np.float32),"flow_direction_map":hydro['flow_direction_map'].astype(np.int32),"river_flux_map":hydro['river_flux_map'].astype(np.float32),
      "basin_id_map":hydro['basin_id_map'].astype(np.int16),"moisture_flux_map":climate['moisture_flux_map'].astype(np.float32),"geothermal_flux_map":grid['geothermal_flux_map'].astype(np.float32),
      "shadow_map":climate['shadow_map'].astype(np.float32),"wind_shear_map":climate['wind_shear_map'].astype(np.float32),
      "erosion_rate_map":climate['erosion_rate_map'].astype(np.float32),"radiation_flux_map":climate['radiation_flux_map'].astype(np.float32),
      "uv_shield_map":climate['uv_shield_map'].astype(np.float32),"temp_day_map":climate['temp_day_map'].astype(np.float32),
      "temp_night_map":climate['temp_night_map'].astype(np.float32),"pressure_map":climate['pressure_map'].astype(np.float32),
      "hydrostatic_pressure_atm_map":climate['hydrostatic_pressure_atm_map'].astype(np.float32),"environment_pressure_atm_map":climate['environment_pressure_atm_map'].astype(np.float32)}
    npz_tmp=out/"world_geography_grid.npz.tmp"
    with npz_tmp.open('wb') as fh: np.savez_compressed(fh,**arrays)
    npz_tmp.replace(out/"world_geography_grid.npz")
    arr_meta={k:{"shape":list(v.shape),"dtype":str(v.dtype),"units":("degrees" if k.endswith("_deg") else "km2" if k=="cell_area_km2" else "m" if k.endswith("_m") or k in ("elevation_m",) else "atm" if "pressure" in k else "K" if k.startswith("temp_") else "dimensionless"),"sentinel":-1 if "index_map" in k or k in ("flow_direction_map","basin_id_map") else None,
      "sha256":hashlib.sha256(np.ascontiguousarray(v).tobytes()).hexdigest()} for k,v in arrays.items()}
    grid_manifest={"schema_version":"1.0","file":"world_geography_grid.npz","grid_shape":[cfg.grid_rows,cfg.grid_cols],"indexing":"[latitude_row, longitude_column]","latitude_order":"south_to_north","longitude_order":"west_to_east; periodic wrap","neighbor_rule":"4-neighbor; longitude wraps; latitude does not wrap; polar cells use adjacent latitude-row cells","pole_handling":"cell-centered finite latitude bands; no singular pole vertex","boundary_type_legend":{"0":"NONE","1":"CONVERGENT","2":"DIVERGENT","3":"TRANSFORM"},"array_manifest":arr_meta}
    _atomic_json(out/"grid_manifest.json",grid_manifest); _atomic_json(out/"biome_index_legend.json",blegend)
    # Versioned static-world handoff for Module 2. References are package-relative;
    # downstream modules must not infer life from environmental eligibility.
    module2_contract={
      "schema_version":"1.1","contract_type":"module1_to_module2_static_world",
      "world_id":cfg.world_id,"life_presence":"NOT_ASSERTED",
      "world_viability_semantics":"environmental_eligibility_only",
      "artifact_refs":{
        "world_state":"world_state.json","world_character":"world_character.json","biomes_summary":"biomes_summary.csv",
        "biome_adjacency":"biome_adjacency.csv","unique_pockets":"unique_pockets.csv",
        "world_geography_grid":"world_geography_grid.npz","grid_manifest":"grid_manifest.json",
        "module1_manifest":"module1_manifest.json"},
      "world_generation_provenance":{
        "world_seed":int(cfg.seed),
        "world_design_seed":int(cfg.raw.get("world_design_seed", cfg.seed)),
        "profile":str(cfg.raw.get("world_generation_profile","unbiased")),
        "profile_completeness":cfg.raw.get("world_generation_profile_completeness",{}),
        "biases":cfg.raw.get("world_generation_biases",{}),
      },
      "module1_provenance":{"release":str(cfg.raw.get("module1_version","3.2.0-independent-worlds")),
        "module0":provenance}}
    _atomic_json(out/"module1_to_module2_input.json",module2_contract)
    # Assumption/provenance labels and output digests, excluding self-referential manifest.
    files=[]
    for fp in sorted(out.iterdir()):
      if fp.is_file() and fp.name!="module1_manifest.json":
        rows=None
        if fp.suffix=='.csv':
          with fp.open(encoding='utf-8',newline='') as f: rows=max(0,sum(1 for _ in f)-1)
        files.append({"path":fp.name,"bytes":fp.stat().st_size,"sha256":_hash_file(fp),"row_count":rows})
    manifest={"schema_version":"3.0","module":"module1_world_engine","world_id":cfg.world_id,"seed":cfg.seed,
      "versions":{"module1":"3.2.0-independent-worlds","python":platform.python_version(),"numpy":np.__version__},"config":cfg.raw,
      "config_value_status":{"provided_world_parameters":"SUPPLIED","grid_rows":"ASSUMED_DEFAULT_OR_OVERRIDE","grid_cols":"ASSUMED_DEFAULT_OR_OVERRIDE",
        "host_star_age_myr":"ASSUMED" if 'host_star_age_myr' not in cfg.raw else "SUPPLIED","albedo":"ASSUMED" if 'albedo' not in cfg.raw else "SUPPLIED",
        "atmosphere_molar_mass_kg_mol":"ASSUMED" if 'atmosphere_molar_mass_kg_mol' not in cfg.raw else "SUPPLIED","atmosphere_cp_j_kg_k":"ASSUMED" if 'atmosphere_cp_j_kg_k' not in cfg.raw else "SUPPLIED"},
      "seed_tree":seeds,"module0_provenance":provenance,"module0_fallback_active":False,"files":files,
      "contract_conflicts_and_resolutions":[{"conflict":"ACCRETION_ABIOTIC archetype lists eras while Eon slot forbids eras","resolution":"slot.era_bearing=false wins; accretion Eon is a single timeslice"},
        {"conflict":"Legacy COMPLEX_BIOSPHERE slot could be misread as proof of life","resolution":"biotic_realized is always false; Module 1 exports environmental eligibility only and Module 3A owns life emergence"},
        {"conflict":"Legacy slot-based geological timescale could be mistaken for causal history","resolution":"Retained as compatibility-only structural output; planetary_evolution.json and module1_environment_handoff.json are the authoritative age-based environmental records"},
        {"conflict":"Two prompts name some output files differently","resolution":"PROMPT_Module1_v3_FINAL.md is authoritative: world_geography_grid.npz and grid_manifest.json"}],
      "assumptions":assumptions,"pocket_budget":budget,"nudges_applied":list(nudges_applied or []),"runtime_environment":{"platform":platform.platform()}}
    _atomic_json(out/"module1_manifest.json",manifest)
    return world_state,manifest

__all__ = [name for name in globals() if name.startswith("_") and not name.startswith("__")]