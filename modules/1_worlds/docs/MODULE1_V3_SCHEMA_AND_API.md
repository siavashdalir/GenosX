# MODULE 1 v3.0 schema and API reference

## Identity and units

- World folder: `outputs/module1/<world_id>/`. All CSV rows begin with `world_id` so batch files can be safely scoped.
- Biome and pocket IDs: `server_id::world_id::local_suffix`; consumers should treat IDs as opaque strings and join on `(world_id, biome_id)` or `(world_id, pocket_id)`.
- Temperature: kelvin (K); pressure: atmospheres (atm); elevation/depth: metres; area: km²; gravity: Earth-g; angles: degrees; duration: Myr; frequencies: Hz; normalized scalar factors: [0,1] unless explicitly stated.
- Grid indices are cell-centered `[latitude_row, longitude_column]`, with latitude south→north, longitude west→east and periodic longitude wrap. `-1` marks an absent overlay/flow/basin index where applicable.

## Output bundle

| File | Role |
|---|---|
| `world_state.json` | Canonical world/biome hierarchy and consumer metadata; schema_version 3.0. |
| `biomes_summary.csv` | v1-compatible biome summary; exact legacy columns first, then v3 spatial/environment columns. |
| `biome_adjacency.csv` | Directed reciprocal shared-border graph plus vertical-overlap edges and corridor state. |
| `unique_pockets.csv` | Reconstructable solvent-pocket candidate rows; v1-compatible columns first. |
| `world_shape_spec.json` | Planet shape, grid extent, relief, tectonic regime and hydrologic coverage summary. |
| `world_geography_grid.npz` | Typed numerical grid arrays; no Python object arrays. |
| `grid_manifest.json` | Grid shape, coordinate/neighbor conventions, per-array dtype/units/sentinel/checksum. |
| `biome_index_legend.json` | Grid index to stable biome ID lookup. |
| `tectonic_plates.csv` | Plate geometry/kinematics summaries. |
| `tectonic_boundaries.csv` | Boundary type, length, kinematic rates and stress proxy. |
| `hydrology_basins.csv` | Solvent basin area, volume, depth, outlet and drainage classification. |
| `biome_solvent_pools.csv` | Local elemental pool phases and Module 0 state primitive references. |
| `biome_chemistry_candidates.csv` | Module 0 viability candidates at DAY_PEAK and NIGHT_MIN. |
| `world_geologic_timescale.csv` | Nested Eon/Era/Period nodes and boundary/biotic markers. |
| `perturbation_events.csv` | World-scoped Module 0 perturbation records. |
| `perturbation_biome_effects.csv` | Per-event/per-biome exposure, refugium and stress evaluator results. |
| `biome_period_timeseries.csv` | Per-period environmental state for every biome. |
| `biome_adjacency_periods.csv` | Per-period adjacency/corridor state with cause-event IDs. |
| `pocket_history.csv` | Pocket formation/lifecycle event links. |
| `module1_manifest.json` | Versions, config status, seed/provenance, file hashes, assumptions, contract resolutions, pocket budget and runtime. |
| `planetary_evolution.json` | Reduced-order thermal states, impact events and candidate geological boundaries; chronology uses Myr before present. |

## Planetary evolution chronology

Within `planetary_evolution.json`, every serialized `age_myr` is a lookback age in millions of years before present (Myr BP). Larger values are older; thermal states, impact events and geological boundaries are ordered oldest-to-youngest (descending `age_myr`). `planet_age_myr` is the total modeled age of the planet, not an event timestamp.

The thermal integrator uses a different internal coordinate: `ThermalState.age_myr` is elapsed time forward from formation. The sidecar converts this to `age_myr = planet_age_myr - elapsed_myr_since_formation` at serialization and preserves the forward coordinate separately as `elapsed_myr_since_formation`. Consumers must use `age_myr` for cross-artifact chronology and must not interpret the internal elapsed coordinate as a lookback age.

## Legacy CSV columns (unchanged order)

