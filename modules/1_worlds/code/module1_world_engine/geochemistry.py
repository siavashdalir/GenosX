"""Domain subsystem extracted without changing the validated v3.0 algorithms."""
from __future__ import annotations
from ._shared import *

def _local_abundances(cfg, snapshot, grid, biome_mask, biome_layer="SURFACE"):
    bulk=cfg.raw.get('planet',{}).get('element_abundances',{})
    all_ids=sorted(snapshot.s0a.elements)
    base={eid:float(np.clip(_f(bulk.get(eid),0),0,1)) for eid in all_ids}
    elev=float(np.average(grid['elevation_m'][biome_mask],weights=grid['cell_area_km2'][biome_mask])) if biome_mask.any() else 0
    temp=float(np.mean((grid['temp_day_map'][biome_mask]+grid['temp_night_map'][biome_mask])/2)) if biome_mask.any() else 250
    # Enrichment is conditional on substrate and solvent-bearing hydrology; it never creates a missing bulk element.
    wet_fraction=float(np.mean(grid['solvent_depth_m'][biome_mask]>0)) if 'solvent_depth_m' in grid else 0.0
    geothermal=float(np.mean(grid['geothermal_flux_map'][biome_mask])) if 'geothermal_flux_map' in grid else 0.0
    setting="VENT" if elev < -2500 and geothermal>.55 else ("LITHIC" if elev>1200 else ("EVAPORITE" if wet_fraction<.03 and abs(elev)<900 else ("COAST" if wet_fraction>.05 else "BASIN")))
    enrich={"VENT":{"Fe":1.55,"Mg":1.35,"S":1.45,"H2S":1.3,"P":1.15,"Cu":1.2},
            "LITHIC":{"Si":1.45,"Al":1.25,"Ti":1.25,"Fe":1.2,"B":1.1,"Ca":1.15},
            "COAST":{"C":1.25,"N":1.2,"O":1.25,"H":1.15,"H2O":1.35,"NH3":1.15,"P":1.15,"Na":1.1,"Cl":1.1},
            "EVAPORITE":{"Na":1.4,"Cl":1.4,"B":1.35,"Ca":1.25,"S":1.2},
            "BASIN":{"B":1.2,"S":1.2,"H2SO4":1.15,"CO2":1.15}}[setting]
    for eid,mul in enrich.items():
      if eid in base and base[eid]>0: base[eid]=min(1.0,base[eid]*mul)
    # Silica is poorly bioavailable in cool, low-pressure aqueous settings; the
    # adjustment is applied generically and only to supplied non-zero silicon.
    solvent_id=grid.get('selected_solvent_id','')
    if solvent_id=="H2O" and temp<350 and np.mean(grid['pressure_map'][biome_mask])<50 and base.get('Si',0)>0:
      base['Si']*=0.15
    return base,setting

