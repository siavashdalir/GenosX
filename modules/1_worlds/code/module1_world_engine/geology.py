"""Domain subsystem extracted without changing the validated v3.0 algorithms."""
from __future__ import annotations
from ._shared import *

def _duration_for_slot(slot, archetype, rng):
    """Sample an Eon duration in the live slot/archetype intersection and child-feasible range."""
    low=max(float(slot.duration_myr_range[0]),float(archetype.duration_myr_range[0]))
    high=min(float(slot.duration_myr_range[1]),float(archetype.duration_myr_range[1]))
    if not slot.era_bearing:
        if low>high: raise ValueError(f"No Eon duration intersection for {slot.id}/{archetype.id}")
        return float(rng.uniform(low,high))
    # A feasible child hierarchy needs at least two Eras, each >=80 Myr, and <=3*700 Myr.
    low=max(low,2*80.0); high=min(high,3*700.0)
    if low>high: raise ValueError(f"No child-feasible Eon duration for {slot.id}/{archetype.id}")
    return float(rng.uniform(low,high))

def _split_periods(total:float, count:int, rng, pmin=20.0,pmax=300.0):
    low=count*pmin; high=count*pmax
    if total<low-1e-7 or total>high+1e-7: raise ValueError(f"Period constraints cannot sum to Era: {total} Myr")
    cuts=np.sort(rng.uniform(0,1,count-1)) if count>1 else np.array([])
    raw=np.diff(np.r_[0,cuts,1])*total
    # Project into bounds with a simple deterministic redistribution.
    vals=np.clip(raw,pmin,pmax)
    for _ in range(50):
      diff=total-float(vals.sum())
      if abs(diff)<1e-8: break
      free=np.where((vals<pmax-1e-8) if diff>0 else (vals>pmin+1e-8))[0]
      if not len(free): break
      vals[free]+=diff/len(free); vals=np.clip(vals,pmin,pmax)
    vals[-1]+=total-float(vals.sum())
    return [float(x) for x in vals]

