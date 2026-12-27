# Module 1 — Independent Technical Review Brief

**Purpose of this document:** give an independent LLM or technical reviewer a reliable entry point to understand GenosX Module 1, its scientific purpose, architecture, data contracts, execution flow, evidence, limitations and the separate EV-01/EV-02 extension. This is a review brief, not a replacement for source code or the detailed operating guide.

## 1. Review objective and reading rules

The reviewer should assess whether Module 1 is conceptually coherent, technically maintainable, scientifically defensible for its stated fidelity level, reproducible, auditable and correctly integrated with the surrounding GenosX modules.

The reviewer must inspect the live repository source, tests, fixtures, manifests and linked documentation before reaching conclusions. Treat this document as an index and explanation, not as proof that a claim is implemented. Distinguish:

- implemented behavior visible in source;
- behavior covered by tests;
- historical generated reference artifacts;
- planned or proposed behavior;
- assumptions and approximations;
- outputs that have actually been generated from outputs that a runner could generate.

Do not silently resolve contradictions by guessing. Report the file, function, schema or test that supports each material finding. Do not change code or generate production outputs as part of the review.

## 2. Two Module 1 source states — do not conflate them

There are two related but distinct implementation states in the repository.

### A. Active release: Module 1 v3.1.0 Final Hybrid

- Repository: `siavashdalir/GenosX`
- Active branch: `main`
- Main tip recorded for this documentation review: `c4597a40a3c46de797f6b6d30317b099157f3d48`
- Module manifest: `modules/1_worlds/module.mf`
- Package: `modules/1_worlds/code/module1_world_engine/`
- Release identifier: `v3.1.0-final-hybrid`

This is the active canonical-world generator. It converts a canonical planetary scenario and the strict Module 0 scientific registry into a spatially and temporally structured abiotic world bundle. It is the basis for the six canonical reference worlds described below.

### B. Separate development extension: EV-01 / EV-02 stellar-system ensemble

