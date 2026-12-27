# Module 1 v3.0 implementation and validation report

## Result

Module 1 v3.0 has been implemented on top of the supplied Module 1 source. The original v1 package API remains importable; the v3 generator, CLI, tests and serializers are additive. Six world outputs were generated at 64×128, all six pass the Module 1 output validator, and one separate `earth_prime` run at the default 96×192 resolution also passes.

## Verification

- Module 1 tests: **15 passed, 0 failed, 0 skipped** (`pytest -q`, real Module 0 snapshot).
- Module 0 release tests: **93 passed, 0 failed, 1 documented skip** (optional Module 1 integration test not included in the Module 0 archive).
- Module 0 strict bootstrap: **PASS**; release SHA-256 and all six hierarchy schema versions recorded in every world manifest.
- Module 1 six-world bundle validation: **6/6 PASS**.
- Full-default grid validation: `earth_prime`, 96×192, **PASS** (7.18 s generation in this run).
- Module 2 unmodified pipeline: **6/6 PASS**.
- Module 3A unmodified input loader: **6/6 PASS**.
- Module 3A full evolutionary engine: **BLOCKED by a pre-existing Module 3A adapter failure**; details below. No Module 2 or Module 3A source was edited.

## Module 0 provenance

Archive SHA-256: `746f433c3ad979bc1094df8d2cc33226b2850fb72380766841f78d919b3d0191` (matches the specified release). Snapshot: `ready_immutable`; `any_fallback=false`; `cross_ref_warnings=[]`.

| Hierarchy | schema_version |
|---|---|
| 0A | 0A.3.0 |
| 0B | 0B.3.0 |
| 0C | 0C.3.0 |
| 0D | 0D.1.0 |
| 0E | 0E.3.0 |
| 0F | 0F.1.0 |

## Six-world results

All six were generated from the supplied configs and explicit seeds. “Viable surface biomes” counts the surface rows only. Hydrologic coverage is the phase-filtered surface solvent mask fraction. Pocket counts are actual selected candidates (no quota padding). Corridor opening/closing numbers count directed edges whose historical state includes that transition relative to the present baseline.

| World | Viability | Biomes (surface/atmos/subsurface) | Viable surface | Eons/Eras/Periods | Solvent | Coverage | Pockets by Realm hint | Openings / closings |
|---|---|---:|---:|---:|---|---:|---|---:|
| boron_nitrogen | VIABLE_LIFE | 12/2/2 | 12 | 3/6/12 | N2H4 | 0.896 | LIQUID:302, SOLID:58 | 34 / 59 |
| cryogenic_silane | VIABLE_LIFE | 12/2/2 | 12 | 3/6/12 | SiH4 | 1.000 | LIQUID:360 | 24 / 60 |
| earth_prime | STERILE_WORLD | 12/2/2 | 0 | 3/5/12 | H2O | 0.600 | SOLID:36 | 22 / 85 |
| nyx_sterile | STERILE_WORLD | 14/0/2 | 0 | 3/6/12 | none | 0.000 | none | 0 / 22 |
| siloxane_dense | VIABLE_LIFE | 12/2/2 | 12 | 3/6/12 | H2SO4 | 0.911 | SOLID:360 | 22 / 87 |
| sulfur_chain | VIABLE_LIFE | 12/2/2 | 12 | 3/5/10 | H2SO4 | 0.874 | SOLID:360 | 23 / 36 |

| World | Mean surface biome temperature (K, unweighted) | Gravity (g) | Pocket count | Distinct viable top polymers | Runtime |
|---|---:|---:|---:|---|---:|
| boron_nitrogen | 336.0 | 0.651 | 360 | BORANE_NITRIDE_POLYMER | 4.85s |
| cryogenic_silane | 149.0 | 0.563 | 360 | SILANE_POLYMER | 4.14s |
| earth_prime | 291.4 | 1.001 | 36 | none | 3.04s |
| nyx_sterile | 48.2 | 0.454 | 0 | none | 1.01s |
| siloxane_dense | 376.8 | 1.402 | 360 | SILOXANE_POLYMER | 4.70s |
| sulfur_chain | 362.4 | 1.402 | 360 | SULFUR_CHAIN_CHALCOGENIDE | 4.07s |