- `biomes_summary.csv` first columns: `world_id, biome_id, relief_archetype, lat_deg, lon_deg, elevation_m, local_pressure_atm, temp_night_min_K, temp_day_peak_K, day_length_hours, mountain_shadow_factor, dominant_cycle_mechanism, cycle_frequency_hz_norm, energy_ceiling, stability_index, viable_backbone_count`. Appended: `biome_name_tag, vertical_layer, primary_stratum, area_km2, elevation_min_m, elevation_max_m, temp_mean_K, temp_swing_K, solvent_id, medium_state, state_primitive_id, solvent_depth_ratio, solvent_volatility, radiation_flux, hazard_index, realm_bleed, carrying_capacity_scalar, top_polymer_id, viable_pair_count, biotic_viable, local_abundances_json`.
- `biome_adjacency.csv` first columns: `world_id, from_biome_id, to_biome_id, elevation_delta_m, temp_delta_K, pressure_delta_atm, barrier_difficulty_norm, migration_corridor_type`. Appended: `adjacency_kind, shared_border_km, footprint_overlap_km2, pass_slope_deg, corridor_state, pass_lat_deg, pass_lon_deg`.
- `unique_pockets.csv` first columns: `world_id, pocket_id, biome_id, realm_level_hint, local_temp_K, local_pressure_atm, em_flux, trace_elements_pipe, habitat_geometry_hint, isolation_shield_score`. Appended: `lat_deg, lon_deg, elevation_m, grid_cell_id, physical_stratum, refugia_type, solvent_id, state_primitive_id, harmonic_freq_hz, formed_period_id, formed_period_index, stability_status`.

## Additional CSV columns

- `tectonic_plates.csv`: `world_id, plate_id, plate_type, area_fraction, pole_lat_deg, pole_lon_deg, angular_velocity_deg_myr, mean_thickness_km`.
- `tectonic_boundaries.csv`: `world_id, boundary_id, plate_a_id, plate_b_id, boundary_type, length_km, convergence_cm_yr, slip_cm_yr, stress_index`.
- `hydrology_basins.csv`: `world_id, basin_id, solvent_id, basin_type, area_km2, volume_km3, mean_depth_m, outlet_cell_id, drainage_class`.
- `biome_solvent_pools.csv`: `world_id, biome_id, element_id, phase_window, raw_phase, state_primitive_id, pool_abundance, local_temp_K, local_pressure_atm, visual_baseline_ref, special_flags_json`.
- `biome_chemistry_candidates.csv`: `world_id, biome_id, environment_window, rank, polymer_id, solvent_id, solvent_phase, viability_score, backbone_element_ids_json, nerve_signal_velocity_m_s, metabolic_drag_coefficient`.
- `world_geologic_timescale.csv`: `world_id, node_id, level, parent_id, order_index, slot_id, archetype_id, name, start_myr_bp, end_myr_bp, duration_myr, biotic_allowed, biotic_realized, redox_marker, catalytic_marker, redox_score, catalytic_score, boundary_class_at_end, boundary_event_id, is_current, global_temp_mean_K, solvent_level_m`.
- `perturbation_events.csv`: `world_id, event_id, perturbation_id, eon_id, era_id, period_id, start_myr_bp, end_myr_bp, duration_myr, severity, boundary_class, is_boundary_event, affected_strata_json`.
- `perturbation_biome_effects.csv`: `world_id, event_id, biome_id, biome_depth_or_exposure, has_refugia, refugium_type, effective_stress, survival_fraction, connectivity_delta, connectivity_effect, realm_bleed_multiplier`.
- `biome_period_timeseries.csv`: `world_id, timeslice_id, biome_id, exists, temp_day_peak_K, temp_night_min_K, local_pressure_atm, solvent_id, medium_state, solvent_depth_ratio, radiation_flux, hazard_index, solvent_volatility, realm_bleed, viable_backbone_count, top_polymer_id, change_driver, elevation_delta_m, relative_sea_level_delta_m, redox_score, catalytic_score, active_perturbation_ids_json, pocket_count`.
- `biome_adjacency_periods.csv`: `world_id, timeslice_id, from_biome_id, to_biome_id, corridor_state, barrier_difficulty_norm, cause_type, cause_event_ids_json`.
- `pocket_history.csv`: `world_id, pocket_id, history_event, timeslice_id, cause_event_id`.

## `world_state.json` shape

Root keys preserve v1: `schema_version`, `world_id`, `seed`, `world_viability`, `module0_fallback_active`, `planetary_globals`, `biomes`, `emergent_params`; v3 adds `module0_provenance`, `seed_provenance`, `world_shape_spec`, `timescale_summary`, `world_cycle_drivers`, and `contract_warnings`. `schema_version` is `3.0`; production fallback must be false.

Every biome retains nested consumer-facing objects:
- `coordinates`: `lat_deg`, `lon_deg`, `elevation_m`.
- `microclimate`: `local_pressure_atm`, `day_length_hours`, `night_length_hours`, `temperature_K`, `temp_day_peak_K`, `temp_night_min_K`, `temp_seasonal_swing_K`, `mountain_shadow_factor`, `uv_shielding_factor`, `cloud_condensation_index`.
- `cycle_driver`: dominant mechanism and four independent cycle channel amplitudes, frequency, energy ceiling, stability index.
- `terrain_physics`: `erosion_rate`, `wind_shear`, `dominant_surface_fluid_density`, `spire_formation_index`.
- `solvent_pools[]`, `common_exotic_pools[]` (all six Realm levels), `chemical_viability_precheck`, `emergent_params`.
- v3 adds `vertical_layer`, `primary_stratum`, `physical_strata`, `area_km2`, `local_abundances`, `env_profile`, `viability_ranked_backbones`, and detailed spatial/chemical descriptors.

