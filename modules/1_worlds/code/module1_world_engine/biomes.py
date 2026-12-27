"""Domain subsystem extracted without changing the validated v3.0 algorithms."""
from __future__ import annotations
from ._shared import *
from .geochemistry import _local_abundances

def _pick_biome_seeds(grid, count:int, rng):
    xyz=grid['xyz'].reshape(-1,3); n=len(xyz); first=int(rng.integers(n)); chosen=[first]
    min_d=1-xyz@xyz[first]
    for _ in range(1,count):
      idx=int(np.argmax(min_d)); chosen.append(idx); min_d=np.minimum(min_d,1-xyz@xyz[idx])
    return chosen

def _connected_partition(grid, count:int, rng, feature_maps: list[np.ndarray]):
    nr,nc=grid['elevation_m'].shape; n=nr*nc
    seeds=_pick_biome_seeds(grid,count,rng)
    # Multi-source Dijkstra. A cell inherits only through a same-label predecessor, guaranteeing connected regions.
    cost=np.full(n,np.inf,dtype=np.float64); labels=np.full(n,-1,dtype=np.int16); heap=[]
    flat_feats=[x.ravel() for x in feature_maps]
    for label,idx in enumerate(seeds): cost[idx]=0; labels[idx]=label; heapq.heappush(heap,(0.0,label,idx))
    while heap:
      d,label,idx=heapq.heappop(heap)
      if labels[idx]!=label or d>cost[idx]+1e-12: continue
      i,j=divmod(idx,nc)
      for ni,nj in _cell_neighbors(i,j,nr,nc):
        nidx=ni*nc+nj
        if labels[nidx]>=0: continue
        diff=sum(abs(float(f[idx])-float(f[nidx])) for f in flat_feats)
        nd=d+1.0+0.12*diff
        cost[nidx]=nd; labels[nidx]=label; heapq.heappush(heap,(nd,label,nidx))
    if np.any(labels<0): raise RuntimeError("Biome partition left unassigned cells")
    return labels.reshape(nr,nc), seeds

def _archetype(elev, depth, lat):
    if depth>3000 or elev < -5000: return "DEEP_TRENCH_BASIN"
    if elev>7000: return "ALPINE_PEAK"
    if elev>3800: return "MOUNTAIN_RIDGE"
    if depth>0 or abs(elev)<500: return "LOWLAND_COAST"
    if elev>1200: return "MID_PLATEAU"
    return "LOWLAND_COAST" if abs(lat)<25 else "MID_PLATEAU"

def _day_length(lat, tilt, rotation):
    # Representative solstice hemisphere; clamp to finite polar-day/polar-night values.
    decl=math.radians(min(45,max(0,tilt))); phi=math.radians(max(-89.9,min(89.9,lat)))
    c=-math.tan(phi)*math.tan(decl); h=math.pi if c<=-1 else (0 if c>=1 else math.acos(c))
    frac=h/math.pi; return max(.01,rotation*frac),max(.01,rotation*(1-frac))

