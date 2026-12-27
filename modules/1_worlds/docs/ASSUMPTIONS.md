# Module 1 v3.0 assumptions, equations and limitations

This document separates supplied scenario parameters from derived values and explicit assumptions. The generator is deterministic and physically constrained at game/world-engine scale; it is not a high-resolution numerical climate or mantle model.

## Supplied versus assumed inputs

The six scenario configs supply world ID, seed, stellar luminosity/UV/flare attributes, planet mass/radius/orbit/tilt/core heat/atmospheric pressure, cycle triggers/moon descriptors and normalized elemental abundance maps. They omit host-star age, Bond albedo, atmospheric mean molar mass and specific heat capacity. Unless explicitly set in a config, these are marked `ASSUMED` in the output manifest:

| Parameter | Default | Why / impact |
|---|---:|---|
| Host-star age | 5,000 Myr | Upper bound for the generated timeline; not a supplied stellar-age measurement. |
| Bond albedo proxy | 0.30 | Broad Earth-like reference; materially affects radiative-equilibrium temperature. |
| Atmospheric molar mass | 0.029 kg/mol | Reference atmosphere for scale-height/barometric pressure; alien mixtures need their own supplied value. |
| Atmospheric heat capacity | 1,004 J kg⁻¹ K⁻¹ | Diatomic reference gas for the lapse-rate proxy; not composition-specific. |
| Surface grid | 96×192 default | Generated outputs attached to this release use 64×128 to complete six-world integration within the available run window; one separate Earth full-resolution check uses 96×192. |
| Greenhouse reference increment | 43.2 K at 1 atm and 0.029 kg/mol | Explicit game-scale grey-atmosphere calibration used to keep the Earth reference within its supplied sanity interval; not a universal greenhouse constant. |

## Derived physics and equations

- Surface gravity: `g = G M / R²`; escape velocity: `v_escape = sqrt(2 G M / R)`; mean density: `M / (4πR³/3)`.
- Radiative equilibrium proxy: `T_eq = [L(1−A)/(16πσa²)]^(1/4)` for the configured luminosity/orbit and assumed albedo.
- Grey-greenhouse proxy: a bounded log-pressure response, `ΔT_g = min(180 K, 43.2 K × ln(1+p)/ln(2) × min(2, M_atm/0.029))`. It is a calibration model, not a radiative-transfer solution.
- Atmospheric scale height: `H = R_g T/(M_atm g)`; pressure proxy `p(z)=p₀ exp(−z/H)`. The near-surface lapse is bounded to avoid extending a dry adiabat through extreme relief.
- Hydrostatic pressure in a solvent column: `Δp = ρ g h`; this is added to atmospheric pressure only in solvent-bearing cells, once. Dry cells retain the barometric field.
- Plate kinematics use seeded spherical poles/angular velocities and relative local boundary-normal motion. It is a procedural tectonic descriptor, not mantle convection or plate reconstruction from geophysical inversions.
- Relief combines broad spherical harmonics, seeded smoothed noise, boundary deformation, crust-type offsets and crater-like impact depressions.
- Erosion proxy combines normalized wind shear, moisture, wetness and local topographic gradient. Its values are dimensionless, not physical mm/yr.
- Climate uses latitude, tilt, local pressure/thermal inertia, day length, shadow, magnetosphere, stellar UV/flare and temperature swing proxies. It is not a GCM, weather simulation, cloud microphysics, ocean-circulation model or full seasonal integration.
- Solvent coverage is first constrained by the supplied solvent inventory and an elevation quantile, then filtered through Module 0 phase evaluators using local temperature and provisional hydrostatic pressure. The model does not assert liquid where Module 0 says the phase is not viable.
- Local abundance enrichment is a bounded multiplier applied only to supplied non-zero element abundances; omitted keys in explicit maps remain zero. It does not synthesize missing elements.
- Biome regions are connected grid partitions using seeded multi-source geodesic growth and environmental feature costs. They are model-defined regional aggregates, not ecological communities. Per-biome values are area-weighted summaries; detailed local fields remain in the grid arrays.
- Geological time hierarchy is sampled bottom-up under live Module 0 slot/archetype duration intersections; children sum exactly to parents. Historical states are coarse perturbation-driven proxies, not full paleo-climate or plate-tectonic reconstructions.

## Known interpretation constraints and limitations

1. **Earth-start viability:** The supplied `earth_prime` config has H/C/N/O/H₂O/N₂/O₂/CO₂ but omits the trace catalytic/mineral elements needed by the real Module 0 abiotic-to-biotic gate. It therefore correctly remains `STERILE_WORLD` with redox/catalytic gate metrics failing. Do not alter Module 0 output or silently inject Fe/Mg/P/catalysts. To make Earth the living player start, update the canonical Earth scenario configuration with deliberate, physically intended trace-element inventory values from the Module 0 registry, then regenerate and rerun all consumers.
2. **Pocket Realm distribution:** The six biome common-exotic layers include all six Realm levels. The physically selected solvent-pocket candidates in this six-world reference set only classify to the realm hints shown in the report; no artificial AIR/PLASMA/SUPERCRITICAL/COMPOUND pocket rows are added just to achieve a distribution target.
3. **Pocket quotas:** Pocket output is selected from real cells passing local phase and shield thresholds. The count can be below requested budget; no synthetic filler is appended. Current example worlds produce 360 for each viable exotic scenario, 36 for Earth (under its configured internal pocket budget) and none for solvent-free Nyx.
4. **Atmospheric/subsurface overlays:** These are connected environmental/habitat footprints over the surface geography. They are not independent solid-body surfaces. A low-pressure, airless world omits atmospheric overlays.
5. **Hydrology:** Drainage is computed on a closed spherical grid using low-elevation endorheic outlets and a priority flood. This avoids a fictitious global edge outlet but is not a full climate-driven catchment model.
6. **Historical feedback:** Geological events feed period-indexed terrain/sea-level/solvent/corridor/pocket descriptors. The current present-day state is kept as a no-event baseline. The output does not claim complete physically integrated plate/erosion replay through every historical timeslice.
7. **Module 3A full-engine blocker:** Module 3A's current `m0_adapter.py` uses `dataclasses.asdict()` on a dataclass containing a `mappingproxy`, which fails during its own adapter construction. Module 1 has not modified Module 3A; only the Module 3A input-loader compatibility was verified.
8. **Resolution:** Six reference outputs are 64×128 to keep batch verification fast; the generator default is 96×192. A separate full-default `earth_prime` run at 96×192 passed the serialized validator. The earlier multiworld 96×192 batch was interrupted during its fifth world and is not treated as a completed result.

These limitations are reported rather than concealed or addressed by fabricated values.