- Branch: `feat/module1-ensemble-validation`
- Latest inspected commit for this review: `124e50ea5ec95893ab82ebfdc9638d131ffce2eb`
- Successful GitHub Actions run associated with that commit: [Module 1 validation run 52119325800](https://github.com/siavashdalir/GenosX/actions/runs/52119325800)

This branch adds stellar-system population synthesis, a lightweight sky catalogue, system-level generation orchestration, planetary thermal/impact history and conservation-oriented EV-02 audit functions. It is not merged into `main` and must not be described as part of the active v3.1.0 release.

The CI success establishes the reported code/test validation for that branch. It does **not** establish that the full intended population, all six canonical production systems, all planetary histories, all environment handoffs or a batch EV-02 audit report have been generated. Those production outputs remain a separate execution gate.

## 3. What Module 1 is for

Module 1 is the planetary/world-environment foundation of GenosX. It establishes the abiotic conditions in which later chemical and biological processes may be evaluated.

Its responsibilities include:

1. derive planetary physical fundamentals from the scenario configuration;
2. construct a spherical, cell-based surface and tectonic geography;
3. calculate game-scale climate and environmental fields;
4. resolve solvent/hydrology behavior using supplied inventory and Module 0 state rules;
5. derive connected surface biomes and supported atmospheric/subsurface overlays;
6. evaluate local geochemical candidates without inventing missing elemental inventory;
7. apply the explicit abiotic-to-biotic environmental gate;
8. build geological chronology and environmental perturbation records;
9. select physical niche/pocket candidates backed by actual grid cells;
10. serialize a reproducible output bundle with provenance, assumptions, seeds and checksums.

Module 1 does **not** create organisms, populations, lineages, ecosystems or evolutionary abilities. A `VIABLE_LIFE` or `NUDGED_VIABLE` status means that the configured environmental gate passed; it is not evidence that life has emerged. Abiogenesis and evolution belong downstream.

## 4. Position in the GenosX pipeline

```text
Module 0 — immutable scientific registry
       |
       v
Module 1 — planetary/world environment generation
       |
       +--> world state, spatial grids, biomes, chemistry candidates,
       |    solvent pools, geological timeline, perturbation history,
       |    physical niche/pocket candidates and provenance
       |
       +----------------------+
       |                      |
       v                      v
Module 2 — chemistry       Module 3A — life/evolution
and realm generation       (also consumes Module 2 outputs)
       |                      |
       +----------------------+
                  |
                  v
             Module 3B — lore/content layer
```

The repository's cross-module ownership map is `integrations/module_flow.mf`. Adapters belong to the module that owns the boundary; the flow manifest maps the direction and responsibility but is not a second implementation of those adapters.

### Module 0 dependency

Module 0 is a required sibling module, not a local mock or copied dataset. Module 1 production generation must load `Module0Registry.require_live_snapshot()`. The snapshot must be:

- `state == "ready_immutable"`
- `any_fallback == False`
- `cross_ref_warnings == []`

The current Module 1 provenance check also enforces the expected Module 0 schema versions. Missing elemental identifiers remain absent/zero. Module 1 must not insert generic background rock chemistry, catalysts, polymers or solvents to force a scenario through a viability gate.

## 5. Active v3.1.0 architecture

The active implementation is organized into domain subsystems under `modules/1_worlds/code/module1_world_engine/`. The public compatibility surface remains `v3_engine.py`; the actual orchestration is in `worldgen.py`.

| Area | Responsibility |
|---|---|
| `_shared.py` | Shared configuration/data structures, constants, deterministic seed/provenance helpers, serialization helpers and shared utility functions |
| `planetary/` | Planetary physical calculations and derived global parameters |
| `surface_grid/` | Spherical grid construction, geometry, cell identity and neighbor topology |
| `climate/` | Spatial climate/radiation/temperature/pressure-related fields and environmental drivers |
| `hydrology/` | Solvent selection, phase stability, coverage/depth, drainage and hydrostatic effects |
| `geochemistry/` | Local abundance resolution, chemical candidate ranking, cycles and viability evidence |
| `biomes/` | Connected biome partitioning, biome profiles, overlays and adjacency |
| `geology/` | Eon/Era/Period chronology and period-indexed environmental/perturbation records |
| `pockets/` | Physical niche/pocket candidate selection from qualifying grid cells |
| `serialization/` | Canonical world bundle, manifests, tables, grids and provenance output |
| `worldgen.py` | End-to-end generation order, strict registry bootstrap, bounded viability nudging, atomic output promotion and output validation |
| `v3_engine.py` | Compatibility facade preserving the established v3 API and selected private test hooks |
| `cli.py` | Command-line interface, including batch generation and output validation |

The table describes subsystem ownership, not a promise that every subsystem is a physically complete scientific solver. Inspect the source and the assumptions recorded in each output manifest.

### Generation sequence

The high-level execution sequence in `worldgen.generate_world` is:

1. parse and validate the world configuration;
2. load and validate the immutable live Module 0 snapshot;
3. derive deterministic subsystem seed streams and provenance;
4. calculate planetary physical fundamentals;
5. create the spherical surface grid and tectonic geography;
6. calculate climate fields;
7. resolve hydrology/solvent state, then couple selected hydrology effects back into climate/environment fields;
8. derive terrain process fields and connected biomes;
9. evaluate local geochemistry and the abiotic-to-biotic gate;
10. if configured, apply only bounded physical nudges under strict limits; never alter elemental inventory or Module 0;
11. construct geological chronology and perturbation tables;
12. select physical niche/pocket candidates;
13. serialize the complete bundle into a staging directory;
14. validate the staged bundle and atomically promote it to the requested output location.

The output validator checks file presence, schema/provenance flags, biome identity and adjacency integrity, grid arrays and geometry, connected surface partitions, geological hierarchy and durations, sterile-world invariants, physical strata and environment-profile contracts.

## 6. Active v3.1.0 input and output contracts

### Inputs

- Canonical scenario configurations: `modules/1_worlds/fixtures/six_worlds/`
- Required live registry: `modules/0_registry/`
- Configuration includes stable world identity, seed, star/planet parameters, supplied elemental abundances, cycle triggers and optional generation controls.
- The scenario is an input definition; it is not itself a generated world.

### Canonical output bundle

The schema version and exact artifact set are controlled by the implementation and manifest. Principal v3.1.0 artifacts include:

| Artifact | Meaning |
|---|---|
| `world_state.json` | World identity, viability, global physical properties, biome records, seed and provenance summary |
| `world_geography_grid.npz` | Typed cell arrays for geography, terrain, climate, hydrology and environmental fields |
| `grid_manifest.json` | Grid shape, indexing/topology, array names/shapes/dtypes, units, sentinels and checksums |
| `biomes_summary.csv` | Biome-level environment, strata, chemistry candidates and cycle/viability summaries |
| `biome_adjacency.csv` | Present-day biome graph and corridor/shared-border metadata |
| `biome_solvent_pools.csv` | Local solvent/state candidates by biome |
| `biome_chemistry_candidates.csv` | Ranked chemical-backbone candidates by biome/environment window |
| `world_geologic_timescale.csv` | Eon/Era/Period chronology and gate markers |
| `perturbation_events.csv` | Environmental perturbation events |
| `perturbation_biome_effects.csv` | Perturbation effects by biome |
| `biome_period_timeseries.csv` | Biome environmental summaries by geological timeslice |
| `biome_adjacency_periods.csv` | Historical connectivity/corridor state by timeslice |
| `unique_pockets.csv` | Physical niche/refugia candidate records |
| `pocket_history.csv` | Pocket formation/history references |
| `module1_manifest.json` | Configuration, assumptions, software/registry provenance, seeds, checksums and performance |

The NPZ grid is not self-describing enough to be consumed without its grid manifest. Consumers must preserve `world_id`, `biome_id`, array units, dimensions and sentinel conventions.

### Downstream contracts

- **Module 2** consumes Module 1 world/biome context and derives biome chemistry, viable chemical backbones, realm layers and solvent registries.
- **Module 3A** consumes Module 1 world context together with Module 2 chemistry/realm outputs. It is responsible for abiogenesis/life-form simulation, lineages, ecology, populations and evolution.
- Sterile-world status and the absence of realized biotic history must be preserved by downstream consumers.

The repository documents historical Module 2 compatibility as 6/6 for the selected reference worlds and Module 3A input-loader compatibility as 6/6. Those results are not a claim that the full Module 3A evolutionary simulation completed; the documented full simulation attempt was blocked by downstream adapter/evaluator defects. See `docs/LOCAL_VALIDATION.md` and the complete guide for evidence boundaries.

## 7. Canonical six-world reference set

The active release documents these six canonical scenarios:

- `boron_nitrogen`
- `cryogenic_silane`
- `earth_prime`
- `nyx_sterile`
- `siloxane_dense`
- `sulfur_chain`

The selected reference output summary records:

| World | Module 1 gate status | Surface biomes | Total biomes | Eons / Eras / Periods | Pockets |
|---|---|---:|---:|---:|---:|
| Boron/Nitrogen | VIABLE_LIFE | 12 | 16 | 3 / 6 / 12 | 360 |
| Cryogenic Silane | VIABLE_LIFE | 12 | 16 | 3 / 6 / 12 | 360 |
| Earth Prime | STERILE_WORLD | 12 | 16 | 3 / 5 / 12 | 36 |
| Nyx Sterile | STERILE_WORLD | 14 | 16 | 3 / 6 / 12 | 0 |
| Dense Siloxane | VIABLE_LIFE | 12 | 16 | 3 / 6 / 12 | 360 |
| Sulfur Chain | VIABLE_LIFE | 12 | 16 | 3 / 5 / 10 | 360 |

These are generated reference outcomes under the supplied fixtures and registry rules, not observational claims about real planets. In particular, Earth Prime remains sterile because the supplied catalyst inventory is absent; Nyx has no qualifying solvent inventory and produces no physical pockets.

## 8. EV-01 / EV-02 extension architecture (separate branch)

The extension is a separate stellar-system layer around the canonical world generator. It introduces a distinction between a *system population* and the expensive full planetary-world bundles.

### EV-01 — reproducible ensemble and lightweight sky catalogue

Relevant source files on `feat/module1-ensemble-validation`:

| File | Responsibility |
|---|---|
| `ensemble_sizing.py` | Transparent calculator separating full canonical systems from lightweight sky catalogue entries and local impact context |
| `system_generation.py` | Seeded reduced-order disk growth, embryo formation, migration and adjacent mutual-Hill merger screening; planet counts emerge from disk and growth parameters |
| `sky_catalogue.py` | Compact star/system/planet summaries and Keplerian orbital-period estimates; does not run full world generation |
| `seeds.py` | Stable derived seeds for reproducible subsystem and per-planet runs |
| `planet_config_builder.py` | Maps a generated planet/system into a standalone canonical-world configuration |
| `system_runner.py` | Orchestrates generated systems, full world generation per generated planet, history/handoff generation and a batch manifest |
| `life_enabled_handoff.py` | Extracts references to selected canonical life-enabled worlds without duplicating large world/grid payloads |

Important sizing distinction:

- The default calculator with six canonical life-enabled systems and 24 visible systems per sky field returns a planning target of 144 catalogue systems: six full canonical systems plus 138 additional lightweight systems.
- This is a game-presentation/configuration target, not a prediction of astrophysical abundance or a scientifically necessary number of real systems.
- Lightweight catalogue entries carry compact star/disk/planet summaries and explicitly set `full_world_generated: false`.
- Unrelated background stars do not increase impact flux on a canonical target planet. Impact context must be local to the target system or represented as an explicitly modeled dynamical relationship.
- The 144 target must eventually be calibrated against viewing distance, field of view, limiting magnitude and desired sky density.

Planet counts are not fixed by a hard-coded 3–8 range. The current formation implementation rejects legacy `population.planets_min/max` settings. Counts emerge from stellar mass, disk mass/metallicity/solid inventory, radial disk structure, disk lifetime, annulus growth efficiency, migration and merger screening, under the configured numerical resolution limits and a deterministic seed.

### EV-02 — conservation and physical invariants

Relevant source file:

- `ensemble_audit.py`: `audit_system(system, relative_tolerance=1e-9)`

The formation generator emits a `SOLID_MASS_BUDGET` ledger. The audit checks, among other things:

- exactly one solid-mass budget event;
- initial disk solid inventory reconciles with embryo mass plus unaccreted and unprocessed/unresolved solids;
- merger residual is independently recomputed and agrees with the recorded residual;
- disk and surviving planet masses are finite and non-negative;
- each surviving planet has finite positive mass, radius and orbital distance;
- surviving planet orbits are ordered;
- embryo resolution-cap use is surfaced as a limitation rather than hidden.

Tests on the extension branch cover deterministic generation, seed sensitivity, disk inventory effects on emergent counts, rejection of fixed count bounds, mass-ledger accounting and valid zero-planet outcomes. The successful workflow run is test evidence, not a production batch report.

### Per-planet thermal/impact history and downstream handoff

The extension also contains:

- `planetary_history.py`: reduced-order thermal and impact chronology, candidate geological boundaries, full archive `planetary_evolution.json`, and compact `module1_environment_handoff.json`.
- `system_runner.py`: calls the active world generator for each generated planet, then creates the history and handoff artifacts and updates the per-planet manifest.
- `life_enabled_handoff.py`: creates a small index of selected full canonical worlds and artifact references.

The full history is an archive/research record, not the default downstream payload. The compact environment handoff is the intended default downstream contract. It records its field quality and limitations explicitly.

### EV extension scientific limits

The extension is reduced-order, not a full astrophysical simulator:

- Disk growth is a statistical annulus model, not hydrodynamics.
- There is no direct N-body integration; adjacent bodies use a mutual-Hill merger screen.
- Runaway gas accretion, satellite formation, atmospheric escape and long-term dynamical ejection are not solved.
- Mass-radius, atmospheric-pressure and internal-heat values include provisional proxies.
- Disk priors and resulting population distributions require calibration against observed exoplanet populations.
- Planetary thermal history is a lumped heat-budget approximation, not mantle convection.
- Impact rates are Earth-NEO-normalized and extrapolated using target area/focusing plus a configured multiplier.
- Climate, atmosphere loss, tectonics, solvent/volatile cycling and geochemistry are not fully coupled through time. Some environment-handoff fields are explicitly constant proxies or zero placeholders.

These limitations must remain visible in reports and downstream interpretation.

## 9. Verified implementation and output status at review baseline

This section intentionally distinguishes code/test status from generated data status.

| Item | Status at inspected baseline |
|---|---|
| Active v3.1.0 six-world implementation on `main` | Present and documented as active |
| Active v3.1.0 selected six-world reference outputs | Historical selected reference outputs are documented and archived outside Git; do not call them a fresh run |
| EV-01/EV-02 implementation | Present on separate feature branch |
| EV branch CI run 52119325800 | Completed successfully |
| EV-01 sizing result for six canonical systems | A sizing result was generated and archived |
| EV-01 lightweight sky catalogue | A two-system sample exists; the full 138-additional-system catalogue has not been generated |
| Six full canonical system formation runs on the EV branch | Not yet generated as the full intended production batch |
| Full per-planet `planetary_evolution.json` archives for the intended batch | Not yet generated |
| Corresponding real `module1_environment_handoff.json` outputs for the intended batch | Not yet generated |
| Batch-level EV-02 audit report across generated production systems | Not yet generated |
| GitHub Actions artifact for run 52119325800 | No artifact was attached at the last artifact inspection |
| EV extension integrated into active `main` | No; branch remains separate |

A test fixture or in-memory unit-test system is not a production output. A runner's ability to write a file is not proof that the file has been written for the required production population.

## 10. Reproduction and validation entry points

Run commands only after inspecting the current branch, dependencies and Module 0 registry state.

### Active v3.1.0

From the repository root:

```bash
python -m pip install -e '.[dev]'
python -m pip install -e './modules/1_worlds[test]'
export PYTHONPATH="modules/0_registry/code:modules/1_worlds/code"
export MODULE0_DATA_DIR="modules/0_registry/data"
python -m pytest -q modules/1_worlds/tests
```

Generate the six canonical worlds from `modules/1_worlds/`:

```bash
module1-world-engine generate-many \
  --configs fixtures/six_worlds \
  --output-root outputs/module1 \
  --module0-data-dir ../0_registry/data \
  --module0-archive ../0_registry/module0_v3_final_hybrid.zip
```

Validate a generated bundle:

```bash
module1-world-engine validate --world-dir outputs/module1/earth_prime
```

Validate every world and the batch manifest for a production release. Do not infer a full strict validation pass if live Module 0 tests were skipped.

### EV-01 / EV-02

Use the feature branch's own README/configuration and tests after checking out its current tip. The extension branch is not yet part of the active v3.1.0 installation contract. Before production generation, confirm that the live Module 0 data, canonical world inputs, settings, root seeds, output destinations and resource limits are correct. The full EV-02 generation is deliberately outside the scope of this documentation-only review task.

## 11. Primary documentation and evidence map

Read these repository sources in this order:

1. `README.md` — repository/module status and top-level map.
2. `modules/1_worlds/module.mf` — authoritative module purpose, interfaces, artifacts and validation command.
3. `modules/1_worlds/README.md` — concise release entry point.
4. `modules/1_worlds/docs/MODULE1_COMPLETE_GUIDE.md` — detailed operating procedure, inputs, execution order, artifacts, downstream meaning and limitations.
5. `modules/1_worlds/docs/COMPARATIVE_REVIEW.md` — why the final hybrid architecture and key invariants were selected.
6. `modules/1_worlds/docs/LOCAL_VALIDATION.md` — validation provenance and what was or was not freshly rerun.
7. `integrations/module_flow.mf` — cross-module flow and adapter ownership.
8. `modules/0_registry/module.mf` and Module 0 contract/data — upstream scientific registry.
9. Active implementation: `worldgen.py`, `v3_engine.py`, `_shared.py`, subsystem packages, serializers and validators.
10. Active tests and canonical fixtures under `modules/1_worlds/tests/` and `modules/1_worlds/fixtures/six_worlds/`.
11. For EV work only, inspect the exact feature-branch source files listed in Section 8, its tests and its current configuration files.

Useful source links:

- [Repository](https://github.com/siavashdalir/GenosX)
- [Active Module 1 manifest](https://github.com/siavashdalir/GenosX/blob/main/modules/1_worlds/module.mf)
- [Complete Module 1 guide](MODULE1_COMPLETE_GUIDE.md)
- [Comparative review](COMPARATIVE_REVIEW.md)
- [Validation record](LOCAL_VALIDATION.md)
- [Cross-module flow](https://github.com/siavashdalir/GenosX/blob/main/integrations/module_flow.mf)
- [EV-01/EV-02 branch](https://github.com/siavashdalir/GenosX/tree/feat/module1-ensemble-validation)

## 12. Questions the independent reviewer should answer

Please provide a structured second opinion with evidence and severity for each finding.

### Purpose and scientific model
1. Is the boundary between Module 1 environmental viability and downstream abiogenesis/evolution clear and internally consistent?
2. Are the active v3.1.0 scientific claims proportionate to its game-scale proxy models?
3. Are assumptions, supplied values, derived values and placeholders distinguishable to downstream consumers?
4. Are there scientific inconsistencies in the use of stellar/planetary inputs, climate, hydrology, geochemistry, geological chronology or niche selection?

### Architecture and software quality
5. Are subsystem boundaries coherent, or are there hidden circular dependencies, excessive shared-state coupling or responsibilities in the wrong module?
6. Is `worldgen.py` orchestration appropriately separated from domain calculations, serialization and validation?
7. Is the compatibility facade stable and is the public API clear?
8. Are schemas, units, identifiers, foreign keys, sentinel values and time conventions explicit and consistent?
9. Are staging/atomic promotion and failure recovery sufficient for batch generation?

### Data integrity and reproducibility
10. Can every important generated field be traced to a configuration value, Module 0 record, deterministic derivation or explicit assumption?
11. Are seed derivation and subsystem isolation robust enough for reproducible reruns?
12. Do tests validate scientific invariants rather than merely restating implementation behavior?
13. Are zero/empty/sterile outcomes represented correctly without synthetic records?
14. Are checksums and manifests sufficient to reproduce and audit a reference bundle?

### Downstream integration
15. Are Module 2 and Module 3A contracts sufficiently explicit and versioned?
16. Can downstream consumers avoid confusing environmental viability with realized life?
17. Are the documented Module 2 compatibility and Module 3A loader results correctly separated from full Module 3A simulation status?

### EV-01 / EV-02 extension
18. Does the emergent planet-count model avoid fixed planet-count assumptions and use physically relevant disk/star parameters in a defensible way?
19. Are its reduced-order formation assumptions and calibration needs clearly stated?
20. Does the EV-02 mass ledger account for initial solids, embryo growth, unaccreted/unprocessed material and merger mass without double counting?
21. Are audit tolerances, units, edge cases and resolution-cap reporting appropriate?
22. Is the separation between lightweight sky catalogue entries and full canonical worlds sound?
23. Is the provisional 144-system presentation target clearly distinguished from a scientific population prediction?
24. What additional tests or independent numerical checks are needed before production EV-02 output is trusted?

### Recommendations
25. List critical correctness issues, high-priority risks, medium/low-priority improvements and strengths.
26. Recommend a prioritized set of changes, but do not implement them.
27. Identify claims in this brief or repository documentation that are not supported by current source/tests/evidence.

## 13. Required reviewer response format

Return:

1. **Executive assessment** — what Module 1 does and whether the design is fit for its declared purpose.
2. **Architecture map** — major components, dependencies and data flow.
3. **Scientific assessment** — model fidelity, assumptions, limitations and possible errors.
4. **Software/architecture assessment** — cohesion, coupling, interfaces, testability and maintainability.
5. **Data contracts and provenance assessment** — schemas, units, identifiers, seeds and checksums.
6. **Validation assessment** — what is tested, what is only historically reported and what remains unverified.
7. **EV-01/EV-02 assessment** — review the extension separately from the active release.
8. **Findings table** — severity, evidence path/function/test, impact and recommended correction.
9. **Questions for the project owner** — only where requirements cannot be inferred from repository evidence.
10. **Go/no-go recommendation** — separately for the active v3.1.0 release and for production EV-02 generation.

Do not mark EV-02 production generation complete. Do not create, modify or regenerate project files. This is an independent review only.


## 14. Box archive hierarchy and source references

The following hierarchy was inspected directly in the connected Box account on 2026-12-27. Paths are rooted at `Box > GenosX`. The links are direct Box item URLs using verified file IDs. The listed folders were enumerated; this is an archive map, not a claim that every archived candidate is the active source of truth.

### 14.1 Folder map

```text
Box/
└── GenosX/                                      [folder 451638236640]
    ├── cgpt/                                    [451641003865]
    │   └── module1_world_engine_v3_release.zip
    ├── claude/                                  [451636804715]
    │   └── module_1.zip
    ├── ensemble_validation/                     [451669240701]
    │   ├── canonical_life_enabled_handoff_contract.json
    │   ├── EV01_EV02_FINAL_IMPLEMENTATION_SNAPSHOT.json
    │   ├── EV01_EV02_FINAL_STATUS.json
    │   ├── EV01_EV02_IMPLEMENTATION_SNAPSHOT.json
    │   ├── EV01_EV02_source_snapshot.json
    │   ├── EV01_EV02_STATUS.json
    │   ├── EV01_EV02_validation_sources.json
    │   ├── EV01_EV02_validation_status.json
    │   ├── EV01_lightweight_sky_catalogue_sample.json
    │   └── EV01_system_sizing_result.json
    ├── gemini/                                  [451640812608]
    │   ├── complete_bundle/                     [451641515555]
    │   │   └── biogen_module1_v3_build_bundle.zip
    │   ├── generated_worlds/                    [451642072066]
    │   │   └── module1_v3_generated_worlds.zip
    │   ├── manifests/                           [451640658071]
    │   │   ├── module1_manifest_file_checksums.csv
    │   │   └── module1_validation_report.json
    │   ├── module1_source/                      [451641515398]
    │   │   └── module1_v3_fixed_source.zip
    │   └── reports/                             [451641613277]
    │       ├── MODULE1_BUILD_HANDOFF.md
    │       └── MODULE1_BUILD_REPORT.md
    └── module_1_final_v3_1/                      [451644805451]
        ├── outputs/                             [451644695186]
        │   ├── module1_world_engine_v3_release.zip
        │   └── README.md
        └── reports/                             [451644337532]
            ├── COMPARATIVE_REVIEW.md
            ├── FINAL_RELEASE_SUMMARY.md
            ├── final_six_world_summary.json
            ├── LOCAL_VALIDATION.md
            ├── module2_compatibility_results.json
            └── module3a_input_compatibility_results.json
```

### 14.2 Box links — active final v3.1.0 reference archive

These items are in `Box > GenosX > module_1_final_v3_1`.

- [Final Module 1 v3.1.0 release ZIP](https://app.box.com/file/2682301141271) — selected release package archive.
- [Release output README](https://app.box.com/file/2682297294360) — README stored beside the release ZIP.
- [Comparative review](https://app.box.com/file/2682296399457) — candidate decisions and rationale for the final hybrid architecture.
- [Final release summary](https://app.box.com/file/2682303999700) — selected release summary.
- [Six-world reference summary JSON](https://app.box.com/file/2682297114781) — canonical world outcome matrix.
- [Local validation record](https://app.box.com/file/2682299334638) — validation evidence and limitations.
- [Module 2 compatibility results](https://app.box.com/file/2682301677537) — historical 6/6 compatibility evidence.
- [Module 3A input compatibility results](https://app.box.com/file/2682294995173) — historical input-loader evidence; not evidence that full evolution simulation completed.

### 14.3 Box links — candidate implementation archives

These are retained for provenance and comparative review. They are not interchangeable with the active v3.1.0 implementation.

**CGPT candidate**
- [CGPT Module 1 v3 release ZIP](https://app.box.com/file/2682270386358) — `Box > GenosX > cgpt`.

**Claude candidate**
- [Claude Module 1 ZIP](https://app.box.com/file/2682248845532) — `Box > GenosX > claude`.

**Gemini candidate**
- [Gemini complete build bundle ZIP](https://app.box.com/file/2682271480763) — `Box > GenosX > gemini > complete_bundle`.
- [Gemini generated worlds ZIP](https://app.box.com/file/2682275070975) — `Box > GenosX > gemini > generated_worlds`.
- [Gemini source ZIP](https://app.box.com/file/2682272411404) — `Box > GenosX > gemini > module1_source`.
- [Gemini checksum manifest CSV](https://app.box.com/file/2682269697247) — `Box > GenosX > gemini > manifests`.
- [Gemini validation report JSON](https://app.box.com/file/2682270287272) — `Box > GenosX > gemini > manifests`.
- [Gemini build handoff](https://app.box.com/file/2682272065593) — `Box > GenosX > gemini > reports`.
- [Gemini build report](https://app.box.com/file/2682271386280) — `Box > GenosX > gemini > reports`.

### 14.4 Box links — EV-01 / EV-02 archive

These items are in `Box > GenosX > ensemble_validation`. They contain extension snapshots, validation and status records; they do not contain the full production-generated system population.

- [Final EV-01/EV-02 implementation snapshot](https://app.box.com/file/2682469124651) — latest archived source snapshot.
- [Final EV-01/EV-02 status](https://app.box.com/file/2682469335799) — latest archived status summary.
- [Earlier implementation snapshot](https://app.box.com/file/2682465393107).
- [Earlier status record](https://app.box.com/file/2682464003438).
- [Source snapshot](https://app.box.com/file/2682460237633).
- [Validation sources](https://app.box.com/file/2682462092998).
- [Validation status](https://app.box.com/file/2682461239008).
- [Lightweight sky catalogue sample](https://app.box.com/file/2682459273107) — two-system sample only, not the full 138-system catalogue.
- [System sizing result](https://app.box.com/file/2682462177237) — planning result for the configured canonical-system and sky-presentation assumptions.
- [Canonical life-enabled handoff contract](https://app.box.com/file/2682461768632).

### 14.5 How the independent reviewer should use Box

1. Read the active GitHub source and tests first. GitHub `main` is authoritative for the active v3.1.0 implementation; the feature branch is authoritative for the current EV extension code state.
2. Use the Box final v3.1.0 folder for preserved reference outputs and release evidence. Do not mistake archived candidate ZIPs for the selected implementation.
3. Use the CGPT, Claude and Gemini folders to understand candidate provenance and comparative choices. The comparative review is the curated explanation of those decisions.
4. Use `ensemble_validation` for EV snapshots, validation and status. Confirm current code on the feature branch before relying on a snapshot.
5. Do not infer that a production output exists from a manifest, status report, source snapshot or ZIP name. Verify archive contents before making that claim.
6. The inspected EV Box folder does not include the full production-generated 138-system lightweight catalogue, six full canonical system runs, all per-planet histories and handoffs, or the batch EV-02 audit report. Their generation remains pending.

