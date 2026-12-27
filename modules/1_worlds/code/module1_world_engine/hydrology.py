"""Domain subsystem extracted without changing the validated v3.0 algorithms."""
from __future__ import annotations
from ._shared import *

def _hydrology(cfg, physics, grid, climate, snapshot, streams):
    nlat,nlon=grid['elevation_m'].shape; elems=snapshot.s0a.elements
    abund=cfg.raw.get('planet',{}).get('element_abundances',{})
    solvents=[e for e in elems.values() if 'SOLVENT_CANDIDATE' in (set(e.role_flags.split('|')) if isinstance(e.role_flags,str) else set(e.role_flags)) and _f(abund.get(e.id),0)>.01]
    tmean=(climate['temp_day_map']+climate['temp_night_map'])/2
    # Retain the atmospheric/surface pressure field so the selected solvent can
    # add a hydrostatic column exactly once after its phase-stable depth is known.
    surface_pressure_map=climate['pressure_map'].copy()
    chosen=None; phase_map=np.zeros((nlat,nlon),dtype=np.uint8)
    sea_level=None; best_score=-1.0
    preferred_solvent_id = str(cfg.raw.get("preferred_solvent_id") or "")
    for el in sorted(solvents,key=lambda e:e.id):
      # Inventory maps to a bounded reservoir coverage prior; phase stability
      # and abundance jointly decide which solvent dominates surface hydrology.
      inventory=float(_f(abund.get(el.id),0)); provisional_coverage=float(np.clip(.15+1.12*inventory**0.8,.02,.95))
      provisional_level=float(np.quantile(grid['elevation_m'],1-provisional_coverage))
      provisional_depth=np.maximum(0,provisional_level-grid['elevation_m'])
      rho=max(0.01,float(el.density_g_cm3))*1000.0
      pressure_column=climate['pressure_map']+rho*(physics['gravity_g']*9.80665)*provisional_depth/101325.0
      # Local phase windows use hydrostatic rather than atmospheric-only pressure under liquid.
      eff_phase=np.vectorize(lambda t,p: __import__('module0_registry').determine_matter_state(el,float(t),float(p)) in ('LIQUID','SUPERCRITICAL'))(tmean,pressure_column)
      eff_phase = eff_phase & (provisional_depth > 1.0)
      coverage=float(eff_phase.mean()); score=coverage*inventory
      # A requested solvent is only preferred when the live Module 0 phase
      # model confirms it is physically stable; it is never injected.
      if el.id == preferred_solvent_id:
        score *= 1.5
      if coverage>.001 and score>best_score:
        chosen=el; phase_map=eff_phase.astype(np.uint8); sea_level=provisional_level; best_score=score
    mask=phase_map.astype(bool)
    sea=np.zeros_like(mask,dtype=np.float32); depth=np.zeros_like(mask,dtype=np.float32)
    flow=np.full((nlat,nlon),-1,dtype=np.int32); river=np.zeros((nlat,nlon),dtype=np.float32)
    basin=np.full((nlat,nlon),-1,dtype=np.int16); basins=[]
    if chosen is not None:
      inventory=float(_f(abund.get(chosen.id),0))
      # Volatile abundance is a normalized inventory proxy; sea_level was derived above.
      depth=np.maximum(0,sea_level-grid['elevation_m']).astype(np.float32)
      # A cell is covered only when liquid phase is stable AND the selected
      # solvent inventory produces a positive surface column at that cell.
      mask = mask & (depth > 1.0)
      sea=mask.astype(np.uint8)
      depth*=mask
      rho=max(0.01,float(chosen.density_g_cm3))*1000.0
      climate['hydrostatic_pressure_atm_map']=(rho*(physics['gravity_g']*9.80665)*depth/101325.0).astype(np.float32)
      climate['environment_pressure_atm_map']=(surface_pressure_map+climate['hydrostatic_pressure_atm_map']).astype(np.float32)
      climate['pressure_map']=surface_pressure_map
      # Closed-sphere priority flood: low-elevation outlets are explicit endorheic basins.
      rng=np.random.default_rng(streams['hydrology']); outlet_count=min(6,max(2,int(round(math.sqrt(nlat*nlon)/30))))
      candidates=np.argsort(grid['elevation_m'].ravel())[:max(outlet_count*12,outlet_count)]
      outlets=[]
      for k in range(outlet_count):
        cand=int(candidates[min(len(candidates)-1,k*max(1,len(candidates)//outlet_count)+int(rng.integers(0,max(1,len(candidates)//outlet_count))))])
        outlets.append((cand//nlon,cand%nlon))
      seen=np.zeros((nlat,nlon),bool); parent=np.full((nlat,nlon),-1,dtype=np.int32); filled=np.full((nlat,nlon),np.inf)
      heap=[]
      for oid,(oi,oj) in enumerate(outlets):
        seen[oi,oj]=True; filled[oi,oj]=grid['elevation_m'][oi,oj]; basin[oi,oj]=oid
        heapq.heappush(heap,(filled[oi,oj],oi,oj,oid))
      while heap:
        h,i,j,oid=heapq.heappop(heap)
        for ni,nj in _cell_neighbors(i,j,nlat,nlon):
          if seen[ni,nj]: continue
          seen[ni,nj]=True; filled[ni,nj]=max(float(grid['elevation_m'][ni,nj]),h+0.01)
          parent[ni,nj]=i*nlon+j; basin[ni,nj]=oid
          heapq.heappush(heap,(filled[ni,nj],ni,nj,oid))
      # Flow is directed to the parent tree; accumulation is processed from high filled surface to outlet.
      cell_acc=np.ones((nlat,nlon),dtype=np.float64)
      order=np.argsort(filled.ravel())[::-1]
      for flat in order:
        i,j=divmod(int(flat),nlon); par=int(parent[i,j])
        if par>=0:
          flow[i,j]=par; pi,pj=divmod(par,nlon); cell_acc[pi,pj]+=cell_acc[i,j]
      area=grid['cell_area_km2']; flux=cell_acc*area
      river=np.log1p(flux).astype(np.float32)
      for oid,(oi,oj) in enumerate(outlets):
        bm=(basin==oid)&mask
        if not bm.any(): continue
        ar=float(area[bm].sum()); mean_depth=float(np.average(depth[bm],weights=area[bm])) if ar else 0
        vol=float(np.sum(depth[bm]*area[bm])/1e6)
        basins.append({"basin_id":f"{cfg.world_id}_basin_{oid+1:02d}","solvent_id":chosen.id,
            "basin_type":"ENDOHEIC_SOLVENT_BASIN" if not np.any(bm & (grid['elevation_m']>=sea_level)) else "OPEN_DRAINAGE",
            "area_km2":ar,"volume_km3":vol,"mean_depth_m":mean_depth,"outlet_cell_id":oi*nlon+oj,"drainage_class":"CLOSED_SPHERICAL_CATCHMENT"})
    if 'environment_pressure_atm_map' not in climate:
      climate['hydrostatic_pressure_atm_map']=np.zeros_like(climate['pressure_map'],dtype=np.float32)
      climate['environment_pressure_atm_map']=np.asarray(climate['pressure_map'],dtype=np.float32).copy()
    return {"solvent_id":chosen.id if chosen else "", "solvent_mask":sea.astype(np.uint8),
        "solvent_coverage_fraction":float(np.mean(sea)), "solvent_depth_m":depth,
        "flow_direction_map":flow,"river_flux_map":river,"basin_id_map":basin,"basins":basins,
        "sea_level_m":sea_level if chosen else None,"inventory_abundance":float(_f(abund.get(chosen.id),0)) if chosen else 0.0}

__all__ = [name for name in globals() if name.startswith("_") and not name.startswith("__")]