def _geochemistry_and_cycles(cfg, physics, biomes, snapshot, streams):
    viable_world=False; chem_rows=[]; pool_rows=[]
    el_db=snapshot.s0a.elements
    for bi in biomes:
      abund=bi['local_abundances']; tday=max(1.0,bi['temp_day_peak_K']); tnight=max(1.0,bi['temp_night_min_K']); p=max(1e-8,bi['local_pressure_atm'])
      candidates={}
      for window,temp in (("DAY_PEAK",tday),("NIGHT_MIN",tnight)):
        res=__import__('module0_registry').discover_viable_chemical_backbones(snapshot.s0a,temp,p,abund,min_viability=.25)
        candidates[window]=res
        for rank,r in enumerate(res,1):
          chem_rows.append({"world_id":cfg.world_id,"biome_id":bi['biome_id'],"environment_window":window,"rank":rank,"polymer_id":r.polymer_id,
             "solvent_id":r.solvent_id,"solvent_phase":r.solvent_phase,"viability_score":r.viability_score,
             "backbone_element_ids_json":json.dumps(list(r.backbone_element_ids),separators=(',',':')),
             "nerve_signal_velocity_m_s":r.biomechanics.nerve_signal_velocity_m_s,"metabolic_drag_coefficient":r.biomechanics.metabolic_drag_coefficient})
      # Preserve union of all window candidates with per-window ranked evidence.
      # Preserve every evaluator result, but order pairs viable in both windows
      # ahead of single-window candidates. A shared pair is ordered by its worse
      # window score; remaining pairs use their best available score.
      by_pair={}
      for window in ("DAY_PEAK","NIGHT_MIN"):
        for rank,r in enumerate(candidates[window],1):
          pair=by_pair.setdefault((r.polymer_id,r.solvent_id),{})
          pair[window]={"source_rank":rank,"result":r}
      pair_order=sorted(by_pair, key=lambda key:(
          0 if len(by_pair[key])==2 else 1,
          -(min(by_pair[key][w]['result'].viability_score for w in by_pair[key]) if len(by_pair[key])==2 else max(by_pair[key][w]['result'].viability_score for w in by_pair[key])),
          key[0],key[1]))
      ranked=[]
      for pair_rank,key in enumerate(pair_order,1):
        pair=by_pair[key]
        for window in ("DAY_PEAK","NIGHT_MIN"):
          if window not in pair: continue
          r=pair[window]['result']
          ranked.append({"environment_window":window,"rank":pair_rank,"window_rank":pair[window]['source_rank'],"pair_rank":pair_rank,
              "viable_in_both_windows":len(pair)==2,"window_scores":{w:pair[w]['result'].viability_score for w in pair},
              "polymer_id":r.polymer_id,"solvent_id":r.solvent_id,"backbone_element_ids":list(r.backbone_element_ids),
              "solvent_phase":r.solvent_phase,"viability_score":r.viability_score,"effective_melt_K":r.effective_melt_K,
              "effective_boil_K":r.effective_boil_K,
              "biomechanics":{k:getattr(r.biomechanics,k) for k in ("nerve_signal_velocity_m_s","em_shielding_index","em_sensing_index","metabolic_drag_coefficient","joint_rigidity_index")}})
      bi['viability_ranked_backbones']=ranked
      unique_pairs={(x['polymer_id'],x['solvent_id']) for x in ranked}; bi['chemical_viability_precheck']={"viable_backbone_count":len(unique_pairs),"top_backbone_hint":ranked[0]['polymer_id'] if ranked else "NONE"}
      if ranked and bi['vertical_layer']=="SURFACE": viable_world=True
      # Resolve every supplied element at both diurnal extremes through Module 0A/0B.
      for eid,el in el_db.items():
        abundance=float(abund.get(eid,0))
        if abundance<=0: continue
        for phase_window,temp in (("DAY_PEAK",tday),("NIGHT_MIN",tnight)):
          phase=__import__('module0_registry').determine_matter_state(el,temp,p)
          state=__import__('module0_registry').resolve_element_state_primitive(snapshot.s0b,el,phase)
          baseline=__import__('module0_registry').get_pool_visual_baseline(state)
          flags=[]
          if phase=="SUPERCRITICAL": flags.append("SUPERCRITICAL")
          if el.id in ("Hg","Ga") and phase=="LIQUID": flags.append("LIQUID_METAL_OR_ALLOY_CANDIDATE")
          if el.id in ("SiH4","N2H4"): flags.append("REACTIVE_OR_PYROPHORIC_CANDIDATE")
          pool={"element_id":eid,"phase_window":phase_window,"raw_phase":phase,"state_primitive_id":state.id,
                "pool_abundance":abundance,"local_temp_K":temp,"local_pressure_atm":p,"special_flags":flags,
                "visual_baseline_ref":state.id or baseline.pool_archetype}
          bi['solvent_pools'].append(pool)
          pool_rows.append({"world_id":cfg.world_id,"biome_id":bi['biome_id'],"element_id":eid,"phase_window":phase_window,"raw_phase":phase,
            "state_primitive_id":state.id,"pool_abundance":abundance,"local_temp_K":temp,"local_pressure_atm":p,"visual_baseline_ref":pool['visual_baseline_ref'],"special_flags_json":json.dumps(flags)})
      # Environmental risk and Realm coupling derive from local exposure, terrain and energy drivers.
      biome_geothermal=float(bi['geothermal_flux'])
      tectonic_exposure=0.35 if bi['primary_stratum'] in ('vent','deep_trench','alpine_ridge') else 0.12
      bi['hazard_index']=float(np.clip(.24*min(1,bi['radiation_flux']/4)+.25*min(1,bi['temp_swing_K']/180)+.20*tectonic_exposure+.16*min(1,bi['wind_shear'])+.15*(1 if bi['local_pressure_atm']<.02 else 0),0,1))
      bi['realm_bleed']=float(np.clip(.015+.18*biome_geothermal+.12*bi['solvent_depth_ratio']+.06*min(1,bi['radiation_flux']/4),0,1))
      # Four independent cycle channels; global driver is local to each biome.
      tidal=float(physics['tidal_heating_index']/(1+physics['tidal_heating_index']))
      thermal=float(np.clip((tday-tnight)/300,0,1)); geo=float(np.clip(physics['internal_heat_index']*bi['geothermal_flux'],0,1))
      em=float(np.clip(physics['magnetosphere_strength']*.25+bi['radiation_flux']*.15,0,1))
      components={"TIDAL":tidal,"THERMAL":thermal,"GEOTHERMAL":geo,"ELECTROMAGNETIC":em}
      dominant=max(components,key=components.get)
      frequency=float(np.clip(max(components.values())*(1/max(physics['rotation_hours'],1))*1e3,0,1))
      energy=float(np.clip(.32*tidal+.25*thermal+.25*geo+.18*em,0,1)); stability=float(np.clip(1-.45*thermal-.3*bi['hazard_index']-.15*em,0,1))
      bi['cycle_driver']={"dominant_mechanism":dominant,"tidal_amplitude":tidal,"thermal_swing_amplitude":thermal,"geothermal_pulse":geo,"em_pulse_flux":em,
          "cycle_frequency_hz_norm":frequency,"energy_ceiling":energy,"stability_index":stability,"contributions":components}
      # Environment profile must satisfy all 0D passive-domain triggers; it is also a stable 3A handoff.
      chosen_medium="SUPERCRITICAL" if any(x['solvent_phase']=="SUPERCRITICAL" for x in ranked) else ("LIQUID" if bi['solvent_id'] else ("AIR" if bi['vertical_layer']=="ATMOSPHERIC" else "SOLID"))
      # This schema is intentionally exact: Module 3A receives only the seven
      # normalized contract keys specified by the Module 1 v3 handoff.
      bi['env_profile']={"temp_swing_K":max(0,tday-tnight),"pressure_atm":p,"radiation_flux":float(np.clip(bi['radiation_flux']/6,0,1)),
          "hazard_index":float(np.clip(bi['hazard_index'],0,1)),"solvent_volatility":float(np.clip(bi['solvent_volatility'],0,1)),
          "realm_bleed":float(np.clip(bi['realm_bleed'],0,1)),"medium_state":chosen_medium}
      from module0_registry import score_passive_survival_domains
      validation_polymer=ranked[0]['polymer_id'] if ranked else next(iter(snapshot.s0a.polymers))
      needed_stats={}
      for domain in snapshot.s0d.passive_domains.values(): needed_stats.update(domain.stat_weights)
      stat_vector={sid:float(defn.max_soft_cap)*0.5 for sid,defn in snapshot.s0d.stats.items() if sid in needed_stats}
      # Validation only: run for every physical biome, including sterile/overlay biomes.
      # The fallback polymer is a registry-valid validation token, not a viability claim.
      score_passive_survival_domains(snapshot,bi['env_profile'],stat_vector,validation_polymer)
      # Old fields plus terrain runtime channels.
      bi['terrain_physics']={"erosion_rate":float(np.clip(bi['wind_shear']*.15+bi['solvent_depth_ratio']*.35,0,1)),
          "wind_shear":bi['wind_shear'],"dominant_surface_fluid_density":float(el_db[bi['solvent_id']].density_g_cm3) if bi['solvent_id'] in el_db else 0.0,
          "spire_formation_index":float(np.clip(abs(bi['elevation_max_m']-bi['elevation_min_m'])/physics['max_relief_m'] if 'max_relief_m' in physics else .2,0,1))}
      # Six distinct Realm levels, including physically rare near-zero channels.
      pools=[]
      for realm in REALM_LEVELS:
        basis={"AIR":bi['local_pressure_atm']/(1+bi['local_pressure_atm']),"LIQUID":bi['solvent_depth_ratio'],"SOLID":max(.05,1-bi['solvent_depth_ratio']),
          "PLASMA":min(1,bi['radiation_flux']/5),"SUPERCRITICAL":1.0 if any(x['raw_phase']=="SUPERCRITICAL" for x in bi['solvent_pools']) else min(1,bi['local_pressure_atm']/20*bi['geothermal_flux']),
          "COMPOUND":min(1,bi['solvent_depth_ratio']*.5+bi['geothermal_flux']*.25+bi['wind_shear']*.15)}[realm]
        # Local variation derives only from local environmental state, not a uniform placeholder.
        flux=float(np.clip(basis*(.005+energy*.075)*(1+bi['geothermal_flux']*.13),0,1))
        catalysts=sorted([k for k,v in abund.items() if v>0 and k in ("Fe","Mg","S","P","B","Si","O")])[:4]
        causal_basis={"AIR":"Atmospheric pressure and locally available volatile/aerosol inventory",
          "LIQUID":"Phase-stable solvent depth and solvent-rock interface area",
          "SOLID":"Lithic contact and exposed solid-substrate fraction",
          "PLASMA":"Stellar radiation/flare forcing and local magnetospheric coupling",
          "SUPERCRITICAL":"Module 0 supercritical phase, or local pressure multiplied by geothermal forcing",
          "COMPOUND":"Solvent-rock interfaces, geothermal flux and shear-mediated mixtures"}[realm]
        pools.append({"pool_id":f"POOL_{realm}","realm_level":realm,"energy_leak_flux":flux,
          "trace_catalysts":catalysts,"causal_basis":causal_basis})
      bi['common_exotic_pools']=pools
    return viable_world,chem_rows,pool_rows

__all__ = [name for name in globals() if name.startswith("_") and not name.startswith("__")]