**Interpretation:** `earth_prime` and `nyx_sterile` remain sterile. The supplied Earth elemental inventory omits the catalytic/mineral inputs needed by Module 0’s abiotic-to-biotic gate; the gate metrics fail and no biotic history is asserted. Nyx has no viable solvent inventory and therefore no pockets. The four non-Earth, solvent-bearing reference worlds pass the environmental gate. Their generated mean temperatures are intentionally reported as model outputs, not claimed as planetary observations.

Common exotic pools represent all six Realm levels per biome. Pocket Realm hints in the current generated samples are limited to the values shown in the table; the engine does not invent pocket rows in unrepresented Realm categories.

## Consumer compatibility

### Module 2 — unmodified full pipeline

All six Module 1 bundles loaded and completed through `Module2Pipeline(Module0Adapter(snapshot=live_snapshot)).run(...)`. Each produced `world_realm_pair.json`, `biome_chemistries.csv`, and `unique_solvent_registry.csv`. Results:

| World | Result | Module 2 world viability | Unique solvent recipes |
|---|---|---|---:|
| boron_nitrogen | PASS | VIABLE_LIFE | 360 |
| cryogenic_silane | PASS | VIABLE_LIFE | 360 |
| earth_prime | PASS | STERILE_WORLD | 36 |
| nyx_sterile | PASS | STERILE_WORLD | 0 |
| siloxane_dense | PASS | VIABLE_LIFE | 360 |
| sulfur_chain | PASS | VIABLE_LIFE | 360 |

Sterile passthrough is exercised for Earth and Nyx; Nyx correctly produces zero unique recipes.

### Module 3A — input loader and full engine

`load_world_inputs` successfully read all six Module 1 + Module 2 bundles, joined by `world_id`/`biome_id`, and returned 16 biomes and six Realm layers for every world. Unique recipe counts matched Module 2.

The full `run_world_evolution` path was also attempted with the real Module 0 registry and the unchanged Module 3A source. It fails during `Module3A.Module0Adapter` construction: `m0_adapter.py::_to_mapping` calls `dataclasses.asdict()` on a Module 0 dataclass whose nested state includes `mappingproxy`, causing `TypeError: cannot pickle 'mappingproxy' object`. This is a Module 3A serialization/adapter incompatibility, not a Module 1 output-reader error. A prior diagnostic attempt after bypassing that conversion encountered a separate call-shape mismatch (`evaluate_ecological_interaction` expected a mapping for `initiator_purity`, received a float). Module 3A was not modified. Therefore full Module 3A simulation compatibility is **not passed**.

## Contract and engineering coverage

- Sixteen total biomes per world: 12 surface + 2 atmospheric + 2 subsurface when atmosphere is supported; Nyx uses 14 surface + 2 subsurface.
- Surface regions form a full spherical partition, each connected under 4-neighbor longitude-wrap topology. Surface adjacency is derived from shared borders, reciprocal, non-zero-border and connected.
- Grid cell area sums to `4πR²` (relative tolerance 1e-6); arrays are typed, finite and described in `grid_manifest.json`.
- Six common-exotic Realm layers per biome; real local abundance maps and per-window Module 0 chemistry candidates.
- 3 mandatory structural Eons; periods/eras obey live ranges and parent-child durations sum; total history is within host-star age; sterile history never claims biotic realization.
- Eight Module 0 perturbation IDs are present. Boundary events affect younger slices; current slice is an unperturbed present-day baseline.
- Unique pocket rows point to real grid cells, phase-stable solvent environments and shielding/refugia descriptors; IDs and reconstruction tuples are unique.
- Output manifests include module versions, live Module 0 provenance/hash, seeds, assumptions, contract-conflict resolutions, file checksums, pocket-budget accounting and performance.

## Known unmet expectations and limitations