def _timescale(cfg, physics, biomes, snapshot, streams, viable_world):
    ts=snapshot.s0b.timescale; rng=np.random.default_rng(streams['history']); events_rng=np.random.default_rng(streams['events'])
    stable=any(b['solvent_id'] and b['viability_ranked_backbones'] for b in biomes if b['vertical_layer']=="SURFACE")
    energy=any(b['cycle_driver'].get('energy_ceiling',0)>.08 for b in biomes)
    redox_weights={"O":.65,"O2":.55,"H2O":.25,"CO2":.50,"C":.25,"H":.10,"N":.20,"NH3":.40,"N2H4":.45,
                   "CH4":.45,"S":.25,"H2S":.50,"H2SO4":.50,"SiH4":.20,"B":.25,"HF":.10}
    redox_score=max((sum(float(b['local_abundances'].get(e,0))*w for e,w in redox_weights.items())/.80
                     for b in biomes if b['vertical_layer']=="SURFACE"),default=0.0)
    catalytic_score=0.0
    for b in biomes:
      if b['vertical_layer']!="SURFACE": continue
      for candidate in b['viability_ranked_backbones']:
        polymer=snapshot.s0a.polymers.get(candidate['polymer_id'])
        if polymer is None: continue
        catalyst_load=sum(float(b['local_abundances'].get(e,0)) for e in polymer.catalyst_element_ids)
        catalytic_score=max(catalytic_score,float(np.clip(catalyst_load/.25,0,1)))
    redox_score=float(np.clip(redox_score,0,1)); catalytic_score=float(np.clip(catalytic_score,0,1))
    gate=stable and energy and redox_score>=float(ts.abiotic_to_biotic_gate['minimum_redox_transition_score']) and catalytic_score>=float(ts.abiotic_to_biotic_gate['minimum_catalytic_network_score'])
    slots={x.id:x for x in ts.eon_slots}; archetypes={x.id:x for x in ts.canonical_eon_archetypes}
    order=[("ACCRETION_ABIOTIC","HADEAN_ACCRETION"),("PREBIOTIC_SYNTHESIS","ARCHEAN_CHEMOGENESIS")]
    # The legacy biological-era labels are conditional environmental potential,
    # never evidence that biology occurred. Sterile/non-viable worlds stay on an
    # abiotic chronology and cannot receive a complex-biosphere eon.
    if viable_world and gate:
      if cfg.include_early_biosphere:
        order.append(("EARLY_BIOSPHERE","PROTEROZOIC_DIVERSIFICATION"))
      order.append(("COMPLEX_BIOSPHERE","PHANEROZOIC_RADIATION"))
    durations=[_duration_for_slot(slots[sid],archetypes[aid],rng) for sid,aid in order]
    total_duration=float(sum(durations))
    # The legacy slot/archetype chronology has a minimum duration. If a young
    # planet is younger than that hierarchy, emit one explicitly age-limited
    # abiotic interval instead of fabricating older eons or aborting the batch.
    # The EV planetary_evolution archive is the authoritative causal history.
    if total_duration > cfg.planet_age_myr:
      age=float(cfg.planet_age_myr)
      eon_id=f"{cfg.world_id}_eon_01_age_limited_abiotic"
      mean_surface_temp=float(np.mean([(b['temp_day_peak_K']+b['temp_night_min_K'])/2
                                       for b in biomes if b['vertical_layer']=="SURFACE"]))
      mean_solvent=float(np.mean([b['solvent_depth_ratio'] for b in biomes
                                  if b['vertical_layer']=="SURFACE"]))
      node={"node_id":eon_id,"level":"EON","parent_id":"","order_index":0,
        "slot_id":"AGE_LIMITED_ABIOTIC","archetype_id":"AGE_LIMITED_ABIOTIC",
        "name":"Age-limited abiotic interval","start_myr_bp":age,"end_myr_bp":0.0,
        "duration_myr":age,"biotic_allowed":False,"biotic_realized":False,
        "life_presence":"NOT_ASSERTED","redox_marker":"NOT_CLASSIFIED",
        "catalytic_marker":"NOT_CLASSIFIED","redox_score":redox_score,
        "catalytic_score":catalytic_score,"boundary_class_at_end":"NONE",
        "boundary_event_id":"","is_current":True,"global_temp_mean_K":mean_surface_temp,
        "solvent_level_m":mean_solvent*5000.0}
      return {"nodes":[node],"slices":[{"timeslice_id":eon_id,"level":"EON",
        "node":node,"start":age,"end":0.0,"period_index":0}],
        "timeline_rows":[{"world_id":cfg.world_id,**node}],"events":[],"effects":[],
        "abiotic_to_biotic_gate":False,
        "gate_metrics":{"stable_solvent":stable,"persistent_energy_gradient":energy,
          "redox_score":redox_score,"catalytic_score":catalytic_score,
          "history_mode":"AGE_LIMITED_ABIOTIC_INTERVAL",
          "authoritative_history":"planetary_evolution.json"}}
    nodes=[]; slices=[]; eon_ids=[]; cursor=total_duration
    for ei,((sid,aid),dur) in enumerate(zip(order,durations)):
      slot,arch=slots[sid],archetypes[aid]
      eon_start=cursor; eon_end=cursor-dur; cursor=eon_end
      eon_id=f"{cfg.world_id}_eon_{ei+1:02d}_{sid.lower()}"; eon_ids.append(eon_id)
      ereal=False  # Module 1 never asserts realized biology; Module 3A owns life emergence.
      eon_node={"node_id":eon_id,"level":"EON","parent_id":"","order_index":ei,"slot_id":sid,"archetype_id":aid,"name":arch.name,
        "start_myr_bp":eon_start,"end_myr_bp":eon_end,"duration_myr":dur,"biotic_allowed":bool(slot.biotic_allowed),"biotic_realized":False,"life_presence":"NOT_ASSERTED",
        "redox_marker":slot.redox_marker,"catalytic_marker":slot.catalytic_marker,"redox_score":redox_score,"catalytic_score":catalytic_score,
        "boundary_class_at_end":"EON" if ei<len(order)-1 else "NONE","boundary_event_id":"","is_current":False,
        "global_temp_mean_K":float(np.mean([(b['temp_day_peak_K']+b['temp_night_min_K'])/2 for b in biomes if b['vertical_layer']=="SURFACE"])),
        "solvent_level_m":float(np.mean([b['solvent_depth_ratio'] for b in biomes if b['vertical_layer']=="SURFACE"]))*5000}
      nodes.append(eon_node)
      # The accretion slot explicitly has no Era or Period children.
      if not slot.era_bearing:
        slices.append({"timeslice_id":eon_id,"level":"EON","node":eon_node,"start":eon_start,"end":eon_end,"period_index":len(slices)})
        continue
      era_lo,era_hi=map(float,ts.era_duration_myr_range)
      nera=int(rng.integers(int(archetypes[aid].eras_per_eon[0]),int(archetypes[aid].eras_per_eon[1])+1))
      if not (nera*era_lo<=dur<=nera*era_hi):
        feasible=[n for n in range(int(archetypes[aid].eras_per_eon[0]),int(archetypes[aid].eras_per_eon[1])+1) if n*era_lo<=dur<=n*era_hi]
        if not feasible: raise ValueError(f"Eon duration {dur} cannot fit live Era counts for {aid}")
        nera=feasible[0]
      era_durs=[dur/nera]*nera; era_cursor=eon_start
      for ai,edur in enumerate(era_durs):
        era_id=f"{eon_id}_era_{ai+1:02d}"; era_start=era_cursor; era_end=era_cursor-edur; era_cursor=era_end
        if not era_lo-1e-8<=edur<=era_hi+1e-8: raise ValueError(f"Era duration outside live bounds: {edur}")
        era_node={"node_id":era_id,"level":"ERA","parent_id":eon_id,"order_index":ai,"slot_id":sid,"archetype_id":aid,"name":f"{arch.name} — Era {ai+1}",
          "start_myr_bp":era_start,"end_myr_bp":era_end,"duration_myr":edur,"biotic_allowed":bool(slot.biotic_allowed),"biotic_realized":False,"life_presence":"NOT_ASSERTED",
          "redox_marker":slot.redox_marker,"catalytic_marker":slot.catalytic_marker,"redox_score":redox_score,"catalytic_score":catalytic_score,
          "boundary_class_at_end":"ERA" if ai<nera-1 else ("EON" if ei<len(order)-1 else "NONE"),"boundary_event_id":"","is_current":False,
          "global_temp_mean_K":eon_node['global_temp_mean_K'],"solvent_level_m":eon_node['solvent_level_m']}
        nodes.append(era_node)
        per_lo,per_hi=map(float,ts.period_duration_myr_range)
        pmin,pmax=map(int,archetypes[aid].periods_per_era)
        feasible_p=[n for n in range(pmin,pmax+1) if n*per_lo<=edur<=n*per_hi]
        if not feasible_p: raise ValueError(f"Era duration {edur} cannot fit live Period counts for {aid}")
        pcount=feasible_p[0] if len(feasible_p)==1 else (2 if edur<=600 else 3)
        p_durs=_split_periods(edur,pcount,rng,per_lo,per_hi); period_cursor=era_start
        for pi,pdur in enumerate(p_durs):
          period_id=f"{era_id}_period_{pi+1:02d}"; ps=period_cursor; pe=period_cursor-pdur; period_cursor=pe
          is_current=(ei==len(order)-1 and ai==nera-1 and pi==len(p_durs)-1)
          period_node={"node_id":period_id,"level":"PERIOD","parent_id":era_id,"order_index":pi,"slot_id":sid,"archetype_id":aid,
            "name":"CURRENT_PERIOD" if is_current else f"{arch.name} — Period {pi+1}","start_myr_bp":ps,"end_myr_bp":pe,"duration_myr":pdur,
            "biotic_allowed":bool(slot.biotic_allowed),"biotic_realized":False,"life_presence":"NOT_ASSERTED","redox_marker":slot.redox_marker,"catalytic_marker":slot.catalytic_marker,
            "redox_score":redox_score,"catalytic_score":catalytic_score,"boundary_class_at_end":"PERIOD" if pi<len(p_durs)-1 else era_node['boundary_class_at_end'],
            "boundary_event_id":"","is_current":is_current,"global_temp_mean_K":eon_node['global_temp_mean_K'],"solvent_level_m":eon_node['solvent_level_m']}
          nodes.append(period_node); slices.append({"timeslice_id":period_id,"level":"PERIOD","node":period_node,"start":ps,"end":pe,"period_index":len(slices)})
      if abs(era_cursor-eon_end)>1e-6: raise RuntimeError("Era durations do not sum exactly to Eon duration")
    if abs(cursor)>1e-6: raise RuntimeError(f"Geologic history does not terminate at 0 Myr BP: {cursor}")
    # One event for every hierarchy boundary; at coincident boundaries the highest rank wins.
    perturbations=snapshot.s0b.perturbations; event_rows=[]; effect_rows=[]
    boundary_nodes=[n for n in nodes if (n['level']=="PERIOD" and n['boundary_class_at_end'] in ("PERIOD","ERA","EON")) or
                    (n['level']=="EON" and n['boundary_class_at_end']=="EON" and not any(x['parent_id']==n['node_id'] for x in nodes))]
    for bi,node in enumerate(boundary_nodes):
      desired=node['boundary_class_at_end']; threshold=float(ts.boundary_severity_thresholds[desired])
      supported=[]
      for pid,desc in perturbations.items():
        lo,hi=desc.severity_range
        if hi>=threshold and lo<=min(1.0,threshold+.15): supported.append((pid,desc))
      if not supported: raise RuntimeError(f"No live perturbation supports boundary class {desired}")
      pid,desc=supported[bi%len(supported)]; lo,hi=desc.severity_range; sev=float(min(hi,max(lo,threshold+.025)))
      classified=__import__('module0_registry').classify_boundary_severity(snapshot,sev)
      if classified!=desired: raise RuntimeError(f"Boundary severity for {desired} classified as {classified}")
      duration=float(min(desc.duration_myr_range[1],max(desc.duration_myr_range[0],desc.duration_myr_range[0]+.25*(desc.duration_myr_range[1]-desc.duration_myr_range[0]))))
      event_id=f"{cfg.world_id}_event_{len(event_rows)+1:03d}"
      if node['level']=="EON": eon_id=node['node_id']; era_id=""; period_id=""
      elif node['level']=="ERA": eon_id=node['parent_id']; era_id=node['node_id']; period_id=""
      else:
        era_id=node['parent_id']; era=next(x for x in nodes if x['node_id']==era_id); eon_id=era['parent_id']; period_id=node['node_id']
      event_rows.append({"world_id":cfg.world_id,"event_id":event_id,"perturbation_id":pid,"eon_id":eon_id,"era_id":era_id,"period_id":period_id,
        "start_myr_bp":node['end_myr_bp']+duration,"end_myr_bp":node['end_myr_bp'],"duration_myr":duration,"severity":sev,"boundary_class":classified,
        "is_boundary_event":True,"affected_strata_json":json.dumps(list(desc.affected_biome_strata),separators=(',',':'))})
      node['boundary_event_id']=event_id
      for b in biomes:
        strata=set(b['physical_strata']); affected=set(desc.affected_biome_strata)
        if "all" not in affected and not strata.intersection(affected): continue
        depth=float(.85 if b['vertical_layer']=="SUBSURFACE" else (.65 if b['primary_stratum'] in ("deep_trench","abyssal","vent") else .1))
        refuge=strata.intersection({"deep_trench","subsurface","vent"}); has_ref=bool(refuge)
        stress=__import__('module0_registry').evaluate_perturbation_stress(snapshot,pid,sev,depth,has_ref)
        refuge_type=sorted(refuge)[0] if refuge else "NONE"
        effect_rows.append({"world_id":cfg.world_id,"event_id":event_id,"biome_id":b['biome_id'],"biome_depth_or_exposure":depth,"has_refugia":has_ref,
          "refugium_type":refuge_type if not has_ref else f"{refuge_type}; evaluator applies mean deep_trench/subsurface/vent bias",
          "effective_stress":stress.effective_stress,"survival_fraction":stress.survival_fraction,"connectivity_delta":stress.connectivity_delta,
          "connectivity_effect":stress.connectivity_effect,"realm_bleed_multiplier":stress.realm_bleed_multiplier})
    used={r['perturbation_id'] for r in event_rows}
    for pid,desc in sorted(perturbations.items()):
      if pid in used: continue
      lo,hi=desc.severity_range; sev=float((lo+hi)/2); classified=__import__('module0_registry').classify_boundary_severity(snapshot,sev)
      index=int(events_rng.integers(0,max(1,len(slices)))); sl=slices[index]; duration=float((desc.duration_myr_range[0]+desc.duration_myr_range[1])/2)
      event_id=f"{cfg.world_id}_event_{len(event_rows)+1:03d}"
      event_rows.append({"world_id":cfg.world_id,"event_id":event_id,"perturbation_id":pid,"eon_id":"","era_id":"","period_id":sl['timeslice_id'],
        "start_myr_bp":sl['start'],"end_myr_bp":max(sl['end'],sl['start']-duration),"duration_myr":duration,"severity":sev,"boundary_class":classified,
        "is_boundary_event":False,"affected_strata_json":json.dumps(list(desc.affected_biome_strata),separators=(',',':'))})
      for b in biomes:
        if "all" not in desc.affected_biome_strata and not set(b['physical_strata']).intersection(desc.affected_biome_strata): continue
        depth=.8 if b['vertical_layer']=="SUBSURFACE" else (.6 if b['primary_stratum'] in ("deep_trench","abyssal","vent") else .12)
        has_ref=bool(set(b['physical_strata']).intersection({"deep_trench","subsurface","vent"}))
        stress=__import__('module0_registry').evaluate_perturbation_stress(snapshot,pid,sev,depth,has_ref)
        refuge=next(iter(sorted(set(b['physical_strata']).intersection({"deep_trench","subsurface","vent"}))),"NONE")
        effect_rows.append({"world_id":cfg.world_id,"event_id":event_id,"biome_id":b['biome_id'],"biome_depth_or_exposure":depth,"has_refugia":has_ref,
          "refugium_type":refuge,"effective_stress":stress.effective_stress,"survival_fraction":stress.survival_fraction,"connectivity_delta":stress.connectivity_delta,
          "connectivity_effect":stress.connectivity_effect,"realm_bleed_multiplier":stress.realm_bleed_multiplier})
    timeline_rows=[{"world_id":cfg.world_id,**n} for n in nodes]
    return {"nodes":nodes,"slices":slices,"timeline_rows":timeline_rows,"events":event_rows,"effects":effect_rows,
      "abiotic_to_biotic_gate":bool(gate),"gate_metrics":{"stable_solvent":stable,"persistent_energy_gradient":energy,"redox_score":redox_score,"catalytic_score":catalytic_score}}

