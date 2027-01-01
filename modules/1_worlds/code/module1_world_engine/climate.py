"""Domain subsystem extracted without changing the validated v3.0 algorithms."""
from __future__ import annotations
from ._shared import *

def _climate(cfg, physics, grid):
    p=cfg.raw.get('planet',{}); star=cfg.raw.get('star',{}); cyc=cfg.raw.get('cycle_triggers',{})
    gravity=physics['gravity_g']*9.80665; pressure0=physics['base_surface_pressure_atm']
    # H=RT/(Mg), specific gas constant R/M. Atmospheric molar mass default is explicitly ASSUMED.
    tbase=physics['equilibrium_temp_greenhouse_K']; molar=cfg.atmosphere_molar_mass_kg_mol
    scale_h=8.314462618*max(tbase,30)/(molar*gravity)
    z=grid['elevation_m']; pressure=np.maximum(1e-8,pressure0*np.exp(-z/max(150,scale_h)))
    lapse=gravity/max(cfg.atmosphere_cp_j_kg_k,100.0) # K/m; dry-adiabatic upper bound, capped in the lower-atmosphere proxy
    lat=grid['lat_deg']; lon=grid['lon_deg']; radlat=np.radians(lat)
    latitude_mod=0.78+0.22*np.cos(radlat)**0.45
    # The dry-adiabatic lapse relation is capped to a lower-atmosphere layer;
    # extrapolating it through 10–20 km of relief would create fictitious 100 K
    # surface temperatures. A 25% of reference-temperature floor approximates
    # an isothermal upper layer in this intentionally compact game-scale model.
    altitude_delta=-lapse*z
    season=(physics['axial_tilt_deg']/23.4)*(10+22*np.abs(np.sin(radlat)))
    # Shadow field from high-relief cells: neighborhood ridge contrast proxy.
    ridge=np.maximum(0,np.roll(grid['elevation_m'],1,0)-grid['elevation_m'])+np.maximum(0,np.roll(grid['elevation_m'],-1,0)-grid['elevation_m'])
    shadow=np.clip(ridge/9000,0,0.85)
    atmosphere_inertia=pressure/(pressure+0.4)
    tmean=np.clip(tbase*latitude_mod+altitude_delta,max(2.7,tbase*.75),1800)
    # Permanent day/night hemispheres on synchronously locked bodies. The
    # longitude field is the stellar zenith proxy; no infinite day length is used.
    if physics.get('tidally_locked',False):
      substellar=math.radians(_f(p.get('substellar_longitude_deg'),0.0))
      cosine=np.maximum(0.0,np.cos(np.radians(lon)-substellar))*np.cos(radlat)
      redistribution=np.clip(atmosphere_inertia,0,0.85)
      illumination=np.power(np.maximum(.08,(1-redistribution)*(.28+.72*cosine)+redistribution*.72),.25)
      tmean=np.clip(tmean*illumination,2.7,1800)
      diurnal=np.zeros_like(tmean)
      season=np.zeros_like(tmean)
    else:
      # Diurnal half-swing cannot exceed 75% of local mean temperature. This
      # keeps airless cold bodies above absolute zero while retaining large swings.
      raw_diurnal=np.clip((1-atmosphere_inertia)*65*np.sqrt(physics['rotation_hours']/24)*(1-.45*shadow)+5,2,200)
      diurnal=np.minimum(raw_diurnal,.75*np.maximum(tmean,2.7))
    day=tmean+diurnal*(1-.20*shadow)+season*.25
    night=np.maximum(2.7,tmean-diurnal-season*.25)
    # Low pressure has weak radiative thermal retention; high pressure moderates swings.
    uv=float(_f(star.get('uv_radiation'),1.0))
    uv_reference_au=max(.01,float(_f(star.get('uv_radiation_reference_au'),1.0)))
    orbital_au=max(.01,float(_f(p.get('orbital_au'),1.0)))
    # uv_radiation is defined at uv_radiation_reference_au; dilute once by
    # inverse-square orbital distance before atmospheric/magnetosphere shielding.
    uv_at_planet=uv*(uv_reference_au/orbital_au)**2
    flare=float(_f(star.get('flare_activity'),.1))
    radflux=np.clip(uv_at_planet*(1+flare)*(1-physics['magnetosphere_strength']/(1+physics['magnetosphere_strength']))*np.exp(-np.maximum(pressure-1,0)*.08),0,10)
    uvshield=np.clip(1-np.exp(-pressure*.8)-0.45*shadow-0.18*physics['magnetosphere_strength'],0,0.99)
    wind=np.clip((1-atmosphere_inertia)*(1+physics['rotation_hours']**-0.5)*1.2,0,2)
    moisture=np.clip(atmosphere_inertia*(1-shadow)*np.exp(-np.abs(np.gradient(grid['elevation_m'])[0])/5000),0,1)
    return {"pressure_map":pressure,"temp_day_map":day,"temp_night_map":night,"shadow_map":shadow,
            "radiation_flux_map":radflux,"uv_shield_map":uvshield,"wind_shear_map":wind,"moisture_flux_map":moisture,
            "scale_height_m":scale_h,"lapse_rate_K_per_km":lapse*1000}

__all__ = [name for name in globals() if name.startswith("_") and not name.startswith("__")]