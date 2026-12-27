# MODULE 1 v3.0 implementation plan and completed architecture audit

## Authority and inputs

`PROMPT_Module1_v3_FINAL.md` is the controlling build contract. The 1,295-line `PROMPT_Module1_v3.0_IMPLEMENTATION(1).md` is supplemental; conflicts are resolved in favor of the FINAL prompt and are recorded in every generated manifest. `pipeline_handout.md` governs the wider game/pipeline intent. The Module 0 release archive, manifest and real example output are authoritative for upstream IDs, values and evaluator behavior. The legacy Earth ZIP is used only to preserve v1 serialization compatibility.

The supplied Module 0 archive SHA-256 is `746f433c3ad979bc1094df8d2cc33226b2850fb72380766841f78d919b3d0191`; it matches the specified release. Strict live snapshot state is `ready_immutable`, fallback-free and warning-free. Module 0 schema versions are 0A.3.0, 0B.3.0, 0C.3.0, 0D.1.0, 0E.3.0 and 0F.1.0. The Module 0 release's own tests ran as 93 passed, 1 documented optional integration test skipped.

## Existing Module 1 architecture

The supplied Module 1 source archive contained 12 Python files (legacy `engine`, `models`, `m0_adapter`, `planetary_solver`, `topography_engine`, `cycle_engine`, `niche_allocator`, `pool_resolver`, `viability_gate`, `serializer`, `guards`, package initializer). It did not contain a test suite, CLI or project packaging metadata. The v1 Earth archive contained only four outputs: `world_state.json`, `biomes_summary.csv`, `biome_adjacency.csv` and `unique_pockets.csv`. It represented six scattered elevation samples rather than a connected global surface grid. The legacy implementation's M0 adapter was permissive (`strict=False`); the v3 production path does not use that fallback.

The existing v1 Python files and public `WorldEngine`/model imports are retained. v3 is added as `v3_engine.py`, `seeds.py`, `cli.py`, tests and `pyproject.toml`; the package initializer exports both legacy and v3 APIs.

## Inspection questions answered

1. **`available_element_abundances` scale and missing IDs:** Module 0A's shipped abundance table is on a normalized 0–1 basis. If Module 1 passes `None`, Module 0's cosmic-abundance basis is used. If Module 1 passes an explicit local abundance mapping, omitted IDs are treated as zero, not cosmic abundance. Module 1's local enrichment can only change a supplied, non-zero element; it does not invent absent inventory.
2. **v1 field encodings:** `biome_id` sample: `earth_prime_b01_deep_trench_basin`; v3 uses `server_id::world_id::legacy_suffix`. `pocket_id` sample: `earth_prime_pocket_001`; v3 uses `server_id::world_id::world_pocket_0001`. `trace_elements_pipe` is a pipe-separated element/formula list, e.g. `C|CO2|H|H2O`. Sample corridor values include `STEEP_OROGENIC_PASS` and `COASTAL_GRADIENT`; v3 emits physically classified shared-border corridors such as `MOUNTAIN_PASS`, `COASTAL_CORRIDOR`, `LAND_BRIDGE`, and `CLOSED_PHYSICAL_PASS`, plus `VERTICAL_COLUMN` only for overlays. Sample pocket geometry values include `SHIELDED_BASIN_CAVE`, `TIDAL_GEODE_POOL`, and `SUBSURFACE_GEODE`; v3 describes the computed refugium geometry in `habitat_geometry_hint`. `world_viability` is a string enum; v3 emits the consumer-accepted `VIABLE_LIFE`, `STERILE_WORLD`, or `NUDGED_VIABLE`.
3. **Numerical factors:** `mountain_shadow_factor` is a normalized [0,1] ridge-shadow attenuation fraction (the current proxy is capped at 0.85). `uv_shielding_factor` is a normalized [0,1] shielding fraction (the current formula is capped at 0.99). `viable_backbone_count` counts distinct `(polymer_id, solvent_id)` pairs in the union of the returned DAY_PEAK and NIGHT_MIN candidates; a pair viable in both windows is not counted twice. It is not the raw number of evaluator rows.
4. **Downstream read contracts:** Module 2's unmodified `Module1BundleAdapter` requires the v1 root keys plus the 8 planetary-global fields, the nested biome coordinates/microclimate/cycle-driver/terrain-physics/chemical-precheck objects, the six Realm common-pool rows, and the first 16 columns of `biomes_summary.csv`, the eight legacy adjacency columns, and the ten legacy unique-pocket columns. It validates referenced IDs and tolerates appended columns. It has no six-biome or four-pocket assumption. Module 3A's unmodified `load_world_inputs` reads Module 1's `world_state.json` and world-scoped `biomes_summary.csv`, then joins Module 2's `world_realm_pair.json`, `biome_chemistries.csv` and `unique_solvent_registry.csv` on `world_id` and `biome_id`. The Module 3A input loader passed all six worlds. The full Module 3A evolutionary engine is independently blocked by its own Module 0 adapter, documented in the report.
5. **Sterile representation:** `world_viability="STERILE_WORLD"`; `biotic_realized=false` in every timeline node; biome `biotic_viable=false`; chemical prechecks may be empty. Module 2's sterile passthrough succeeded for both supplied sterile worlds. Nyx correctly has zero unique solvent recipes.