1. The Earth starting world does not currently reach the abiotic-to-biotic gate because its supplied abundance map lacks the necessary catalyst/mineral inventory. The physical simulation remains sterile rather than fabricating chemistry. Update the canonical Earth config deliberately if a living Earth start is required.
2. Full Module 3A evolutionary execution is blocked by the downstream adapter/evaluator call-shape defects described above. Module 1 outputs do pass the Module 3A input loader.
3. The reference six-world outputs are 64×128. One 96×192 Earth output passes separately; the attempted all-six 96×192 batch was interrupted during world five and was discarded. Production default remains 96×192.
4. Pocket hint distribution is not uniform across Realm levels. The common pool system has all six layers; pocket hints are only recorded when their local solvent-phase and shielding criteria are met.
5. Grey-atmosphere, tectonics, hydrology, erosion, climate and historical feedback are documented game-scale approximations, not a full GCM, mantle-convection model or complete paleo-geography simulator.
6. The six world configs omit host-star age, albedo, atmosphere molar mass and Cp. The documented defaults are tagged `ASSUMED` in each manifest.

## Compact sample slice

### One biome object (Boron/Nitrogen; key subset)

```json
{
  "biome_id": "server_default::boron_nitrogen::boron_nitrogen_b01_mountain_ridge",
  "relief_archetype": "MOUNTAIN_RIDGE",
  "vertical_layer": "SURFACE",
  "primary_stratum": "alpine_ridge",
  "physical_strata": [
    "alpine_ridge",
    "surface"
  ],
  "area_km2": 39183877.78104493,
  "coordinates": {
    "lat_deg": -57.65625000000001,
    "lon_deg": 99.84375000000001,
    "elevation_m": 8097.90403633504
  },
  "microclimate": {
    "local_pressure_atm": 30.896393581787407,
    "pressure_atm": 30.896393581787407,
    "temperature_K": 293.78194582626577,
    "day_length_hours": 8.87608242615116,
    "night_length_hours": 19.123917573848843,
    "temp_day_peak_K": 312.2563372875435,
    "temp_night_min_K": 275.3075543649881,
    "temp_seasonal_swing_K": 12.407964460193426,
    "mountain_shadow_factor": 0.05452316879505197,
    "uv_shielding_factor": 0.5955689988422967,
    "cloud_condensation_index": 0.8136781389097832
  },
  "cycle_driver": {
    "dominant_mechanism": "ELECTROMAGNETIC",
    "tidal_amplitude": 0.008935219657483244,
    "thermal_swing_amplitude": 0.12316260974185127,
    "geothermal_pulse": 0.22833179043999152,
    "em_pulse_flux": 0.2481368737674755,
    "cycle_frequency_hz_norm": 1.0,
    "energy_ceiling": 0.13539750761400093,
    "stability_index": 0.8478618887818555,
    "contributions": {
      "TIDAL": 0.008935219657483244,
      "THERMAL": 0.12316260974185127,
      "GEOTHERMAL": 0.22833179043999152,
      "ELECTROMAGNETIC": 0.2481368737674755
    }
  },
  "terrain_physics": {
    "erosion_rate": 0.07294062702018296,
    "wind_shear": 0.27526275643591397,
    "dominant_surface_fluid_density": 1.021,
    "spire_formation_index": 1.0
  },
  "chemical_viability_precheck": {
    "viable_backbone_count": 3,
    "top_backbone_hint": "BORANE_NITRIDE_POLYMER"
  },
  "env_profile": {
    "temp_swing_K": 36.94878292255538,
    "pressure_atm": 30.896393581787407,
    "radiation_flux": 0.09154136335680418,
    "hazard_index": 0.19831468589730045,
    "solvent_volatility": 0.03135150679138196,
    "realm_bleed": 0.0928715937347184,
    "medium_state": "LIQUID"
  }
}
```

### One pocket row

```csv
world_id,pocket_id,biome_id,realm_level_hint,local_temp_K,local_pressure_atm,em_flux,trace_elements_pipe,habitat_geometry_hint,isolation_shield_score,lat_deg,lon_deg,elevation_m,grid_cell_id,physical_stratum,refugia_type,solvent_id,state_primitive_id,harmonic_freq_hz,formed_period_id,formed_period_index,stability_status
boron_nitrogen,server_default::boron_nitrogen::boron_nitrogen_pocket_0001,server_default::boron_nitrogen::boron_nitrogen_b11_lowland_coast,SOLID,415.35461366978495,745.9293212890625,0.18375945248105524,H|NH3|N|B|Al|Mg,DEEP_TRENCH_SHIELDED_SOLVENT_CAVITY,0.8295944974481617,-32.34375,156.09374999999997,-11153.992715330007,2679,abyssal,deep_trench,N2H4,LIQUID_POLAR,30001.48225529919,boron_nitrogen_eon_03_complex_biosphere_era_03_period_02,12,STABLE_CANDIDATE
```

