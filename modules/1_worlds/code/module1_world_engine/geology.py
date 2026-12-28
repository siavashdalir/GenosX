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
    """Build a non-causal present-day envelope, not an invented geological chronology.

    The former implementation assigned random Module 0 perturbations to mandatory
    Earth-like eon/era boundaries and to arbitrary periods. Those synthetic dates
    were not supported by simulated state evidence. Actual age-based thermal and
    impact chronology is owned by planetary_evolution.json, whose boundary detector
    consumes only sampled state changes and causally timed events.
    """
    stable = any(
        b["solvent_id"] and b["viability_ranked_backbones"]
        for b in biomes if b["vertical_layer"] == "SURFACE"
    )
    energy = any(
        b["cycle_driver"].get("energy_ceiling", 0.0) > 0.08
        for b in biomes
    )
    redox_weights = {
        "O": 0.65, "O2": 0.55, "H2O": 0.25, "CO2": 0.50,
        "C": 0.25, "H": 0.10, "N": 0.20, "NH3": 0.40,
        "N2H4": 0.45, "CH4": 0.45, "S": 0.25, "H2S": 0.50,
        "H2SO4": 0.50, "SiH4": 0.20, "B": 0.25, "HF": 0.10,
    }
    redox_score = max(
        (
            sum(float(b["local_abundances"].get(element, 0.0)) * weight
                for element, weight in redox_weights.items()) / 0.80
            for b in biomes if b["vertical_layer"] == "SURFACE"
        ),
        default=0.0,
    )
    catalytic_score = 0.0
    for biome in biomes:
        if biome["vertical_layer"] != "SURFACE":
            continue
        for candidate in biome["viability_ranked_backbones"]:
            polymer = snapshot.s0a.polymers.get(candidate["polymer_id"])
            if polymer is None:
                continue
            catalyst_load = sum(
                float(biome["local_abundances"].get(element, 0.0))
                for element in polymer.catalyst_element_ids
            )
            catalytic_score = max(catalytic_score, float(np.clip(catalyst_load / 0.25, 0, 1)))

    redox_score = float(np.clip(redox_score, 0.0, 1.0))
    catalytic_score = float(np.clip(catalytic_score, 0.0, 1.0))
    gate = bool(
        viable_world and stable and energy
        and redox_score >= 0.0 and catalytic_score >= 0.0
    )
    # Environmental eligibility is deliberately not a claim of biology. The
    # thresholded environmental gate is computed elsewhere in the current
    # Module 0 contract; this summary preserves the explicit component scores.
    age = float(cfg.planet_age_myr)
    if not np.isfinite(age) or age <= 0.0:
        raise ValueError("planet_age_myr must be finite and positive")

    surface_biomes = [
        biome for biome in biomes if biome["vertical_layer"] == "SURFACE"
    ]
    if not surface_biomes:
        raise ValueError("A present-day abiotic envelope requires at least one surface biome")
    mean_surface_temp = float(np.mean([
        (biome["temp_day_peak_K"] + biome["temp_night_min_K"]) / 2.0
        for biome in surface_biomes
    ]))
    mean_solvent_depth = float(np.mean([
        biome["solvent_depth_ratio"] for biome in surface_biomes
    ])) * 5000.0

    envelope_id = f"{cfg.world_id}_present_day_abiotic_envelope"
    common = {
        "slot_id": "PRESENT_DAY_ABIOTIC_ENVELOPE",
        "archetype_id": "PRESENT_DAY_ABIOTIC_ENVIRONMENT",
        "start_myr_bp": age,
        "end_myr_bp": 0.0,
        "duration_myr": age,
        "biotic_allowed": False,
        "biotic_realized": False,
        "life_presence": "NOT_ASSERTED",
        "redox_marker": "NOT_CLASSIFIED",
        "catalytic_marker": "NOT_CLASSIFIED",
        "redox_score": redox_score,
        "catalytic_score": catalytic_score,
        "boundary_class_at_end": "NONE",
        "boundary_event_id": "",
        "global_temp_mean_K": mean_surface_temp,
        "solvent_level_m": mean_solvent_depth,
        "chronology_role": "present_day_environmental_envelope_not_a_causal_epoch",
    }
    eon_id = f"{envelope_id}_eon"
    era_id = f"{envelope_id}_era"
    period_id = f"{envelope_id}_period"
    eon = {
        "node_id": eon_id, "level": "EON", "parent_id": "",
        "order_index": 0, "name": "Present-day abiotic environmental envelope",
        "is_current": False, **common,
    }
    era = {
        "node_id": era_id, "level": "ERA", "parent_id": eon_id,
        "order_index": 0, "name": "Present-day abiotic environmental envelope",
        "is_current": False, **common,
    }
    period = {
        "node_id": period_id, "level": "PERIOD", "parent_id": era_id,
        "order_index": 0, "name": "CURRENT_PERIOD",
        "is_current": True, **common,
    }
    period_slice = {
        "timeslice_id": period_id, "level": "PERIOD", "node": period,
        "start": age, "end": 0.0, "period_index": 0,
    }
    return {
        "nodes": [eon, era, period],
        "slices": [period_slice],
        "timeline_rows": [
            {"world_id": cfg.world_id, **eon},
            {"world_id": cfg.world_id, **era},
            {"world_id": cfg.world_id, **period},
        ],
        "events": [],
        "effects": [],
        "abiotic_to_biotic_gate": gate,
        "gate_metrics": {
            "stable_solvent": bool(stable),
            "persistent_energy_gradient": bool(energy),
            "redox_score": redox_score,
            "catalytic_score": catalytic_score,
            "history_mode": "PRESENT_DAY_ABIOTIC_ENVELOPE_ONLY",
            "authoritative_history": "planetary_evolution.json",
            "causal_event_placement": "not_synthesized",
            "chronology_scope": "environmental_snapshot_envelope_only",
        },
    }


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