## v3 files added or changed

- `src/module1_world_engine/v3_engine.py`: strict M0 bootstrap, physics, geospatial grid, tectonics, hydrology, climate, local geochemistry, biome partition and shared-border graph, timeline/perturbations, pockets, serialization and output validation.
- `src/module1_world_engine/seeds.py`: hash-derived independent deterministic seed streams.
- `src/module1_world_engine/cli.py`: `generate`, `generate-many`, and `validate` commands.
- `src/module1_world_engine/__init__.py`: legacy and v3 exports.
- `pyproject.toml`: install metadata, NumPy dependency, pytest extra and CLI entry point.
- `tests/conftest.py`, `tests/test_v3_engine.py`: live Module 0 fixture loading and v3 regression/integration checks.
- `fixtures/six_worlds/*.json`: compact reference configs, not full terrain data.

## Physical and deterministic design

- Grid: 96×192 default, 64×128 reference integration artifacts. Spherical cell-centered grid; area weights sum to `4πR²`; longitude is periodic and latitude is not. Surface regions are connected multi-source geodesic growth regions; overlays are independently connected footprints.
- Seed tree: SHA-256 derivation from root seed → server/system → world/planet → named streams (`orbit`, `interior`, `plates`, `relief`, `hydrology`, `climate`, `geochemistry`, `biomes`, `history`, `events`, `pockets`). Generation order and pocket budget do not alter terrain streams.
- Physics: Newtonian surface gravity and escape velocity; radiative-equilibrium temperature; a documented, compact grey-greenhouse response; barometric pressure with a scale-height proxy; a normalized magnetic/internal-heating model; rotational/oblate/tri-axial descriptors and multi-moon tide aggregation.
- Geology: plate identities use seeded spherical rotation poles, relative local velocities classify boundary type; relief combines broad spherical components, smoothed seeded noise, boundary uplift/rift signatures, crustal contrast and crater perturbations.
- Hydrology: selected solvent candidates are limited to Module 0 solvent elements present in the supplied normalized inventory; phase tests use the real Module 0 evaluator and a provisional hydrostatic column. The final wet mask is strictly phase-filtered; submerged cells receive `ρgh` over atmospheric pressure exactly once. A priority-flood drainage network emits flow, basins and river flux.
- Climate: local pressure, latitude/illumination, axial tilt, bounded lapse, thermal inertia, diurnal/seasonal proxies, radiation, UV shielding, ridge shadow and wind fields. Erosion/wind/shadow/radiation/UV maps are exported for terrain compilation. This is a game-scale proxy, not a coupled general circulation model.
- Geochemistry: Module 0's `discover_viable_chemical_backbones` is called at DAY_PEAK and NIGHT_MIN with the local abundance map. All returned pairs and evaluator data are preserved. Enrichment depends on local geology and can only enrich supplied non-zero IDs. All six Module 0 Realm levels are evaluated into per-biome common-pool records.
- History: constrained bottom-up sampling guarantees period→era→eon duration sums, obeys slot/archetype duration intersections and host-star age. Accretion has no child eras; mandatory slots are structural, and a sterile world never realizes biotic history. Events are evaluated through the Module 0 perturbation evaluator. Boundary events affect younger timeslices, not the interval ending at that boundary; current-period records are a clean present baseline.
- Pockets: candidates are selected from real solvent-phase cells using shielding/refugia metrics; no quota padding. Each record has coordinates, cell ID, solvent/state, traces, frequency, refugium, history and identity uniqueness fields.

## Contract resolutions

1. `ACCRETION_ABIOTIC` has no Eras even though its archetype describes eras: the slot's `era_bearing=false` rule wins.
2. `COMPLEX_BIOSPHERE` and three structural Eons can exist on a sterile world; `biotic_allowed` is permission, not a declaration. `biotic_realized=false` is enforced.
3. Conflicting supplemental output file names are resolved using `PROMPT_Module1_v3_FINAL.md`: `world_geography_grid.npz` and `grid_manifest.json`.
4. The v1 base columns are retained first and exactly; new fields are appended. v3 IDs are globally namespaced as `server::world::suffix` while the legacy suffix remains readable.

## Test strategy and results

`pytest -q` uses the actual extracted Module 0 registry. The final suite is 15 passed. It validates six-world output schemas, connected regions, reciprocal shared-border adjacency, connected surface graph, grid area and index consistency, history hierarchy and duration sums, clean current-period state, six Realm layers, all eight perturbation IDs, sterile gates, corridor openings/closures, Earth sanity, deterministic output, pocket-budget terrain independence, bounded `require_life` behavior and multi-moon/tidal locking. The suite is run at 64×128. A separate 96×192 `earth_prime` generation and output-validator run passed.

Module 2's unmodified pipeline consumed all six final worlds. Module 3A's unmodified input loader consumed all six M1+M2 bundles. Module 3A's full evolutionary engine did not complete: its own `m0_adapter._to_mapping` calls `dataclasses.asdict()` on a dataclass containing a `mappingproxy`, raising `TypeError: cannot pickle 'mappingproxy' object`. This lies in Module 3A, and no Module 3A source was modified. See `MODULE1_V3_REPORT.md`.