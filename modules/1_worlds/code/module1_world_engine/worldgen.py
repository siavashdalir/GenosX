"""Top-level Module 1 build orchestration and bundle validation."""
from __future__ import annotations
import hashlib
from ._shared import *
from ._shared import resolve_external_artifact_path
from .planetary import _physics
from .surface_grid import _grid, _cell_neighbors
from .climate import _climate
from .hydrology import _hydrology
from .geochemistry import _local_abundances, _geochemistry_and_cycles
from .biomes import (_pick_biome_seeds, _connected_partition, _archetype, _day_length, _build_biomes, _biome_adjacency)
from .geology import _duration_for_slot, _split_periods, _timescale, _period_tables
from .pockets import _pockets
from .serialization import _serialize_bundle

def _generate_world_impl(
    config: dict[str, Any] | WorldGenerationConfig,
    output_dir: str | Path,
    *,
    production_approval: dict[str, Any] | None = None,
    expected_commit_sha: str | None = None,
    snapshot=None,
    module0_data_dir: str | Path | None = None,
    module0_archive_path: str | Path | None = None,
    grid_override: tuple[int, int] | None = None,
    _nudge_history=None,
    _nudge_attempt: int = 0,
) -> dict[str, Any]:
    """Internal world-generation kernel with its own fail-closed approval check."""
    from genosx_core.executor import verify_production_readiness_approval

    verify_production_readiness_approval(
        production_approval, expected_commit_sha
    )
    output_dir = resolve_external_artifact_path(
        output_dir, Path(__file__).resolve().parents[4]
    )
    if isinstance(config,WorldGenerationConfig): cfg=config
    else:
      raw=dict(config)
      if grid_override: raw['grid_rows'],raw['grid_cols']=grid_override
      cfg=WorldGenerationConfig.from_dict(raw)
    # snapshot is retained only for tests/internal reuse; a production call must load strict live data.
    if snapshot is None:
      if module0_data_dir is None: raise ValueError("module0_data_dir is required for strict live bootstrap")
      from module0_registry import Module0Registry
      snapshot=Module0Registry.require_live_snapshot(module0_data_dir)
    if snapshot.state!="ready_immutable" or snapshot.any_fallback or snapshot.cross_ref_warnings:
      raise RuntimeError("Module 0 snapshot must be ready_immutable, fallback-free, and warning-free")
    root=cfg.seed; seeds=seed_tree(root,cfg.server_id,cfg.world_id); streams=seeds['streams']; nudge_history=list(_nudge_history or [])
    out=Path(output_dir); stage=out.with_name(out.name+".staging")
    if stage.exists(): shutil.rmtree(stage)
    stage.mkdir(parents=True)
    started=time.perf_counter(); tracemalloc.start()
    provenance=_provenance(snapshot,Path(module0_data_dir or "<in-memory>"),Path(module0_archive_path) if module0_archive_path else None)
    physics=_physics(cfg); grid=_grid(cfg,physics,streams)
    # Heat flow is spatially variable from core state, plate boundaries and latitude.
    geo_base=physics['internal_heat_index']; grid['geothermal_flux_map']=np.clip(geo_base*(.35+.55*(grid['boundary_type_map']>0)+.15*np.cos(np.radians(grid['lat_deg'])))
      + .2*physics['geothermal_vent_density'],0,2).astype(np.float32)
    climate=_climate(cfg,physics,grid)
    hydro=_hydrology(cfg,physics,grid,climate,snapshot,streams)
    # _hydrology resolves the hydrostatic map once the solvent column is known.
    climate['moisture_flux_map']=np.clip(climate['moisture_flux_map']+hydro['river_flux_map']/(np.max(hydro['river_flux_map'])+1)*.2,0,1)
    # Runtime terrain process fields are resolved per cell for downstream terrain compilation.
    nlat, nlon = grid['elevation_m'].shape
    dy = physics['radius_m'] * math.pi / nlat
    dx = np.maximum(1.0, physics['radius_m'] * np.cos(np.radians(grid['lat_deg'])) * (2*math.pi/nlon))
    dz_dy, dz_dx_index = np.gradient(grid['elevation_m'].astype(np.float64))
    slope = np.hypot(dz_dy/dy, dz_dx_index/dx)
    slope_fraction = np.clip(np.arctan(slope)/(math.pi/2), 0, 1)
    climate['erosion_rate_map'] = np.clip(.34*np.clip(climate['wind_shear_map']/2,0,1)
        + .26*climate['moisture_flux_map'] + .25*hydro['solvent_mask'] + .15*slope_fraction, 0, 1).astype(np.float32)
    # Water/solvent thermal inertia reduces swing only where the selected solvent is phase-stable.
    wet=hydro['solvent_mask'].astype(bool); damp=np.where(wet,.68,1.0)
    mean=(climate['temp_day_map']+climate['temp_night_map'])/2; half=(climate['temp_day_map']-climate['temp_night_map'])/2*damp
    climate['temp_day_map']=mean+half; climate['temp_night_map']=mean-half
    grid.update(climate)
    grid.update({"solvent_depth_m":hydro['solvent_depth_m'],"solvent_mask":hydro['solvent_mask'],"selected_solvent_id":hydro['solvent_id']})
    biomes,surface_map=_build_biomes(cfg,physics,grid,climate,hydro,snapshot,streams)
    # Recalculate local abundance and pool chemistry after hydrology and local biome assignment.
    viability,chem_rows,pool_rows=_geochemistry_and_cycles(cfg,physics,biomes,snapshot,streams)
    grid['geothermal_flux_map']=grid['geothermal_flux_map']
    # Physical strata and common realm pools are also used by history event scoping.
    adjacency,pair_info=_biome_adjacency(cfg,biomes,surface_map,grid)
    timescale=_timescale(cfg,physics,biomes,snapshot,streams,viability)
    # Bounded require_life policy: only physical environment parameters may be
    # nudged. Bulk elemental abundance, catalysts and Module 0 data are immutable.
    if bool(cfg.raw.get('require_life',False)) and not timescale['abiotic_to_biotic_gate']:
      metrics=timescale['gate_metrics']; raw=dict(cfg.raw); planet=dict(raw.get('planet',{})); record=None
      if _nudge_attempt<2 and not metrics['persistent_energy_gradient']:
        before=_f(planet.get('core_heat_index'),1.0); cap=1.5; after=min(cap,before+.15)
        record={"status":"APPLIED" if after>before else "CAP_REACHED","parameter":"planet.core_heat_index","before":before,"after":after,"cap":cap,"reason":"Raise endogenous energy-gradient potential without changing elemental inventory."}
        if after>before:
          planet['core_heat_index']=after; raw['planet']=planet; nudge_history.append(record)
          if stage.exists(): shutil.rmtree(stage)
          if tracemalloc.is_tracing(): tracemalloc.stop()
          return _generate_world_impl(raw,output_dir,production_approval=production_approval,expected_commit_sha=expected_commit_sha,snapshot=snapshot,module0_data_dir=module0_data_dir,module0_archive_path=module0_archive_path,grid_override=grid_override,_nudge_history=nudge_history,_nudge_attempt=_nudge_attempt+1)
        nudge_history.append(record)
      elif _nudge_attempt<2 and not metrics['stable_solvent']:
        abund=planet.get('element_abundances',{}); solvent_ids=[e.id for e in snapshot.s0a.elements.values() if 'SOLVENT_CANDIDATE' in (set(e.role_flags.split('|')) if isinstance(e.role_flags,str) else set(e.role_flags))]; has_candidate=any(_f(abund.get(eid),0)>.01 for eid in solvent_ids)
        if has_candidate:
          before=_f(planet.get('atm_pressure_atm'),1.0); cap=10.0; after=min(cap,max(before*1.25,before+.05))
          record={"status":"APPLIED" if after>before else "CAP_REACHED","parameter":"planet.atm_pressure_atm","before":before,"after":after,"cap":cap,"reason":"Bounded pressure adjustment to test phase stability of supplied solvent candidates; no solvent is added."}
          if after>before:
            planet['atm_pressure_atm']=after; raw['planet']=planet; nudge_history.append(record)
            if stage.exists(): shutil.rmtree(stage)
            if tracemalloc.is_tracing(): tracemalloc.stop()
            return _generate_world_impl(raw,output_dir,production_approval=production_approval,expected_commit_sha=expected_commit_sha,snapshot=snapshot,module0_data_dir=module0_data_dir,module0_archive_path=module0_archive_path,grid_override=grid_override,_nudge_history=nudge_history,_nudge_attempt=_nudge_attempt+1)
          nudge_history.append(record)
        else:
          nudge_history.append({"status":"BLOCKED","parameter":"none","before":None,"after":None,"cap":None,"reason":"No supplied solvent candidates; require_life cannot invent volatile inventory."})
      else:
        nudge_history.append({"status":"BLOCKED","parameter":"none","before":None,"after":None,"cap":None,"reason":f"Physical nudge cannot create missing redox/catalytic elements; gate metrics={metrics}."})
    pockets,pocket_history,budget=_pockets(cfg,biomes,snapshot,timescale,streams,grid,surface_map,physics,hydro['solvent_id'])
    assumptions={"host_star_age_myr":"5000 Myr when absent; supplied configs omit stellar age. Explicit ASSUMED input.",
      "albedo":"0.30 when absent; bolometric Bond albedo proxy. Explicit ASSUMED input.",
      "atmosphere_molar_mass_kg_mol":"0.029 kg/mol when absent; atmosphere-composition-independent approximation. Explicit ASSUMED input.",
      "atmosphere_cp_j_kg_k":"1004 J kg-1 K-1 when absent; diatomic reference-gas approximation. Explicit ASSUMED input.",
      "tectonics":"Plate kinematics use stochastic rotation poles and local relative-velocity projection; game-scale not a mantle convection solver.",
      "hydrology":"Closed spherical grid uses low-elevation endorheic outlets; selected solvent inventory abundance maps to a derived coverage quantile. Submerged cells add rho*g*h hydrostatic pressure to local atmospheric pressure; dry cells retain barometric pressure.",
      "climate":"Grey greenhouse calibrated to a 43.2 K reference-pressure increment plus a bounded dry-adiabatic lower-atmosphere lapse, thermal inertia, capped diurnal excursions and latitude/illumination proxies. Not a GCM or detailed radiative-transfer model.",
      "geochemistry":"0-1 Module 0 abundance scale; omitted IDs are zero in supplied maps. Enrichment multipliers only act on supplied non-zero inventory.",
      "biomes":"Seeded multi-source geodesic region growth ensures connected labels; overlays are independently connected footprints.",
      "geologic_history":"The v3 timeline is a single present-day abiotic envelope; causal chronology is separately derived from planetary_evolution.json state and event evidence.",
      "planet_age_vs_star_age":"planetary_evolution.json is the sole causal age-before-present history; no mandatory Earth-like eons or synthetic perturbation dates are generated."}
    world_state,manifest=_serialize_bundle(stage,cfg,physics,grid,climate,hydro,biomes,surface_map,adjacency,grid['plates'],timescale,pockets,pocket_history,budget,provenance,seeds,assumptions,viability,nudge_history)
    # Output package is atomically promoted; previous output retained as backup until validation succeeds.
    validate_world_output(stage)
    elapsed=time.perf_counter()-started; _,peak=tracemalloc.get_traced_memory(); tracemalloc.stop()
    manifest['performance']={"runtime_seconds":elapsed,"peak_traced_memory_bytes":peak,"grid_cells":cfg.grid_rows*cfg.grid_cols}
    _atomic_json(stage/"module1_manifest.json",manifest)
    _promote_staged_output(stage, out)
    return {"world_state":world_state,"manifest":manifest,"output_dir":str(out.resolve()),"runtime_seconds":elapsed,
      "biome_count":len(world_state['biomes']),"world_viability":world_state['world_viability']}