def _period_tables(cfg, biomes, adjacency, timeline, pockets):
    """Serialize environment history on stable present-day biome footprints.

    A boundary perturbation is applied to the first younger timeslice after its
    boundary. Current-period rows remain an exact copy of the present-day tables.
    """
    tsrows=[]; adjrows=[]
    events=timeline['events']; effects=timeline['effects']
    slices=timeline['slices']
    effect_map={(e['event_id'],e['biome_id']):e for e in effects}
    pockets_by_biome={}
    for pocket in pockets:
        pockets_by_biome[pocket['biome_id']]=pockets_by_biome.get(pocket['biome_id'],0)+1
    gate_metrics=timeline['gate_metrics']
    slice_index={sl['timeslice_id']:i for i,sl in enumerate(slices)}
    events_by_slice={}
    for event in events:
        boundary_id=event.get('period_id') or event.get('eon_id')
        boundary_index=slice_index.get(boundary_id)
        if boundary_index is None:
            continue
        target_index=boundary_index+1
        if target_index>=len(slices):
            continue
        target_id=slices[target_index]['timeslice_id']
        events_by_slice.setdefault(target_id,[]).append(event)

    # Map base edge endpoints once. Historical changes are applied only to the
    # edge if at least one endpoint was affected by the actual Module 0 event.
    for sl in slices:
        node=sl['node']; sid=sl['timeslice_id']
        current=bool(node.get('is_current',False))
        active_events=[] if current else events_by_slice.get(sid,[])
        age_factor=float(np.clip(sl['end']/max(1,cfg.host_star_age_myr),0,1))
        active_biome_events={}
        for event in active_events:
            for biome in biomes:
                if (event['event_id'],biome['biome_id']) in effect_map:
                    active_biome_events.setdefault(biome['biome_id'],[]).append(event)
        for biome in biomes:
            exists=True if current else not (biome['vertical_layer']=='ATMOSPHERIC' and sl['level']=='EON')
            evs=active_biome_events.get(biome['biome_id'],[])
            thermal_offset=sum((e['severity']-.3)*8 for e in evs if e['perturbation_id']=='THERMAL_SHIFT')
            radiation_multiplier=1+sum(e['severity']*.1 for e in evs if e['perturbation_id']=='RADIATION_SPIKE')
            tectonic_events=[e for e in evs if e['perturbation_id']=='TECTONIC_UPLIFT_OR_RIFT']
            uplift=sum((e['severity']-.5)*2000.0 for e in tectonic_events)*(1-age_factor)
            sea_level_delta=-uplift-sum(e['severity']*80.0 for e in evs if e['perturbation_id']=='SOLVENT_VOLATILITY')*(1-age_factor)
            thermal_scale=(1-age_factor)
            pressure=biome['local_pressure_atm']*(1+sum(e['severity']*.04 for e in evs if e['perturbation_id']=='PRESSURE_PULSE')*thermal_scale)
            top=biome['viability_ranked_backbones'][0]['polymer_id'] if biome['viability_ranked_backbones'] else 'NONE'
            tsrows.append({
                'world_id':cfg.world_id,'timeslice_id':sid,'biome_id':biome['biome_id'],'exists':exists,
                'temp_day_peak_K':biome['temp_day_peak_K']+thermal_offset*thermal_scale,
                'temp_night_min_K':biome['temp_night_min_K']+thermal_offset*thermal_scale,
                'local_pressure_atm':pressure,'solvent_id':biome['solvent_id'],'medium_state':biome['env_profile']['medium_state'],
                'solvent_depth_ratio':biome['solvent_depth_ratio']*(1-.1*sum(e['severity'] for e in evs if e['perturbation_id']=='SOLVENT_VOLATILITY')*thermal_scale),
                'radiation_flux':biome['radiation_flux']*radiation_multiplier,'hazard_index':biome['hazard_index'],
                'solvent_volatility':biome['solvent_volatility'],'realm_bleed':biome['realm_bleed'],
                'viable_backbone_count':biome['chemical_viability_precheck']['viable_backbone_count'],'top_polymer_id':top,
                'change_driver':'CURRENT_BASELINE' if current else ('|'.join(e['event_id'] for e in evs) if evs else 'SECULAR_COOLING_AND_TECTONICS'),
                'elevation_delta_m':0.0 if current else uplift,'relative_sea_level_delta_m':0.0 if current else sea_level_delta,
                'redox_score':float(gate_metrics['redox_score']),'catalytic_score':float(gate_metrics['catalytic_score']),
                'active_perturbation_ids_json':json.dumps([] if current else [e['perturbation_id'] for e in evs],separators=(',',':')),
                'pocket_count':pockets_by_biome.get(biome['biome_id'],0) if current else 0
            })

        for edge in adjacency:
            src_id=edge['from_biome_id']; dst_id=edge['to_biome_id']
            barrier=float(edge['barrier_difficulty_norm']); cause=[]
            if not current:
                for event in active_events:
                    eff=effect_map.get((event['event_id'],src_id)) or effect_map.get((event['event_id'],dst_id))
                    if eff:
                        barrier=float(np.clip(barrier-eff['connectivity_delta'],0,1))
                        cause.append(event['event_id'])
            state=('CLOSED' if barrier>=.55 else ('RESTRICTED' if barrier>=.32 else 'OPEN'))
            if current:
                state=edge['corridor_state']; barrier=float(edge['barrier_difficulty_norm']); cause=[]
            adjrows.append({
                'world_id':cfg.world_id,'timeslice_id':sid,'from_biome_id':src_id,'to_biome_id':dst_id,
                'corridor_state':state,'barrier_difficulty_norm':1.0 if state=='CLOSED' else barrier,
                'cause_type':'|'.join(sorted({e['perturbation_id'] for e in active_events if e['event_id'] in cause})) if cause else 'BASELINE_OR_NO_TRANSITION',
                'cause_event_ids_json':json.dumps(cause,separators=(',',':'))
            })
    return tsrows,adjrows

__all__ = [name for name in globals() if name.startswith("_") and not name.startswith("__")]