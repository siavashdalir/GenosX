"""Domain subsystem extracted without changing the validated v3.0 algorithms."""
from __future__ import annotations
from ._shared import *

def _smooth_spherical_noise(noise: np.ndarray, iterations: int = 5) -> np.ndarray:
    """Smooth with periodic longitude and reflected latitude; poles never wrap."""
    result = np.asarray(noise, dtype=np.float64).copy()
    if result.ndim != 2 or result.shape[0] < 2 or result.shape[1] < 2:
        raise ValueError("spherical noise grid must be a 2D array of at least 2x2")
    for _ in range(max(0, int(iterations))):
        lat_padded = np.pad(result, ((1, 1), (0, 0)), mode="reflect")
        result = (
            result + lat_padded[:-2] + lat_padded[2:]
            + np.roll(result, 1, axis=1) + np.roll(result, -1, axis=1)
        ) / 5.0
    return result


def _grid(cfg, physics, streams):
    nlat,nlon=cfg.grid_rows,cfg.grid_cols
    radius=physics['radius_m']; dphi=math.pi/nlat; dlambda=2*math.pi/nlon
    lat_edges=np.linspace(-math.pi/2,math.pi/2,nlat+1)
    lat=(lat_edges[:-1]+lat_edges[1:])/2
    lon=-math.pi+(np.arange(nlon)+.5)*dlambda
    lat2,lon2=np.meshgrid(lat,lon,indexing='ij')
    area=(radius**2*dlambda*(np.sin(lat_edges[1:])-np.sin(lat_edges[:-1]))[:,None])*np.ones((1,nlon))
    # Uniform unit-vector coordinates support area-independent spherical sampling.
    xyz=np.stack([np.cos(lat2)*np.cos(lon2),np.cos(lat2)*np.sin(lon2),np.sin(lat2)],axis=-1)
    rng=np.random.default_rng(streams['plates']); p=cfg.raw.get('planet',{})
    core=_f(p.get('core_heat_index'),1.0)
    regime="MOBILE_LID" if core>=0.65 and physics['mean_density_g_cm3']>=3.0 else ("PLUME_DOMINATED" if core>=0.25 else "STAGNANT_LID")
    nplates=int(rng.integers(5,11)) if regime=="MOBILE_LID" else (int(rng.integers(3,6)) if regime=="PLUME_DOMINATED" else 1)
    z=rng.uniform(-1,1,nplates); a=rng.uniform(0,2*math.pi,nplates); centers=np.stack([np.sqrt(1-z*z)*np.cos(a),np.sqrt(1-z*z)*np.sin(a),z],axis=1)
    dots=np.einsum('...k,pk->...p',xyz,centers); plate_map=np.argmax(dots,axis=2).astype(np.int16)
    rngr=np.random.default_rng(streams['relief'])
    poles_z=rngr.uniform(-1,1,nplates); poles_a=rngr.uniform(0,2*math.pi,nplates)
    poles=np.stack([np.sqrt(1-poles_z**2)*np.cos(poles_a),np.sqrt(1-poles_z**2)*np.sin(poles_a),poles_z],axis=1)
    omegas=rngr.uniform(-0.5,0.5,nplates)*(1 if regime!="STAGNANT_LID" else .12)
    # Approximate relative plate boundary kinematics at cell interfaces.
    bmap=np.zeros((nlat,nlon),dtype=np.int8); boundary_pairs={}
    offsets=[(-1,0),(1,0),(0,-1),(0,1)]
    for i in range(nlat):
      for j in range(nlon):
        pa=int(plate_map[i,j]); boundary_type=0
        for di,dj in offsets:
          ni=i+di; nj=(j+dj)%nlon
          if ni<0 or ni>=nlat: continue
          pb=int(plate_map[ni,nj])
          if pa==pb: continue
          # Relative velocity projected along the great-circle cell-to-cell normal.
          r=xyz[i,j]; rn=xyz[ni,nj]; tang=rn-np.dot(rn,r)*r; norm=np.linalg.norm(tang)
          if norm<1e-12: continue
          normal=tang/norm
          va=omegas[pa]*np.cross(poles[pa],r); vb=omegas[pb]*np.cross(poles[pb],r)
          rel=float(np.dot(vb-va,normal))
          kind=1 if rel < -0.04 else (2 if rel > 0.04 else 3)
          boundary_type=kind
          pair=tuple(sorted((pa,pb))); rec=boundary_pairs.setdefault(pair,[]); rec.append((kind,i,j,abs(rel)))
        if boundary_type: bmap[i,j]=boundary_type
    # Relief: low-order spherical harmonics, smoothed stochastic field and tectonic bands.
    noise=rngr.normal(0,1,(nlat,nlon))
    noise=_smooth_spherical_noise(noise,iterations=5)
    large=4200*np.sin(2*lat2+0.4)*np.cos(2*lon2-0.2)+2500*np.sin(4*lon2+lat2)
    tect=np.where(bmap==1,3500,np.where(bmap==2,-1900,np.where(bmap==3,520,0)))
    # Continental/basaltic contrast, with deterministic per-plate assignment.
    crust_types=np.array(["CONTINENTAL" if rngr.random()<.48 else "BASALTIC_BASIN" for _ in range(nplates)])
    crust=np.where(crust_types[plate_map]=="CONTINENTAL",1200,-650)
    elevation=large+noise*1200+tect+crust
    # Preserve cratered relief on dry/airless bodies.
    for _ in range(max(3,nplates*2)):
      ci=int(rngr.integers(0,nlat)); cj=int(rngr.integers(0,nlon)); rr=float(rngr.uniform(2,8)); depth=float(rngr.uniform(150,1800))
      di=np.abs(np.arange(nlat)[:,None]-ci)
      dlon=np.abs(np.arange(nlon)[None,:]-cj)
      dj=np.minimum(dlon,nlon-dlon)
      dist=np.sqrt((di/(rr*.6))**2+(dj/rr)**2)
      elevation-=depth*np.exp(-dist**2*2)
    smooth= np.maximum(1e-4,physics['gravity_g'])**-0.35
    maxrelief=20000*smooth
    elevation=np.clip(elevation*(maxrelief/12000.0),-0.48*maxrelief,0.52*maxrelief)
    # Boundary length estimates from interface cell widths.
    plates=[]
    for k in range(nplates):
      mask=plate_map==k; frac=float(area[mask].sum()/(4*math.pi*radius**2))
      plates.append({"plate_id":f"{cfg.world_id}_plate_{k+1:02d}","plate_type":crust_types[k],"area_fraction":frac,
        "pole_lat_deg":math.degrees(math.asin(poles[k,2])),"pole_lon_deg":math.degrees(math.atan2(poles[k,1],poles[k,0])),
        "angular_velocity_deg_myr":float(omegas[k]),"mean_thickness_km":float(rngr.uniform(18,48) if crust_types[k]=="CONTINENTAL" else rngr.uniform(5,16))})
    boundaries=[]
    for ix,((pa,pb), rec) in enumerate(sorted(boundary_pairs.items())):
      if not rec: continue
      types=[x[0] for x in rec]; kind=max(set(types),key=types.count)
      type_name={1:"CONVERGENT",2:"DIVERGENT",3:"TRANSFORM"}[kind]
      length=float(len(rec)*math.sqrt(float(np.mean(area)))*0.5/1000)
      rel=float(np.mean([x[3] for x in rec])); speed=rel*100
      boundaries.append({"boundary_id":f"{cfg.world_id}_boundary_{ix+1:03d}","plate_a_id":plates[pa]['plate_id'],"plate_b_id":plates[pb]['plate_id'],
          "boundary_type":type_name,"length_km":length,"convergence_cm_yr":speed if kind==1 else 0.0,
          "slip_cm_yr":speed if kind==3 else (speed if kind==2 else 0.0),"stress_index":min(1.0,abs(rel)*2)})
    return {"lat_deg":np.degrees(lat2),"lon_deg":np.degrees(lon2),"cell_area_km2":area/1e6,
       "elevation_m":elevation,"plate_id_map":plate_map,"boundary_type_map":bmap,"xyz":xyz,
       "tectonic_regime":regime,"plates":plates,"boundaries":boundaries,"crust_types":crust_types,"max_relief_m":maxrelief}

def _cell_neighbors(i:int,j:int,nr:int,nc:int):
    for di,dj in ((-1,0),(1,0),(0,-1),(0,1)):
      ni=i+di; nj=(j+dj)%nc
      if 0<=ni<nr: yield ni,nj

__all__ = [name for name in globals() if name.startswith("_") and not name.startswith("__")]