def generate_world(
    config: dict[str, Any] | WorldGenerationConfig,
    output_dir: str | Path,
    *,
    production_approval: dict[str, Any] | None = None,
    expected_commit_sha: str | None = None,
    snapshot=None,
    module0_data_dir: str | Path | None = None,
    module0_archive_path: str | Path | None = None,
    grid_override: tuple[int, int] | None = None,
    _nudge_history=None,
    _nudge_attempt: int = 0,
) -> dict[str, Any]:
    """Generate one complete planetary world behind the signed EV-02 gate."""
    return _generate_world_impl(
        config, output_dir,
        production_approval=production_approval,
        expected_commit_sha=expected_commit_sha,
        snapshot=snapshot,
        module0_data_dir=module0_data_dir,
        module0_archive_path=module0_archive_path,
        grid_override=grid_override,
        _nudge_history=_nudge_history,
        _nudge_attempt=_nudge_attempt,
    )


def _promote_staged_output(stage: str | Path, output: str | Path) -> None:
    """Promote a validated staging directory without losing the previous output."""
    stage_path, output_path = Path(stage), Path(output)
    backup = output_path.with_name(output_path.name + ".previous")
    if backup.exists():
        if output_path.exists():
            shutil.rmtree(backup)
        else:
            backup.rename(output_path)
    had_output = output_path.exists()
    if had_output:
        output_path.rename(backup)
    try:
        stage_path.rename(output_path)
    except Exception as promotion_error:
        if had_output and backup.exists():
            try:
                if output_path.exists():
                    shutil.rmtree(output_path)
                backup.rename(output_path)
            except Exception as restore_error:
                raise RuntimeError(
                    f"Output promotion failed and backup restoration also failed; "
                    f"previous output remains at {backup}"
                ) from restore_error
        if stage_path.exists():
            shutil.rmtree(stage_path, ignore_errors=True)
        raise promotion_error
    if backup.exists():
        shutil.rmtree(backup)


