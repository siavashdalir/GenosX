"""Domain subsystem extracted without changing the validated v3.0 algorithms."""
from __future__ import annotations
from ._shared import *

def _physics(cfg: WorldGenerationConfig) -> dict[str,float]:
    d=cfg.raw; star=d.get('star',{}); p=d.get('planet',{}); cyc=d.get('cycle_triggers',{})
    mass=_f(p.get('mass_earth'),1.0)*M_EARTH; radius=_f(p.get('radius_earth'),1.0)*R_EARTH
    lum=_f(star.get('luminosity_solar'),1.0)*SOLAR_LUMINOSITY; au=max(.01,_f(p.get('orbital_au'),1.0))*1.495978707e11
    g=G*mass/(radius*radius); escape=math.sqrt(2*G*mass/radius); density=mass/(4/3*math.pi*radius**3)
    albedo=cfg.albedo
    teq=(lum*(1-albedo)/(16*math.pi*SIGMA*au*au))**0.25
    pressure=max(1e-8,_f(p.get('atm_pressure_atm'),1.0))
    # Compact grey greenhouse calibration: log-pressure response capped to avoid runaway.
    greenhouse=min(180.0, 43.2*math.log1p(pressure)/math.log(2.0)*min(2.0,cfg.atmosphere_molar_mass_kg_mol/0.029))
    core=max(0,_f(p.get('core_heat_index'),1.0)); rot=max(1,_f(cyc.get('rotation_hours'),24))
    moons=d.get('moons',cyc.get('moons'))
    if isinstance(moons,list):
      tide=sum(max(0.0,_f(m.get('mass_ratio',m.get('mass_planet_ratio',0.0)),0.0)) /
               max(0.1,_f(m.get('orbital_distance_earth_moon',m.get('distance_earth_moon',1.0)),1.0))**3
               for m in moons if isinstance(m,dict))
      moon_count=len(moons)
    else:
      moon_mass=max(0,_f(cyc.get('moon_mass_ratio'),0.0)) if cyc.get('has_moon',False) else 0.0
      moon_dist=max(.1,_f(cyc.get('moon_orbit_dist'),1.0)) if moon_mass else 1e6
      tide=moon_mass/(moon_dist**3); moon_count=1 if moon_mass else 0
    tidally_locked=bool(p.get('tidally_locked',cyc.get('tidally_locked',False)))
    solar_cycle=max(.01,_f(cyc.get('orbital_period_hours',p.get('orbital_period_hours',rot)),rot)) if tidally_locked else rot
    magneto=max(0.0,min(3.0,core*(mass/M_EARTH)**0.6*(24/rot)**0.35))
    internal=max(0.0,core*(mass/M_EARTH)**0.65 + 0.8*tide)
    geothermal_vent_density=max(0.0,min(5.0,_f(cyc.get('geothermal_vent_density'),0.4)))
    age=cfg.host_star_age_myr
    # Surface gravity in Earth-g and legacy escape factor.
    return {"gravity_g":g/9.80665,"escape_velocity_factor":escape/math.sqrt(2*G*M_EARTH/R_EARTH),
        "escape_velocity_m_s":escape,"mean_density_kg_m3":density,"mean_density_g_cm3":density/1000,
        "base_surface_pressure_atm":pressure,"magnetosphere_strength":magneto,"radiative_eq_temp_K":teq,
        "equilibrium_temp_greenhouse_K":teq+greenhouse,"greenhouse_delta_K":greenhouse,"axial_tilt_deg":_f(p.get('axial_tilt_deg'),23.4),
        "rotation_hours":rot,"solar_cycle_hours":solar_cycle,"tidally_locked":tidally_locked,"moon_count":moon_count,"orbital_au":au/1.495978707e11,"mass_kg":mass,"radius_m":radius,
        "luminosity_solar":lum/SOLAR_LUMINOSITY,"host_star_age_myr":age,"tidal_heating_index":tide,
        "core_heat_index":core,"internal_heat_index":internal,"geothermal_vent_density":geothermal_vent_density,"planet_age_myr":cfg.planet_age_myr,"oblateness":min(.08,0.00335*(rot/24)**-2*(1/max(.05,g/9.80665))),
        "triaxiality":min(.04,0.001*(mass/M_EARTH)**-0.35),"max_relief_m":20000*max(1e-4,g/9.80665)**-0.35}

__all__ = [name for name in globals() if name.startswith("_") and not name.startswith("__")]