### One Eon → Era → Period branch

```json
{
  "eon": {
    "world_id": "boron_nitrogen",
    "node_id": "boron_nitrogen_eon_02_prebiotic_synthesis",
    "level": "EON",
    "parent_id": "",
    "order_index": "1",
    "slot_id": "PREBIOTIC_SYNTHESIS",
    "archetype_id": "ARCHEAN_CHEMOGENESIS",
    "name": "Archean Polymer Chemogenesis Eon",
    "start_myr_bp": "2028.0049449665598",
    "end_myr_bp": "861.1573498963767",
    "duration_myr": "1166.8475950701832",
    "biotic_allowed": "False",
    "biotic_realized": "False",
    "redox_marker": "WEAKLY_REDUCING",
    "catalytic_marker": "AUTOCATALYTIC_NETWORKS",
    "redox_score": "1.0",
    "catalytic_score": "1.0",
    "boundary_class_at_end": "EON",
    "boundary_event_id": "",
    "is_current": "False",
    "global_temp_mean_K": "336.04635744498074",
    "solvent_level_m": "2228.1152617808907"
  },
  "era": {
    "world_id": "boron_nitrogen",
    "node_id": "boron_nitrogen_eon_02_prebiotic_synthesis_era_01",
    "level": "ERA",
    "parent_id": "boron_nitrogen_eon_02_prebiotic_synthesis",
    "order_index": "0",
    "slot_id": "PREBIOTIC_SYNTHESIS",
    "archetype_id": "ARCHEAN_CHEMOGENESIS",
    "name": "Archean Polymer Chemogenesis Eon \u2014 Era 1",
    "start_myr_bp": "2028.0049449665598",
    "end_myr_bp": "1639.055746609832",
    "duration_myr": "388.9491983567277",
    "biotic_allowed": "False",
    "biotic_realized": "False",
    "redox_marker": "WEAKLY_REDUCING",
    "catalytic_marker": "AUTOCATALYTIC_NETWORKS",
    "redox_score": "1.0",
    "catalytic_score": "1.0",
    "boundary_class_at_end": "ERA",
    "boundary_event_id": "",
    "is_current": "False",
    "global_temp_mean_K": "336.04635744498074",
    "solvent_level_m": "2228.1152617808907"
  },
  "period": {
    "world_id": "boron_nitrogen",
    "node_id": "boron_nitrogen_eon_02_prebiotic_synthesis_era_01_period_01",
    "level": "PERIOD",
    "parent_id": "boron_nitrogen_eon_02_prebiotic_synthesis_era_01",
    "order_index": "0",
    "slot_id": "PREBIOTIC_SYNTHESIS",
    "archetype_id": "ARCHEAN_CHEMOGENESIS",
    "name": "Archean Polymer Chemogenesis Eon \u2014 Period 1",
    "start_myr_bp": "2028.0049449665598",
    "end_myr_bp": "1728.0049449665598",
    "duration_myr": "300.0",
    "biotic_allowed": "False",
    "biotic_realized": "False",
    "redox_marker": "WEAKLY_REDUCING",
    "catalytic_marker": "AUTOCATALYTIC_NETWORKS",
    "redox_score": "1.0",
    "catalytic_score": "1.0",
    "boundary_class_at_end": "PERIOD",
    "boundary_event_id": "boron_nitrogen_event_002",
    "is_current": "False",
    "global_temp_mean_K": "336.04635744498074",
    "solvent_level_m": "2228.1152617808907"
  }
}
```

### Three sample rows from each legacy CSV