`env_profile` is exactly seven keys: `temp_swing_K`, `pressure_atm`, `radiation_flux`, `hazard_index`, `solvent_volatility`, `realm_bleed`, `medium_state`. It is validated by the actual Module 0 0D passive-survival evaluator for each biome.

## Important field semantics

- `mountain_shadow_factor`: ridge-shadow attenuation fraction, clipped to [0,0.85].
- `uv_shielding_factor`: UV shielding fraction, clipped to [0,0.99].
- `viable_backbone_count`: number of distinct `(polymer_id, solvent_id)` candidate pairs returned over the union of DAY_PEAK and NIGHT_MIN windows.
- `trace_elements_pipe`: pipe-separated local non-solvent IDs whose local abundance exceeds the pocket trace threshold, ranked by abundance; maximum ten entries.
- `migration_corridor_type`: opaque category label; consumer must use the appended `adjacency_kind`, `shared_border_km`, `footprint_overlap_km2` and `corridor_state` for physical interpretation.
- `realm_level_hint`: one computed pocket classification. It is not a claim that all six Realm types have pockets in every world; all six layers are represented in each biome common-pool contract.
- `world_viability`: `VIABLE_LIFE`, `STERILE_WORLD` or `NUDGED_VIABLE`.

## Grid arrays

`world_geography_grid.npz` currently emits:
`cell_id`, `lat_deg`, `lon_deg`, `cell_area_km2`, `elevation_m`, `plate_id_map`, `boundary_type_map`, `biome_index_map`, `atmosphere_biome_index_map`, `subsurface_biome_index_map`, `solvent_mask`, `solvent_depth_m`, `flow_direction_map`, `river_flux_map`, `basin_id_map`, `moisture_flux_map`, `geothermal_flux_map`, `shadow_map`, `wind_shear_map`, `erosion_rate_map`, `radiation_flux_map`, `uv_shield_map`, `temp_day_map`, `temp_night_map`, `pressure_map`, `hydrostatic_pressure_atm_map`, `environment_pressure_atm_map`.

`cell_area_km2` sums to the full spherical area within relative tolerance 1e-6. `flow_direction_map` stores flattened downstream cell IDs; `-1` marks outlets. The overlay index maps use `-1` where no overlay is defined. Array units/checksums are recorded in `grid_manifest.json`. `radiation_flux_map`, `wind_shear_map`, `erosion_rate_map`, `uv_shield_map` and `shadow_map` are normalized/model proxy fields, not SI flux or erosion-rate measurements.

## Python API

```python
from module1_world_engine import WorldGenerationConfig, generate_world, generate_many, validate_world_output

result = generate_world(
    config_dict,
    "outputs/module1/earth_prime",
    module0_data_dir="/path/to/module0_v3/data",
    module0_archive_path="/path/to/module0_v3_final_hybrid.zip",  # optional, used for SHA-256 provenance
)
validation = validate_world_output("outputs/module1/earth_prime")
```

`generate_many(configs, output_root, *, module0_data_dir, module0_archive_path=None, grid_override=None)` loads the strict Module 0 snapshot once and gives each world independent deterministic substreams. `generate_world(config, output_dir, *, snapshot=None, module0_data_dir=None, module0_archive_path=None, grid_override=None)` requires a live data directory in the production path; `snapshot` is retained for internal/test reuse and must already be the valid live snapshot. `validate_world_output(path)` checks the serialized cross-file contract and geometric/history invariants.

**Production gate:** the public `generate_world(...)` and `generate_many(...)` entry points require `production_approval` and `expected_commit_sha` arguments containing an independently issued signed attestation bound to the exact reviewed commit. Calls without valid approval fail closed. The CLI exposes this boundary as `--approval-file` and `--expected-commit-sha`. Output paths must be outside the repository checkout. The minimal example above documents the data API shape only; it is not an executable production invocation without those approval arguments.

## CLI

```bash
python -m pip install -e ".[dev,kepler-dr25]"
export PYTHONPATH=/path/to/module0_release:$PYTHONPATH
module1-world-engine generate --config fixtures/six_worlds/earth_prime.json --output outputs/module1/earth_prime --module0-data-dir /path/to/module0_release/data --module0-archive /path/to/module0_v3_final_hybrid.zip
module1-world-engine generate-many --configs fixtures/six_worlds --output-root outputs/module1 --module0-data-dir /path/to/module0_release/data --module0-archive /path/to/module0_v3_final_hybrid.zip
module1-world-engine validate --world-dir outputs/module1/earth_prime
```