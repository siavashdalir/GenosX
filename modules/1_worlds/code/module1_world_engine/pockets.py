"""Domain subsystem extracted without changing the validated v3.0 algorithms."""
from __future__ import annotations
from ._shared import *

def _pockets(cfg, biomes, snapshot, timescale, streams, grid, surface_map, physics, solvent_id):
    """Select distinct, phase-stable solvent cells with measurable environmental shielding."""
    rng=np.random.default_rng(streams['pockets'])
    viable=bool(timescale['abiotic_to_biotic_gate'])
    default_budget=360 if viable else 36
    explicit=cfg.raw.get('pocket_budget')
    quota=int(explicit) if explicit is not None else default_budget
    if quota < 36:
        raise ValueError(f"pocket_budget must be at least 36 under the v3 contract; got {quota}")
    if quota > 50000:
        raise ValueError("pocket_budget may not exceed 50000")

    candidates=[]
    el=snapshot.s0a.elements.get(solvent_id) if solvent_id else None
    if el is not None:
        nr,nc=surface_map.shape
        flat_mask=np.asarray(grid['solvent_mask'],dtype=bool).ravel()
        flat_map=surface_map.ravel()
        depth_map=np.asarray(grid['solvent_depth_m']).ravel()
        elev_map=np.asarray(grid['elevation_m']).ravel()
        pressure_map=np.asarray(grid.get('environment_pressure_atm_map',grid['pressure_map'])).ravel()
        day_map=np.asarray(grid['temp_day_map']).ravel()
        night_map=np.asarray(grid['temp_night_map']).ravel()
        uv_map=np.asarray(grid['uv_shield_map']).ravel()
        rad_map=np.asarray(grid['radiation_flux_map']).ravel()
        geo_map=np.asarray(grid['geothermal_flux_map']).ravel()
        biome_by_surface_index={i:b for i,b in enumerate(biomes) if b['vertical_layer']=="SURFACE"}
        tie_order=rng.permutation(len(flat_mask)); tie_rank=np.empty(len(flat_mask),dtype=np.int32); tie_rank[tie_order]=np.arange(len(flat_mask))
        for cell in np.flatnonzero(flat_mask):
            surface_idx=int(flat_map[cell]); bi=biome_by_surface_index.get(surface_idx)
            if bi is None: continue
            temp=float((day_map[cell]+night_map[cell])/2); pressure=float(max(1e-8,pressure_map[cell]))
            phase=__import__('module0_registry').determine_matter_state(el,temp,pressure)
            if phase not in ("LIQUID","SUPERCRITICAL"): continue
            depth=float(max(0,depth_map[cell])); elevation=float(elev_map[cell]); uv=float(np.clip(uv_map[cell],0,1))
            radiation=float(max(0,rad_map[cell])); geothermal=float(max(0,geo_map[cell]))
            # Independent shielding routes: liquid column, lithic relief, UV attenuation,
            # magnetosphere and hydrostatic pressure. No unshielded cell is promoted by quota.
            liquid_buffer=float(np.clip(depth/4500.0,0,1))
            lithic_buffer=float(np.clip(max(0,-elevation)/7000.0,0,1))
            magnetic_buffer=float(np.clip(physics['magnetosphere_strength']/2.5,0,1))
            pressure_buffer=float(np.clip(math.log1p(pressure)/math.log1p(100.0),0,1))
            shield=float(np.clip(.27*liquid_buffer+.18*lithic_buffer+.23*uv+.17*magnetic_buffer+.10*pressure_buffer+.05*np.clip(geothermal,0,1),0,1))
            if shield < .34: continue
            state=__import__('module0_registry').resolve_element_state_primitive(snapshot.s0b,el,phase)
            trace=[k for k,v in bi['local_abundances'].items() if v>.03 and k!=solvent_id]
            trace.sort(key=lambda k:(-bi['local_abundances'][k],k))
            trace_pipe="|".join(trace[:10])
            if phase=="SUPERCRITICAL": realm="SUPERCRITICAL"
            elif radiation>.65 and physics['magnetosphere_strength']>.35 and uv<.45: realm="PLASMA"
            elif lithic_buffer>.45 and geothermal>.45: realm="SOLID"
            elif geothermal>.5 and len(trace)>=3: realm="COMPOUND"
            elif pressure<.02: realm="AIR"
            else: realm="LIQUID"
            if depth>2500 or lithic_buffer>.45: refuge="deep_trench" if depth>2500 else "subsurface"
            elif uv>.65: refuge="ocean"
            elif geothermal>.5: refuge="vent"
            else: refuge="shallow_subsurface"
            base_freq=float(bi['cycle_driver']['cycle_frequency_hz_norm'])
            # Cavity geometry and the local cycle driver set a real-valued, per-cell frequency.
            cavity_scale=1.0+min(depth,10000)/10000+min(abs(elevation),10000)/20000
            freq=float(np.clip(1.0+base_freq*12000*cavity_scale+rng.uniform(.0001,.9999),1.0,50000.0))
            candidates.append({"cell":int(cell),"biome":bi,"phase":phase,"state":state,"temp":temp,"pressure":pressure,
                "radiation":radiation,"depth":depth,"elevation":elevation,"uv":uv,"geothermal":geothermal,
                "shield":shield,"realm":realm,"refuge":refuge,"trace":trace_pipe,"frequency":freq,
                "surface_index":surface_idx,"tie_rank":int(tie_rank[cell])})
        candidates.sort(key=lambda x:(-x['shield'],-x['depth'],-x['geothermal'],x['tie_rank'],x['cell']))

    rows=[]; hist=[]; used_tuples=set(); current=next((x['node'] for x in reversed(timescale['slices']) if x['node']['level']=="PERIOD" and x['node']['is_current']),None)
    current_index=next((i for i,x in enumerate(timescale['slices']) if current and x['node']['node_id']==current['node_id']),-1)
    nr,nc=surface_map.shape
    for cand in candidates[:quota]:
        cell=cand['cell']; bi=cand['biome']; i,j=divmod(cell,nc)
        freq=cand['frequency']; realm=cand['realm']
        identity=(realm,round(cand['temp'],1),round(cand['pressure'],4),cand['trace'],round(freq,6))
        while identity in used_tuples:
            freq=min(50000.0,freq+0.001)
            identity=(realm,round(cand['temp'],1),round(cand['pressure'],4),cand['trace'],round(freq,6))
        used_tuples.add(identity)
        pocket_id=f"{cfg.server_id}::{cfg.world_id}::{cfg.world_id}_pocket_{len(rows)+1:04d}"
        if cand['refuge'] in ("deep_trench","ocean"): stratum="abyssal" if cand['depth']>2500 else "ocean"
        elif cand['refuge']=="vent": stratum="vent"
        elif cand['refuge']=="subsurface": stratum="subsurface"
        else: stratum="shallow_subsurface"
        rows.append({"world_id":cfg.world_id,"pocket_id":pocket_id,"biome_id":bi['biome_id'],"realm_level_hint":realm,
            "local_temp_K":cand['temp'],"local_pressure_atm":cand['pressure'],"em_flux":float(np.clip(cand['radiation']*.2+physics['magnetosphere_strength']*.15,0,1)),
            "trace_elements_pipe":cand['trace'],"habitat_geometry_hint":f"{cand['refuge'].upper()}_SHIELDED_SOLVENT_CAVITY",
            "isolation_shield_score":cand['shield'],"lat_deg":float(grid['lat_deg'][i,j]),"lon_deg":float(grid['lon_deg'][i,j]),
            "elevation_m":cand['elevation'],"grid_cell_id":cell,"physical_stratum":stratum,"refugia_type":cand['refuge'],
            "solvent_id":solvent_id,"state_primitive_id":cand['state'].id,"harmonic_freq_hz":freq,
            "formed_period_id":current['node_id'] if current else "","formed_period_index":current_index,
            "stability_status":"STABLE_CANDIDATE" if cand['shield']>=.65 else "CONDITIONALLY_STABLE"})
        hist.append({"world_id":cfg.world_id,"pocket_id":pocket_id,"history_event":"FORMED_FROM_CURRENT_ENVIRONMENT",
            "timeslice_id":current['node_id'] if current else "","cause_event_id":""})
    shortfall=max(0,quota-len(rows))
    reason="No viable solvent inventory" if not solvent_id else ("No cells met phase and shielding constraints" if not candidates else ("Fewer physical candidate cells than requested budget" if shortfall else ""))
    return rows,hist,{"requested":quota,"created":len(rows),"shortfall":shortfall,"candidate_cells":len(candidates),
        "selected_solvent_id":solvent_id or "","default_budget_used":explicit is None,"shortfall_reason":reason,
        "legacy_unique_quota_ignored":cfg.raw.get('unique_quota') if explicit is None and 'unique_quota' in cfg.raw else None}

__all__ = [name for name in globals() if name.startswith("_") and not name.startswith("__")]