**`biomes_summary.csv`**
```csv
world_id,biome_id,relief_archetype,lat_deg,lon_deg,elevation_m,local_pressure_atm,temp_night_min_K,temp_day_peak_K,day_length_hours,mountain_shadow_factor,dominant_cycle_mechanism,cycle_frequency_hz_norm,energy_ceiling,stability_index,viable_backbone_count,biome_name_tag,vertical_layer,primary_stratum,area_km2,elevation_min_m,elevation_max_m,temp_mean_K,temp_swing_K,solvent_id,medium_state,state_primitive_id,solvent_depth_ratio,solvent_volatility,radiation_flux,hazard_index,realm_bleed,carrying_capacity_scalar,top_polymer_id,viable_pair_count,biotic_viable,local_abundances_json
boron_nitrogen,server_default::boron_nitrogen::boron_nitrogen_b01_mountain_ridge,MOUNTAIN_RIDGE,-57.65625000000001,99.84375000000001,8097.90403633504,30.896393581787407,275.3075543649881,312.2563372875435,8.87608242615116,0.05452316879505197,ELECTROMAGNETIC,1.0,0.13539750761400093,0.8478618887818555,3,ALPINE_RIDGE_MOUNTAIN_RIDGE,SURFACE,alpine_ridge,39183877.78104493,-11153.992715330007,12083.492108274177,293.78194582626577,36.94878292255538,N2H4,LIQUID,SUPERCRITICAL,0.09043203872798819,0.03135150679138196,0.5492481801408251,0.19831468589730045,0.0928715937347184,0.12492496669983631,BORANE_NITRIDE_POLYMER,3,True,{"Al":0.1875,"Ar":0.0,"B":0.6050000000000001,"C":0.0,"CH4":0.0,"CO2":0.0,"Fe":0.0,"Ga":0.0,"H":0.8,"H2O":0.0,"H2S":0.0,"H2SO4":0.0,"HF":0.03,"He":0.0,"Hg":0.0,"Mg":0.15,"N":0.75,"N2H4":0.25,"NH3":0.8,"O":0.0,"P":0.0,"S":0.0,"Si":0.0,"SiH4":0.0,"Ti":0.0,"Xe":0.0}
boron_nitrogen,server_default::boron_nitrogen::boron_nitrogen_b02_deep_trench_basin,DEEP_TRENCH_BASIN,57.65625000000001,-80.15625,-1220.0054334235783,291.62450725735414,343.72041045590845,368.3663917386849,19.123917573848843,0.06577809670517512,ELECTROMAGNETIC,1.0,0.12274464651859099,0.8933036961425334,3,ABYSSAL_DEEP_TRENCH_BASIN,SURFACE,abyssal,38679135.095177844,-11153.992715330007,5728.023016240679,356.0434010972967,24.64598128277646,N2H4,LIQUID,SUPERCRITICAL,0.8959610339081644,0.0034173487701784702,0.4877447614658984,0.11296875929455492,0.18785057654631798,0.1233157598832911,BORANE_NITRIDE_POLYMER,3,True,{"Al":0.15,"Ar":0.0,"B":0.55,"C":0.0,"CH4":0.0,"CO2":0.0,"Fe":0.0,"Ga":0.0,"H":0.9199999999999999,"H2O":0.0,"H2S":0.0,"H2SO4":0.0,"HF":0.03,"He":0.0,"Hg":0.0,"Mg":0.15,"N":0.8999999999999999,"N2H4":0.25,"NH3":0.9199999999999999,"O":0.0,"P":0.0,"S":0.0,"Si":0.0,"SiH4":0.0,"Ti":0.0,"Xe":0.0}
boron_nitrogen,server_default::boron_nitrogen::boron_nitrogen_b03_mountain_ridge,MOUNTAIN_RIDGE,-40.78125,-88.59375,6651.033935127115,4.2048856716664,285.16331951687516,318.95375460954966,11.312210384233047,0.04409249517503027,ELECTROMAGNETIC,1.0,0.13352061177772634,0.8540741820004432,2,ALPINE_RIDGE_MOUNTAIN_RIDGE,SURFACE,alpine_ridge,61632978.61430741,-2013.9721402180442,12083.492108274177,302.0585370632124,33.7904350926745,N2H4,LIQUID,GAS_AEROSOL,0.007580426222068838,0.1921271787858194,0.5500118316122725,0.19334150712438758,0.0836971449700925,0.19649657555661024,BORANE_NITRIDE_POLYMER,2,True,{"Al":0.1875,"Ar":0.0,"B":0.6050000000000001,"C":0.0,"CH4":0.0,"CO2":0.0,"Fe":0.0,"Ga":0.0,"H":0.8,"H2O":0.0,"H2S":0.0,"H2SO4":0.0,"HF":0.03,"He":0.0,"Hg":0.0,"Mg":0.15,"N":0.75,"N2H4":0.25,"NH3":0.8,"O":0.0,"P":0.0,"S":0.0,"Si":0.0,"SiH4":0.0,"Ti":0.0,"Xe":0.0}
```