def validate_world_output(path: str | Path) -> dict[str,Any]:
    root=Path(path)
    required=[
      'world_state.json','biomes_summary.csv','biome_adjacency.csv','unique_pockets.csv',
      'world_geography_grid.npz','grid_manifest.json','module1_manifest.json',
      'world_geologic_timescale.csv','perturbation_events.csv','perturbation_biome_effects.csv',
      'biome_period_timeseries.csv','biome_adjacency_periods.csv','pocket_history.csv'
    ]
    missing=[name for name in required if not (root/name).is_file()]
    if missing:
        raise ValueError(f'Output package missing files: {missing}')
    package_manifest=_read_json(root/'module1_manifest.json')
    declared_files=package_manifest.get("files", [])
    declared_names=set()
    for item in declared_files:
        name=str(item.get("path", ""))
        relative=Path(name)
        if not name or relative.is_absolute() or relative.name != name or name in {".", ".."}:
            raise ValueError(f"Unsafe output artifact path in manifest: {name!r}")
        if name in declared_names:
            raise ValueError(f"Duplicate output artifact declaration: {name}")
        declared_names.add(name)
        artifact=root/name
        if not artifact.is_file():
            raise ValueError(f"Declared output artifact is missing: {name}")
        if _hash_file(artifact) != str(item.get("sha256", "")):
            raise ValueError(f"Output artifact SHA-256 mismatch: {name}")
        if artifact.stat().st_size != int(item.get("bytes", -1)):
            raise ValueError(f"Output artifact byte count mismatch: {name}")
    expected_declared=set(required)-{"module1_manifest.json"}
    if not expected_declared.issubset(declared_names):
        raise ValueError(f"Output manifest omits required artifacts: {sorted(expected_declared-declared_names)}")
    ws=_read_json(root/'world_state.json')
    if ws.get('schema_version')!='3.2' or ws.get('module0_fallback_active') is not False:
        raise ValueError('Invalid world_state schema/provenance flags')
    if ws.get('world_viability') not in ('VIABLE_LIFE','STERILE_WORLD','NUDGED_VIABLE'):
        raise ValueError('Invalid world_viability')
    ids=[b['biome_id'] for b in ws['biomes']]
    if len(ids)!=len(set(ids)) or not 12<=len(ids)<=20:
        raise ValueError('Biome count/IDs violate v3 contract')
    server_id=ws.get('seed_provenance',{}).get('server_id')
    for bid in ids:
        parts=bid.split('::')
        if len(parts)!=3 or parts[1]!=ws['world_id'] or (server_id and parts[0]!=server_id):
            raise ValueError(f'Biome ID is not server::world::legacy-suffix namespaced: {bid}')
    surface=[b for b in ws['biomes'] if b['vertical_layer']=='SURFACE']
    if not surface:
        raise ValueError('No surface biome partition')
    with (root/'biomes_summary.csv').open(encoding='utf-8',newline='') as f:
        reader=csv.DictReader(f); cols=reader.fieldnames or []; rows=list(reader)
    if cols[:len(BIOME_BASE_COLUMNS)]!=BIOME_BASE_COLUMNS:
        raise ValueError('Legacy biome CSV columns changed or reordered')
    if len(rows)!=len(ids) or {r['biome_id'] for r in rows}!=set(ids):
        raise ValueError('Biome CSV does not match world_state biome IDs')
    with (root/'biome_adjacency.csv').open(encoding='utf-8',newline='') as f:
        ar=list(csv.DictReader(f))
    if not ar:
        raise ValueError('Adjacency graph empty')
    idset=set(ids)
    for edge in ar:
        if edge['from_biome_id'] not in idset or edge['to_biome_id'] not in idset:
            raise ValueError('Dangling adjacency foreign key')
        if edge['corridor_state']=='CLOSED' and abs(float(edge['barrier_difficulty_norm'])-1)>1e-9:
            raise ValueError('CLOSED corridor must have difficulty 1.0')
        if edge['adjacency_kind']=='SHARED_BORDER' and float(edge['shared_border_km'])<=0:
            raise ValueError('Shared-border edge must have positive measured border length')
    # Each surface shared-border pair must be reciprocal and the surface graph connected.
    surface_ids={b['biome_id'] for b in surface}
    directed={(e['from_biome_id'],e['to_biome_id']) for e in ar if e['adjacency_kind']=='SHARED_BORDER'
              and e['from_biome_id'] in surface_ids and e['to_biome_id'] in surface_ids}
    for a,b in directed:
        if (b,a) not in directed:
            raise ValueError(f'Surface shared-border adjacency is not reciprocal: {a} -> {b}')
    graph={x:set() for x in surface_ids}
    for a,b in directed:
        graph[a].add(b)
    seen=set(); queue=deque([next(iter(surface_ids))])
    while queue:
        u=queue.popleft()
        if u in seen: continue
        seen.add(u); queue.extend(graph[u]-seen)
    if seen!=surface_ids:
        raise ValueError('Surface biome-adjacency graph is disconnected')

    grid_manifest=_read_json(root/'grid_manifest.json')
    if grid_manifest.get("file") != "world_geography_grid.npz":
        raise ValueError("Grid manifest references an unexpected archive")
    array_manifest=grid_manifest.get("array_manifest", {})
    if not isinstance(array_manifest, dict) or not array_manifest:
        raise ValueError("Grid array manifest is missing or empty")
    with np.load(root/'world_geography_grid.npz', allow_pickle=False) as z:
        required_arrays={
          'cell_id','lat_deg','lon_deg','cell_area_km2','elevation_m','plate_id_map','boundary_type_map',
          'biome_index_map','atmosphere_biome_index_map','subsurface_biome_index_map','solvent_mask',
          'solvent_depth_m','flow_direction_map','river_flux_map','basin_id_map','moisture_flux_map',
          'geothermal_flux_map','shadow_map','wind_shear_map','erosion_rate_map','radiation_flux_map','uv_shield_map',
          'temp_day_map','temp_night_map','pressure_map','hydrostatic_pressure_atm_map','environment_pressure_atm_map'
        }
        if required_arrays-set(z.files):
            raise ValueError(f'Grid arrays missing: {sorted(required_arrays-set(z.files))}')
        if set(array_manifest) != set(z.files):
            raise ValueError("Grid archive arrays do not match grid_manifest array declarations")
        for array_name, metadata in array_manifest.items():
            if array_name not in z.files:
                raise ValueError(f"Grid manifest references missing array: {array_name}")
            array=z[array_name]
            if list(array.shape) != list(metadata.get("shape", [])) or str(array.dtype) != str(metadata.get("dtype")):
                raise ValueError(f"Grid array shape/dtype mismatch: {array_name}")
            digest=hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()
            if digest != str(metadata.get("sha256", "")):
                raise ValueError(f"Grid array SHA-256 mismatch: {array_name}")
        shape=z['cell_id'].shape
        for name in required_arrays:
            if z[name].shape!=shape:
                raise ValueError(f'Grid array {name} shape mismatch')
        if len(set(z['cell_id'].ravel().tolist()))!=z['cell_id'].size:
            raise ValueError('Grid cell_id values are not unique')
        area=float(z['cell_area_km2'].sum()); radius=float(ws['planetary_globals']['radius_m'])
        expected=4*math.pi*(radius/1000)**2
        if abs(area-expected)/expected>1e-6:
            raise ValueError('Grid cell area does not sum to spherical area')
        labels=z['biome_index_map']
        if labels.min()<0 or np.any(labels<0):
            raise ValueError('Surface biome map has unassigned cells')
        expected_labels=set(range(len(surface)))
        if set(np.unique(labels).astype(int))!=expected_labels:
            raise ValueError('Surface grid index map does not represent every surface biome')
        # Flood-fill each biome label across four-neighbour spherical cell edges.
        nr,nc=labels.shape
        for label in expected_labels:
            cells=np.argwhere(labels==label)
            if len(cells)==0:
                raise ValueError(f'Surface biome grid label {label} has no cells')
            start_cell=tuple(map(int,cells[0])); visited={start_cell}; q=deque([start_cell])
            while q:
                i,j=q.popleft()
                for ni,nj in ((i-1,j),(i+1,j),(i,(j-1)%nc),(i,(j+1)%nc)):
                    if ni<0 or ni>=nr or (ni,nj) in visited or int(labels[ni,nj])!=label:
                        continue
                    visited.add((ni,nj)); q.append((ni,nj))
            if len(visited)!=len(cells):
                raise ValueError(f'Surface biome grid label {label} is not one connected region')

    with (root/'world_geologic_timescale.csv').open(encoding='utf-8',newline='') as f:
        time_rows=list(csv.DictReader(f))
    eons=[r for r in time_rows if r['level']=='EON']; eras=[r for r in time_rows if r['level']=='ERA']; periods=[r for r in time_rows if r['level']=='PERIOD']
    if len(eons) not in (1,3,4):
        raise ValueError('Geologic Eon count must be 1 age-limited interval or 3-4 legacy intervals')
    by_id={r['node_id']:r for r in time_rows}
    timeline_role=ws.get('timescale_summary',{}).get('legacy_structural_timeline_role')
    planet_age=float(ws['planetary_globals'].get('planet_age_myr',
                         ws['planetary_globals']['host_star_age_myr']))
    if timeline_role == 'single_present_day_abiotic_envelope_not_a_causal_chronology':
        # The current compatibility timeline is deliberately one age-spanning
        # abiotic envelope, not the old bounded Eon/Era/Period chronology.
        if (len(eons),len(eras),len(periods)) != (1,1,1) or len(time_rows) != 3:
            raise ValueError('Present-day abiotic envelope must contain exactly one Eon, Era and Period')
        eon,era,period=eons[0],eras[0],periods[0]
        if era['parent_id'] != eon['node_id'] or period['parent_id'] != era['node_id']:
            raise ValueError('Present-day abiotic envelope hierarchy is invalid')
        if ws.get('timescale_summary',{}).get('current_period_id') != period['node_id']:
            raise ValueError('Present-day abiotic envelope current period does not match the state summary')
        for row in (eon,era,period):
            if (
                abs(float(row['start_myr_bp'])-planet_age)>1e-6
                or abs(float(row['end_myr_bp']))>1e-6
                or abs(float(row['duration_myr'])-planet_age)>1e-6
            ):
                raise ValueError('Present-day abiotic envelope does not span the configured planetary age')
            if str(row['biotic_allowed']).lower() != 'false' or str(row['biotic_realized']).lower() != 'false':
                raise ValueError('Present-day abiotic envelope must not assert biotic permission or realization')
        if str(eon['is_current']).lower() == 'true' or str(era['is_current']).lower() == 'true' or str(period['is_current']).lower() != 'true':
            raise ValueError('Present-day abiotic envelope current-node flags are invalid')
    else:
        # Preserve validation for legacy multi-Eon products while applying its
        # bounded slot durations only to that legacy representation.
        for er in eras:
            if not 80-1e-6<=float(er['duration_myr'])<=700+1e-6:
                raise ValueError('Era duration out of live spec')
            children=[r for r in periods if r['parent_id']==er['node_id']]
            if not children or abs(sum(float(x['duration_myr']) for x in children)-float(er['duration_myr']))>1e-5:
                raise ValueError(f'Period durations do not sum to Era {er["node_id"]}')
        for pr in periods:
            if not 20-1e-6<=float(pr['duration_myr'])<=300+1e-6:
                raise ValueError('Period duration out of live spec')
        for eon in eons:
            children=[r for r in eras if r['parent_id']==eon['node_id']]
            if children and abs(sum(float(x['duration_myr']) for x in children)-float(eon['duration_myr']))>1e-5:
                raise ValueError(f'Era durations do not sum to Eon {eon["node_id"]}')
    total=sum(float(r['duration_myr']) for r in eons)
    if total>planet_age+1e-6:
        raise ValueError('Geologic timeline exceeds planet age')
    sterile=ws['world_viability']=='STERILE_WORLD'
    if sterile and any(r['biotic_realized'].lower()=='true' for r in time_rows):
        raise ValueError('Sterile world contains biotic_realized=true')
    for biome in ws['biomes']:
        if biome['primary_stratum'] not in VALID_STRATA or 'all' in biome.get('physical_strata',[]):
            raise ValueError('Invalid physical stratum vocabulary')
        profile=biome.get('env_profile')
        if not isinstance(profile,dict) or set(profile)!={'temp_swing_K','pressure_atm','radiation_flux','hazard_index','solvent_volatility','realm_bleed','medium_state'}:
            raise ValueError('Biome env_profile does not match the exact seven-key contract')
        if profile['medium_state'] not in REALM_LEVELS:
            raise ValueError('env_profile medium_state not in 0B Realm vocabulary')
        for key in ('radiation_flux','hazard_index','solvent_volatility','realm_bleed'):
            if not 0<=float(profile[key])<=1:
                raise ValueError(f'env_profile {key} outside normalized [0,1] range')
        realms={p.get('realm_level') for p in biome.get('common_exotic_pools',[])}
        if realms!=set(REALM_LEVELS):
            raise ValueError(f'Biome {biome["biome_id"]} does not expose all six Realm pool layers')
    with (root/'unique_pockets.csv').open(encoding='utf-8',newline='') as f:
        pocket_rows=list(csv.DictReader(f))
    pocket_ids=[p['pocket_id'] for p in pocket_rows]
    if len(pocket_ids)!=len(set(pocket_ids)):
        raise ValueError('Duplicate pocket_id values')
    if any(len(p['pocket_id'].split('::'))!=3 or p['pocket_id'].split('::')[1]!=ws['world_id'] for p in pocket_rows):
        raise ValueError('Pocket IDs must use server::world:: suffix namespacing')
    pockets_tuples=[(p['realm_level_hint'],round(float(p['local_temp_K']),1),round(float(p['local_pressure_atm']),4),p['trace_elements_pipe'],round(float(p['harmonic_freq_hz']),6)) for p in pocket_rows]
    if len(pockets_tuples)!=len(set(pockets_tuples)):
        raise ValueError('Two pockets share the rounded reconstruction identity tuple')

    current_id=ws.get('timescale_summary',{}).get('current_period_id')
    if not current_id:
        raise ValueError('No CURRENT_PERIOD identifier in timescale summary')
    with (root/'biome_period_timeseries.csv').open(encoding='utf-8',newline='') as f:
        period_rows=list(csv.DictReader(f))
    current_biomes=[r for r in period_rows if r['timeslice_id']==current_id]
    if len(current_biomes)!=len(rows):
        raise ValueError('CURRENT_PERIOD biome rows do not cover every biome')
    legacy_by_id={r['biome_id']:r for r in rows}
    for current in current_biomes:
        base=legacy_by_id[current['biome_id']]
        for field in ('temp_day_peak_K','temp_night_min_K','local_pressure_atm','solvent_id','medium_state'):
            left=str(current[field]); right=str(base[field])
            if field in ('temp_day_peak_K','temp_night_min_K','local_pressure_atm'):
                if abs(float(left)-float(right))>1e-6:
                    raise ValueError(f'CURRENT_PERIOD {field} differs from biomes_summary for {current["biome_id"]}')
            elif left!=right:
                raise ValueError(f'CURRENT_PERIOD {field} differs from biomes_summary for {current["biome_id"]}')
        if json.loads(current['active_perturbation_ids_json']):
            raise ValueError('CURRENT_PERIOD must be an unperturbed present-day baseline')
    with (root/'biome_adjacency_periods.csv').open(encoding='utf-8',newline='') as f:
        adjacency_periods=list(csv.DictReader(f))
    current_edges=[r for r in adjacency_periods if r['timeslice_id']==current_id]
    if len(current_edges)!=len(ar):
        raise ValueError('CURRENT_PERIOD adjacency rows do not match current adjacency graph')
    base_edges={(r['from_biome_id'],r['to_biome_id']):r for r in ar}
    for current in current_edges:
        base=base_edges.get((current['from_biome_id'],current['to_biome_id']))
        if base is None or current['corridor_state']!=base['corridor_state'] or abs(float(current['barrier_difficulty_norm'])-float(base['barrier_difficulty_norm']))>1e-6:
            raise ValueError('CURRENT_PERIOD adjacency differs from biome_adjacency.csv')

    return {
      'valid':True,'biome_count':len(ids),'surface_biome_count':len(surface),'adjacency_rows':len(ar),
      'eons':len(eons),'eras':len(eras),'periods':len(periods),'grid_area_km2':area,
      'pocket_count':len(pocket_rows),'current_period_id':current_id
    }