def _build_biomes(cfg, physics, grid, climate, hydro, snapshot, streams):
    n_total=cfg.biome_target_count
    # Surface regions partition the globe; supported atmospheric and subsurface overlays use remaining slots.
    atmosphere_ok=physics['base_surface_pressure_atm']>=0.02
    overlays=(2 if atmosphere_ok else 0)+2
    n_surface=max(10,n_total-overlays)
    if n_surface>18: n_surface=18
    rng=np.random.default_rng(streams['biomes'])
    norm_elev=(grid['elevation_m']-np.mean(grid['elevation_m']))/(np.std(grid['elevation_m'])+1)
    norm_temp=((climate['temp_day_map']+climate['temp_night_map'])/2); norm_temp=(norm_temp-np.mean(norm_temp))/(np.std(norm_temp)+1)
    feature=[norm_elev,norm_temp,grid['solvent_mask'].astype(float),grid['boundary_type_map'].astype(float)]
    surface_map,seeds=_connected_partition(grid,n_surface,rng,feature)
    nr,nc=surface_map.shape; area=grid['cell_area_km2']; cell_ids=np.arange(nr*nc).reshape(nr,nc)
    biome_defs=[]; all_regions=[]
    for idx in range(n_surface):
      mask=surface_map==idx; ids=np.where(mask.ravel())[0]; weights=area[mask]; total_area=float(weights.sum())
      lat=float(np.average(grid['lat_deg'][mask],weights=weights)); lon_vec=grid['lon_deg'][mask];
      # Member medoid: nearest actual member cell to weighted spherical centroid.
      xyz=grid['xyz'][mask]; centroid=np.average(xyz,axis=0,weights=weights); centroid/=max(1e-12,np.linalg.norm(centroid)); medoid_local=int(np.argmax(xyz@centroid)); flat=int(ids[medoid_local]); mi,mj=divmod(flat,nc)
      elevs=grid['elevation_m'][mask]; elev=float(grid['elevation_m'][mi,mj]); depth=float(np.average(hydro['solvent_depth_m'][mask],weights=weights)) if total_area else 0
      day=float(np.average(climate['temp_day_map'][mask],weights=weights)); night=float(np.average(climate['temp_night_map'][mask],weights=weights)); swing=max(0,day-night)
      pressure=float(np.average(climate.get('environment_pressure_atm_map',climate['pressure_map'])[mask],weights=weights)); shadow=float(np.average(climate['shadow_map'][mask],weights=weights)); uvsh=float(np.average(climate['uv_shield_map'][mask],weights=weights))
      solvent_id=hydro['solvent_id'] if np.mean(hydro['solvent_mask'][mask])>.01 else ""
      elev_mean=float(np.average(elevs,weights=weights)); arche=_archetype(elev_mean,depth,lat)
      primary="deep_trench" if arche=="DEEP_TRENCH_BASIN" else ("alpine_ridge" if arche in ("MOUNTAIN_RIDGE","ALPINE_PEAK") else ("coastal" if np.mean(hydro['solvent_mask'][mask])>.05 else ("lithic" if elev_mean>500 else "surface")))
      if depth>1500 and solvent_id: primary="abyssal"
      strata=[primary]
      if primary!="surface": strata.append("surface")
      if solvent_id and primary in ("abyssal","deep_trench"): strata.append("ocean")
      if "vent" not in strata and float(np.mean(grid['geothermal_flux_map'][mask]))>.75: strata.append("vent")
      stratum="".join([]) if False else primary
      bid=f"{cfg.server_id}::{cfg.world_id}::{cfg.world_id}_b{idx+1:02d}_{arche.lower()}"
      abundance,setting=_local_abundances(cfg,snapshot,{**grid,**climate,**hydro},mask)
      biome_defs.append({"biome_id":bid,"relief_archetype":arche,"vertical_layer":"SURFACE","primary_stratum":primary,"physical_strata":sorted(set(strata)),
        "area_km2":total_area,"mask":mask,"medoid_cell":flat,"lat_deg":float(grid['lat_deg'][mi,mj]),"lon_deg":float(grid['lon_deg'][mi,mj]),
        "elevation_m":elev,"elevation_min_m":float(elevs.min()),"elevation_max_m":float(elevs.max()),"temp_day_peak_K":day,"temp_night_min_K":night,
        "temp_mean_K":(day+night)/2,"temp_swing_K":swing,"temp_seasonal_swing_K":float((physics['axial_tilt_deg']/23.4)*(12+18*abs(lat)/90)*(1-.4*np.mean(climate['pressure_map'][mask]/(climate['pressure_map'][mask]+.35)))),"local_pressure_atm":pressure,"day_length_hours":(max(.01,physics['solar_cycle_hours']/2) if physics.get('tidally_locked',False) else _day_length(float(grid['lat_deg'][mi,mj]),physics['axial_tilt_deg'],physics['rotation_hours'])[0]),
        "night_length_hours":(max(.01,physics['solar_cycle_hours']/2) if physics.get('tidally_locked',False) else _day_length(float(grid['lat_deg'][mi,mj]),physics['axial_tilt_deg'],physics['rotation_hours'])[1]),"mountain_shadow_factor":shadow,
        "uv_shielding_factor":uvsh,"cloud_condensation_index":float(np.mean(climate['moisture_flux_map'][mask])),"solvent_id":solvent_id,
        "solvent_depth_ratio":float(np.clip(depth/5000,0,1)),"radiation_flux":float(np.average(climate['radiation_flux_map'][mask],weights=weights)),
        "wind_shear":float(np.average(climate['wind_shear_map'][mask],weights=weights)),"geothermal_flux":float(np.average(grid['geothermal_flux_map'][mask],weights=weights)),
        "local_abundances":abundance,"geochemical_setting":setting,"solvent_volatility":float(np.clip(1/(1+pressure),0,1)) if solvent_id else 0.0,
        "hazard_index":0.0,"realm_bleed":0.0,"viability_ranked_backbones":[],"solvent_pools":[],"common_exotic_pools":[],"chemical_viability_precheck":{},"terrain_physics":{},"cycle_driver":{},"env_profile":{}})
    # Overlay partitions operate on full spherical footprints; vertical links are explicit overlap records.
    if atmosphere_ok:
      overlay_map,_=_connected_partition(grid,2,np.random.default_rng(streams['biomes']+31),[norm_temp,climate['radiation_flux_map']])
      for k in range(2):
        mask=overlay_map==k; weights=area[mask]; region_area=float(weights.sum()); lat=float(np.average(grid['lat_deg'][mask],weights=weights));
        tday=float(np.average(climate['temp_day_map'][mask],weights=weights)); tn=float(np.average(climate['temp_night_map'][mask],weights=weights)); pr=float(np.average(climate['pressure_map'][mask],weights=weights))
        bid=f"{cfg.server_id}::{cfg.world_id}::{cfg.world_id}_b{len(biome_defs)+1:02d}_atmospheric_canopy"
        abundance,_=_local_abundances(cfg,snapshot,{**grid,**climate,**hydro},mask,"ATMOSPHERIC")
        biome_defs.append({"biome_id":bid,"relief_archetype":"UPPER_ATM_CANOPY","vertical_layer":"ATMOSPHERIC","primary_stratum":"atmosphere","physical_strata":["atmosphere"],
          "area_km2":region_area,"mask":mask,"medoid_cell":int(np.where(mask.ravel())[0][len(np.where(mask.ravel())[0])//2]),"lat_deg":lat,"lon_deg":0.0,
          "elevation_m":float(np.average(grid['elevation_m'][mask],weights=weights)+max(2000,climate['scale_height_m'])),"elevation_min_m":float(np.min(grid['elevation_m'][mask])+2000),
          "elevation_max_m":float(np.max(grid['elevation_m'][mask])+max(2000,climate['scale_height_m'])),"temp_day_peak_K":tday,"temp_night_min_K":tn,"temp_mean_K":(tday+tn)/2,
          "temp_swing_K":max(0,tday-tn),"temp_seasonal_swing_K":0.0,"local_pressure_atm":pr,"day_length_hours":(physics['solar_cycle_hours']/2 if physics.get('tidally_locked',False) else physics['rotation_hours']/2),"night_length_hours":(physics['solar_cycle_hours']/2 if physics.get('tidally_locked',False) else physics['rotation_hours']/2),
          "mountain_shadow_factor":0.0,"uv_shielding_factor":float(np.mean(climate['uv_shield_map'][mask])),"cloud_condensation_index":float(np.mean(climate['moisture_flux_map'][mask])),
          "solvent_id":"","solvent_depth_ratio":0.0,"radiation_flux":float(np.mean(climate['radiation_flux_map'][mask])),"wind_shear":float(np.mean(climate['wind_shear_map'][mask])),
          "geothermal_flux":0.0,"local_abundances":abundance,"geochemical_setting":"ATMOSPHERIC","solvent_volatility":0.0,"hazard_index":0.0,"realm_bleed":0.0,
          "viability_ranked_backbones":[],"solvent_pools":[],"common_exotic_pools":[],"chemical_viability_precheck":{},"terrain_physics":{},"cycle_driver":{},"env_profile":{}})
    # Subsurface overlays use two connected footprints; they are not asserted to contain solvent.
    sub_map,_=_connected_partition(grid,2,np.random.default_rng(streams['biomes']+77),[norm_elev,grid['geothermal_flux_map']])
    for k in range(2):
      mask=sub_map==k; weights=area[mask]; region_area=float(weights.sum()); tmean=float(np.average((climate['temp_day_map'][mask]+climate['temp_night_map'][mask])/2,weights=weights))+8*physics['internal_heat_index']
      abundance,_=_local_abundances(cfg,snapshot,{**grid,**climate,**hydro},mask,"SUBSURFACE")
      subsurface_solvent_fraction=float(np.mean(hydro['solvent_mask'][mask]))
      subsurface_solvent_id=hydro['solvent_id'] if subsurface_solvent_fraction>.1 else ""
      subsurface_solvent_depth=float(np.average(hydro['solvent_depth_m'][mask],weights=weights)) if region_area else 0.0
      bi=biome_defs[0]
      bid=f"{cfg.server_id}::{cfg.world_id}::{cfg.world_id}_b{len(biome_defs)+1:02d}_subsurface_refugium"
      biome_defs.append({"biome_id":bid,"relief_archetype":"DEEP_TRENCH_BASIN","vertical_layer":"SUBSURFACE","primary_stratum":"subsurface","physical_strata":["subsurface","shallow_subsurface"],
        "area_km2":region_area,"mask":mask,"medoid_cell":int(np.where(mask.ravel())[0][len(np.where(mask.ravel())[0])//2]),"lat_deg":float(np.average(grid['lat_deg'][mask],weights=weights)),"lon_deg":0.0,
        "elevation_m":float(np.average(grid['elevation_m'][mask],weights=weights)-1500),"elevation_min_m":float(np.min(grid['elevation_m'][mask])-2500),"elevation_max_m":float(np.max(grid['elevation_m'][mask])-500),
        "temp_day_peak_K":tmean+1,"temp_night_min_K":tmean-1,"temp_mean_K":tmean,"temp_swing_K":2.0,"temp_seasonal_swing_K":0.0,"local_pressure_atm":float(np.average(climate['pressure_map'][mask],weights=weights)+max(.02,physics['gravity_g']*.15)),
        "day_length_hours":(physics['solar_cycle_hours']/2 if physics.get('tidally_locked',False) else physics['rotation_hours']/2),"night_length_hours":(physics['solar_cycle_hours']/2 if physics.get('tidally_locked',False) else physics['rotation_hours']/2),"mountain_shadow_factor":.8,"uv_shielding_factor":.95,"cloud_condensation_index":0.0,
        "solvent_id":subsurface_solvent_id,"solvent_depth_ratio":float(np.clip(subsurface_solvent_depth/5000,0,1)) if subsurface_solvent_id else 0.0,
        "radiation_flux":float(np.mean(climate['radiation_flux_map'][mask])*.05),"wind_shear":0.0,"geothermal_flux":float(np.mean(grid['geothermal_flux_map'][mask])),"local_abundances":abundance,
        "geochemical_setting":"SUBSURFACE","solvent_volatility":float(np.clip(1/(1+float(np.average(climate['pressure_map'][mask],weights=weights))),0,1)) if subsurface_solvent_id else 0.0,"hazard_index":0.0,"realm_bleed":0.0,
        "viability_ranked_backbones":[],"solvent_pools":[],"common_exotic_pools":[],"chemical_viability_precheck":{},"terrain_physics":{},"cycle_driver":{},"env_profile":{}})
    # Clamp requested count to generated actual: 12 surface + supported overlays => 14 or 16.
    if len(biome_defs)<12: raise RuntimeError("v3 biome count fell below required 12")
    return biome_defs,surface_map

def _biome_adjacency(cfg, biomes, surface_map, grid):
    nr,nc=surface_map.shape; edge_lengths={}; pass_cells={}
    area=grid['cell_area_km2']; elev=grid['elevation_m']; t=(grid['temp_day_map']+grid['temp_night_map'])/2; p=grid['pressure_map']
    radius_m=math.sqrt(float(area.sum())*1e6/(4*math.pi)); dphi=math.pi/nr; dlambda=2*math.pi/nc
    lat_centers=np.radians(grid['lat_deg'][:,0]); lat_edges=np.linspace(-math.pi/2,math.pi/2,nr+1)
    # Surface lateral links are emitted only for actual neighboring cells.
    for i in range(nr):
      for j in range(nc):
        a=int(surface_map[i,j])
        for ni,nj,kind in ((i+1,j,"LATITUDE"),(i,(j+1)%nc,"LONGITUDE")):
          if ni>=nr: continue
          b=int(surface_map[ni,nj])
          if a==b: continue
          pair=tuple(sorted((a,b)))
          if kind=="LATITUDE":
            border_km=radius_m*max(0.0,math.cos(float(lat_edges[i+1])))*dlambda/1000.0
            center_distance_m=radius_m*dphi
          else:
            border_km=radius_m*dphi/1000.0
            center_distance_m=radius_m*max(.001,math.cos(float(lat_centers[i])))*dlambda
          slope_deg=math.degrees(math.atan(abs(float(elev[ni,nj]-elev[i,j]))/max(1.0,center_distance_m)))
          edge_lengths[pair]=edge_lengths.get(pair,0.0)+border_km
          if pair not in pass_cells or slope_deg<pass_cells[pair][0]:
            pass_cells[pair]=(slope_deg,i,j)
    rows=[]; pair_info={}
    for (a,b),shared in sorted(edge_lengths.items()):
      ba,bb=biomes[a],biomes[b]; pass_slope,i,j=pass_cells[(a,b)]
      delta_e=bb['elevation_m']-ba['elevation_m']; delta_t=bb['temp_mean_K']-ba['temp_mean_K']; delta_p=bb['local_pressure_atm']-ba['local_pressure_atm']
      barrier=float(np.clip(.35*min(1,pass_slope/50)+.25*min(1,abs(delta_e)/9000)+.2*min(1,abs(delta_t)/160)+.2*min(1,abs(delta_p)/max(ba['local_pressure_atm'],bb['local_pressure_atm'],.05)),0,1))
      state="CLOSED" if barrier>=.55 else ("RESTRICTED" if barrier>=.32 else "OPEN")
      if state=="CLOSED": barrier=1.0
      kind="MOUNTAIN_PASS" if pass_slope>12 else ("COASTAL_CORRIDOR" if "coastal" in ba['physical_strata'] or "coastal" in bb['physical_strata'] else "LAND_BRIDGE")
      for src,dst,sign in ((a,b,1),(b,a,-1)):
        rows.append({"world_id":cfg.world_id,"from_biome_id":biomes[src]['biome_id'],"to_biome_id":biomes[dst]['biome_id'],
          "elevation_delta_m":delta_e*sign,"temp_delta_K":delta_t*sign,"pressure_delta_atm":delta_p*sign,"barrier_difficulty_norm":barrier,
          "migration_corridor_type":kind if state!="CLOSED" else "CLOSED_PHYSICAL_PASS","adjacency_kind":"SHARED_BORDER","shared_border_km":shared,
          "footprint_overlap_km2":0.0,"pass_slope_deg":pass_slope,"corridor_state":state,
          "pass_lat_deg":float(grid['lat_deg'][i,j]),"pass_lon_deg":float(grid['lon_deg'][i,j])})
      pair_info[(a,b)]={"barrier":barrier,"state":state,"kind":kind,"shared":shared}
    # Overlay ↔ surface relationships exist only where their footprints overlap.
    for oi in range(len(biomes)):
      if biomes[oi]['vertical_layer']=="SURFACE": continue
      omask=biomes[oi]['mask']
      for si in range(len(biomes)):
        if biomes[si]['vertical_layer']!="SURFACE": continue
        overlap=float(area[omask & biomes[si]['mask']].sum())
        if overlap<=0: continue
        state="OPEN"; barrier=float(np.clip(.15+.1*abs(biomes[oi]['temp_mean_K']-biomes[si]['temp_mean_K'])/160,0,1))
        for src,dst in ((oi,si),(si,oi)):
          rows.append({"world_id":cfg.world_id,"from_biome_id":biomes[src]['biome_id'],"to_biome_id":biomes[dst]['biome_id'],
            "elevation_delta_m":biomes[dst]['elevation_m']-biomes[src]['elevation_m'],"temp_delta_K":biomes[dst]['temp_mean_K']-biomes[src]['temp_mean_K'],
            "pressure_delta_atm":biomes[dst]['local_pressure_atm']-biomes[src]['local_pressure_atm'],"barrier_difficulty_norm":barrier,
            "migration_corridor_type":"VERTICAL_COLUMN","adjacency_kind":"VERTICAL_OVERLAP","shared_border_km":0.0,"footprint_overlap_km2":overlap,
            "pass_slope_deg":0.0,"corridor_state":state,"pass_lat_deg":biomes[si]['lat_deg'],"pass_lon_deg":biomes[si]['lon_deg']})
    return rows,pair_info

__all__ = [name for name in globals() if name.startswith("_") and not name.startswith("__")]