**`biome_adjacency.csv`**
```csv
world_id,from_biome_id,to_biome_id,elevation_delta_m,temp_delta_K,pressure_delta_atm,barrier_difficulty_norm,migration_corridor_type,adjacency_kind,shared_border_km,footprint_overlap_km2,pass_slope_deg,corridor_state,pass_lat_deg,pass_lon_deg
boron_nitrogen,server_default::boron_nitrogen::boron_nitrogen_b01_mountain_ridge,server_default::boron_nitrogen::boron_nitrogen_b05_lowland_coast,-5850.900817627027,35.363830570487835,100.38280658966599,0.3596600640931262,LAND_BRIDGE,SHARED_BORDER,5024.84031883428,0.0,0.0,RESTRICTED,-66.09375,167.34375
boron_nitrogen,server_default::boron_nitrogen::boron_nitrogen_b05_lowland_coast,server_default::boron_nitrogen::boron_nitrogen_b01_mountain_ridge,5850.900817627027,-35.363830570487835,-100.38280658966599,0.3596600640931262,LAND_BRIDGE,SHARED_BORDER,5024.84031883428,0.0,0.0,RESTRICTED,-66.09375,167.34375
boron_nitrogen,server_default::boron_nitrogen::boron_nitrogen_b01_mountain_ridge,server_default::boron_nitrogen::boron_nitrogen_b07_deep_trench_basin,-17643.355841578043,53.01799452663079,197.12177964423554,0.48922567264566497,LAND_BRIDGE,SHARED_BORDER,5254.822783176489,0.0,0.0075884374387315935,RESTRICTED,-54.84375,43.59375000000001
```

**`unique_pockets.csv`**
```csv
world_id,pocket_id,biome_id,realm_level_hint,local_temp_K,local_pressure_atm,em_flux,trace_elements_pipe,habitat_geometry_hint,isolation_shield_score,lat_deg,lon_deg,elevation_m,grid_cell_id,physical_stratum,refugia_type,solvent_id,state_primitive_id,harmonic_freq_hz,formed_period_id,formed_period_index,stability_status
boron_nitrogen,server_default::boron_nitrogen::boron_nitrogen_pocket_0001,server_default::boron_nitrogen::boron_nitrogen_b11_lowland_coast,SOLID,415.35461366978495,745.9293212890625,0.18375945248105524,H|NH3|N|B|Al|Mg,DEEP_TRENCH_SHIELDED_SOLVENT_CAVITY,0.8295944974481617,-32.34375,156.09374999999997,-11153.992715330007,2679,abyssal,deep_trench,N2H4,LIQUID_POLAR,30001.48225529919,boron_nitrogen_eon_03_complex_biosphere_era_03_period_02,12,STABLE_CANDIDATE
boron_nitrogen,server_default::boron_nitrogen::boron_nitrogen_pocket_0002,server_default::boron_nitrogen::boron_nitrogen_b04_deep_trench_basin,SOLID,415.35461366978495,745.9293212890625,0.18375945248105524,H|NH3|N|B|Al|Mg,DEEP_TRENCH_SHIELDED_SOLVENT_CAVITY,0.8295944974481617,32.34374999999999,63.281249999999986,-11153.992715330007,5590,abyssal,deep_trench,N2H4,LIQUID_POLAR,30001.474713239946,boron_nitrogen_eon_03_complex_biosphere_era_03_period_02,12,STABLE_CANDIDATE
boron_nitrogen,server_default::boron_nitrogen::boron_nitrogen_pocket_0003,server_default::boron_nitrogen::boron_nitrogen_b04_deep_trench_basin,SOLID,414.30854573196734,745.9293212890625,0.18375945248105524,H|NH3|N|B|Al|Mg,DEEP_TRENCH_SHIELDED_SOLVENT_CAVITY,0.8294515029251134,35.15624999999999,60.46875,-11153.992715330007,5717,abyssal,deep_trench,N2H4,LIQUID_POLAR,30001.146612256423,boron_nitrogen_eon_03_complex_biosphere_era_03_period_02,12,STABLE_CANDIDATE
```