def generate_many(
    configs: Iterable[dict[str,Any]],
    output_root: str | Path,
    *,
    module0_data_dir: str | Path,
    module0_archive_path: str | Path | None = None,
    grid_override: tuple[int,int] | None = None,
    production_approval: dict[str, Any] | None = None,
    expected_commit_sha: str | None = None,
) -> list[dict[str,Any]]:
    """Generate multiple complete worlds only with exact signed EV-02 approval."""
    from genosx_core.executor import verify_production_readiness_approval
    from module0_registry import Module0Registry

    verify_production_readiness_approval(
        production_approval, expected_commit_sha
    )
    snapshot = Module0Registry.require_live_snapshot(module0_data_dir)
    results = []
    root = resolve_external_artifact_path(
        output_root, Path(__file__).resolve().parents[4]
    )
    root.mkdir(parents=True, exist_ok=True)
    # The approval is verified before output creation; the internal kernel is
    # called only after this boundary so no world can bypass the public gate.
    for raw in configs:
        cfg = WorldGenerationConfig.from_dict(
            raw,
            {"grid_rows": grid_override[0], "grid_cols": grid_override[1]}
            if grid_override else None,
        )
        results.append(_generate_world_impl(
            cfg, root / cfg.world_id,
            production_approval=production_approval,
            expected_commit_sha=expected_commit_sha,
            snapshot=snapshot,
            module0_data_dir=module0_data_dir,
            module0_archive_path=module0_archive_path,
        ))
    return results


__all__ = ["WorldGenerationConfig", "generate_world", "generate_many", "validate_world_output"]