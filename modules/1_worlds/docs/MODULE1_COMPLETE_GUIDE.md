# GenosX Module 1 — Complete Technical and Operating Guide

**Release covered:** Module 1 v3.1.0 Final Hybrid  
**Module path:** `modules/1_worlds/`  
**Primary package:** `module1_world_engine`  
**Upstream dependency:** Module 0 V3 registry  
**Downstream consumers:** Module 2 Chemistry and Realm Generation; Module 3A Evolution

This guide documents the active Module 1 release on the repository's `main` branch. It describes what the implementation does, the order in which it runs, how to reproduce and validate its outputs, what the downstream modules receive, and what remains outside its scientific scope.

---

## 1. Purpose and position in the GenosX pipeline

Module 1 turns a canonical planetary scenario plus the authoritative Module 0 scientific registry into a structured, spatially explicit and temporally organized world bundle.

Its job is to establish the abiotic world in which later chemistry and life processes can be evaluated. It supplies the physical setting, environmental regimes, geochemical opportunities, geological chronology and candidate niches. It does **not** simulate organisms, populations, lineages, ecosystems or evolutionary abilities.

The intended data flow is:

```text
Module 0 — immutable scientific registry
                  |
                  v
Module 1 — planetary/world generation
                  |
                  +---- world_state.json
                  +---- geography grid and grid manifest
                  +---- biome, chemistry-candidate and solvent-pool tables
                  +---- geological timescale and perturbation history
                  +---- physical niche/pocket candidates and history
                  |
                  v
Module 2 — chemistry and realm generation
                  |
                  +---- biome chemistry
                  +---- viable chemical backbones
                  +---- realm layers and solvent registry
                  |
                  v
Module 3A — life/evolution simulation
                  |
                  +---- abiogenesis and life-form simulation
                  +---- lineages, ecology, populations and evolution
                  +---- abilities, migration and procedural catalogs
                  |
                  v
Module 3B — lore/content layer
```

Module 2 and Module 3A are separate scientific responsibilities. Module 2 derives the chemistry/realm context from Module 1's world and biome records. Module 3A uses the world context and Module 2 chemistry outputs to simulate life and evolution. Module 1's `VIABLE_LIFE` result is an environmental gate result, not a claim that organisms have already been created.

## 2. Current release scope

The active `main` release is `v3.1.0-final-hybrid`. It is a reconciled implementation with:
- the strict Module 0 dependency and abiotic-to-biotic viability gate;
- domain-separated planetary, surface-grid, climate, hydrology, geochemistry, biome, geology, niche and serialization subsystems;
- deterministic seed streams and canonical six-world fixtures;
- spatial output grids and biome adjacency;
- geologic Eon/Era/Period structure and perturbation histories;
- physically selected, cell-backed niche/pocket candidates;
- output manifests, provenance and checksums;
- a compatibility facade at `v3_engine.py` for the established v3 API.

The six canonical world identifiers are:
- `boron_nitrogen`
- `cryogenic_silane`
- `earth_prime`
- `nyx_sterile`
- `siloxane_dense`
- `sulfur_chain`

The selected reference batch is 64×128 cells for each world. Earth Prime also has a separate 96×192 validation run. The generator's default grid resolution is 96×192.

### Integrated stellar-system and EV extension

The active `main` branch retains the v3.1.0 world-generation baseline and now also includes the reduced-order stellar-system/EV extension. New components cover disk/planet formation, system-level orchestration, sky-catalogue observables, population statistics, formation accounting audits, mesh-sensitivity diagnostics, impact and thermal evolution, evidence-derived geological history, Earth-analogue selection, observation operators, calibration protocol validation and compact downstream environment handoffs.

The system-formation model is explicitly reduced-order: it is not an N-body integrator, hydrodynamic disk solver, stellar-atmosphere model or fully coupled geophysical solver. Population priors and observation operators remain subject to empirical and scientific validation. The Lupus/Kepler acquisition tools are opt-in; no live source-data acquisition or empirical posterior fitting is implied by their presence. The EV remediation specification records the authoritative EV-01 through EV-07 workstreams, their acceptance evidence and the unresolved scientific gates.

Full-world generation is fail-closed behind a signed production-readiness attestation bound to the exact reviewed commit. An initial sandbox review must use bounded diagnostics and tests only; it must not run production system/world generation or treat source presence as validation.

## 3. Inputs and hard invariants

### 3.1 Module 0 registry

Module 0 is a required sibling module. Module 1 must load the live registry through `Module0Registry.require_live_snapshot()`. The production snapshot must satisfy all of the following:

- `state == "ready_immutable"`
- `any_fallback == False`
- `cross_ref_warnings == []`

Module 1 does not copy, mock, patch or silently replace Module 0. Missing element identifiers remain absent/zero in the supplied inventory. The world generator must not invent trace elements, catalysts, solvent candidates or background rock inventories to make a scenario pass a viability gate.

The registry archive and schema provenance are recorded in generated manifests. The reference release records Module 0 archive SHA-256 `746f433c3ad979bc1094df8d2cc33226b2850fb72380766841f78d919b3d0191`.

### 3.2 Canonical world configuration

Each scenario is a JSON configuration under `fixtures/six_worlds/`. The configuration supplies a stable `world_id`, seed, star and planetary parameters, elemental abundances, cycle triggers and optional generation controls.

The configuration is the scenario definition; it is not a generated world. The generator derives spatial and environmental fields from it and from the immutable Module 0 registry.

### 3.3 Determinism and provenance

The engine builds a seed tree from the root seed, server identifier and world identifier, then uses dedicated streams for subsystems. Re-running the same configuration with the same source registry and software should reproduce deterministic artifacts covered by the regression tests.

Every generated world includes provenance, assumptions, configuration status, seed information, file hashes and performance information in its manifest. Supplied, assumed and derived values must remain distinguishable.

## 4. Generation procedure — execution order

The following is the logical order implemented by the top-level world generator. Subsystems exchange in-memory arrays and structured records; they are serialized only after the world has passed generation and validation.

### Step 1 — Validate configuration and bootstrap Module 0

1. Parse the scenario into `WorldGenerationConfig`.
2. Apply an explicit grid override only when requested by the caller.
3. Load the strict live Module 0 snapshot when one is not already supplied internally.
4. Reject a snapshot that is not immutable, has fallback data, or has cross-reference warnings.
5. Create deterministic seed streams and provenance metadata.
6. Create a staging output directory. The completed output is promoted atomically only after validation succeeds.

A production generation call must provide `module0_data_dir`; the test-only/internal snapshot argument is not a way to bypass the production registry requirement.

### Step 2 — Derive planetary fundamentals

The planetary subsystem derives the physical parameters used by the rest of the engine, including mass/radius/gravity-related quantities, escape and orbital proxies, rotation and axial tilt, radiative equilibrium, internal heat, tidal forcing and magnetosphere-related indices.

These values are model outputs derived from the scenario and documented assumptions. They are not direct observations unless a scenario explicitly supplies observational values.

### Step 3 — Build the spherical surface grid and tectonic geography

The surface-grid subsystem creates a latitude/longitude cell grid and its spatial geometry. It resolves terrain/elevation, plate identifiers, tectonic boundaries, relief and related spatial fields.

The grid uses cell-centered latitude bands and periodic longitude wrapping. Cell areas must sum to the spherical surface area within the validator's tolerance. Surface biome labels must cover the surface and each surface biome must be connected under the declared four-neighbor topology.

### Step 4 — Resolve climate fields

The climate subsystem calculates spatial fields including day/night temperature, pressure-related fields, radiation, UV shielding, shadows, wind shear and moisture-related drivers.

The model is a game-scale grey-atmosphere and environmental proxy system. It is not a full general circulation model, detailed radiative-transfer solver or validated paleo-climate reconstruction. Assumptions such as albedo, atmospheric molar mass and heat capacity are explicitly tagged when defaults are used.

### Step 5 — Resolve hydrology and solvent stability

The hydrology subsystem uses the supplied elemental inventory and Module 0 solvent/state data to determine whether a solvent is available and phase-stable under local conditions. It derives solvent coverage/depth, basins, flow direction, river flux and hydrostatic contributions.

No solvent is invented when the scenario does not contain a qualifying inventory. A dry or solvent-free world remains dry in the resulting artifacts.

### Step 6 — Couple environmental fields and derive local terrain process fields

The generator combines the climate, hydrology and geography outputs. It derives additional cell-level fields such as moisture flux, erosion-rate proxy, slope influence and solvent thermal-inertia effects. These are spatially resolved model fields, not a full long-duration erosion or geomorphology solver.

### Step 7 — Partition the world into biomes and physical layers

The biome subsystem creates connected surface regions and supported atmospheric/subsurface overlays. Biomes are assigned stable namespaced identifiers and retain their world relationship.

Biome records carry local environment profiles, physical strata, coordinates, terrain properties, solvent pools, common exotic realm-pool descriptors, cycle drivers and local geochemical context.

The validator checks biome ID uniqueness, biome count, grid-to-biome consistency, surface connectivity and adjacency integrity. Surface adjacency is derived from shared borders and must be reciprocal and connected.

### Step 8 — Evaluate local geochemistry and candidate backbones

The geochemistry subsystem resolves local abundances from the supplied Module 0 inventory, applies permitted enrichment only to supplied non-zero inventory, and ranks candidate chemical backbones for biome/environment windows.

Candidate chemistry is not itself proof of life. A candidate polymer or solvent can be recorded without asserting that abiogenesis occurred.

### Step 9 — Evaluate the abiotic-to-biotic environmental gate

The world-level gate evaluates the required environmental conditions, including:
- stable solvent availability;
- persistent energy gradients;
- redox sufficiency from the supplied inventory and Module 0 thresholds;
- catalytic sufficiency from the supplied inventory and Module 0 rules.

A scenario that fails a required gate remains `STERILE_WORLD`. A bounded physical nudge may test permitted physical parameters when configured, but it cannot add missing elements, catalysts or solvents. All nudges and their reasons are recorded.

The statuses `VIABLE_LIFE` and `NUDGED_VIABLE` mean that the configured environmental gate passed. They do not mean that Module 1 has generated organisms, populations or ecosystems. Sterile worlds must not claim realized biotic history.

### Step 10 — Construct geological chronology and environmental perturbation history

The geology subsystem constructs a structured Eon → Era → Period timeline under the configured age and structural constraints. It records perturbation events and their effects on biomes and biome corridors over time.

The hierarchy is a geological/environmental chronology and a downstream temporal scaffold. It is not an evolutionary tree and does not create organisms. The current period is treated as the present-day baseline; historical perturbations are associated with the appropriate time slices.

Parent/child durations, period and era bounds, total age and sterile-world biotic flags are validated.

### Step 11 — Select physical niche/pocket candidates

The niche/pocket subsystem selects candidate physical cells from the generated world. A candidate must be supported by actual grid cells and the relevant solvent-phase, environmental and shielding/refugia criteria.

The requested pocket budget is a cap/selection target, not permission to fabricate candidates. A world with no qualifying solvent or cells can legitimately produce zero pockets. Each output retains the world, biome, physical cell, coordinates, stratum, solvent/state and formation-history references needed for reconstruction.

### Step 12 — Serialize the world bundle

The serializer writes:
- the canonical world-state document;
- geography grid arrays and grid manifest;
- biome, adjacency, chemistry-candidate and solvent-pool tables;
- geologic timescale and perturbation tables;
- period-indexed biome and adjacency histories;
- niche/pocket records and pocket history;
- module manifest with provenance, assumptions, seeds, checksums and performance.

The output is first written to a staging directory. The output validator runs before promotion. A previous output is retained until the new staged bundle passes validation, then the new bundle is atomically promoted.

## 5. Output bundle and consumer meaning

The exact set of files may evolve with a schema version. The v3.1.0 bundle includes the following principal artifacts.

| Artifact | Purpose | Main consumers |
|---|---|---|
| `world_state.json` | World identity, viability, planetary globals, biome records, Module 0 provenance, seed and timescale summary | Module 2, Module 3A, tools |
| `world_shape_spec.json` | Planet shape and high-level geometry specification | Module 2/3A adapters |
| `world_geography_grid.npz` | Typed spatial arrays for geography, terrain, climate, hydrology and environment fields | Module 2/3A and spatial systems |
| `grid_manifest.json` | Grid shape, indexing, topology, units, array shapes/dtypes, sentinels and checksums | Every spatial consumer |
| `biomes_summary.csv` | Biome-level environment, strata, chemistry candidates, cycle and viability summaries | Module 2 and Module 3A |
| `biome_adjacency.csv` | Present-day biome graph and shared-border/corridor metadata | Module 2 and Module 3A |
| `biome_solvent_pools.csv` | Local solvent/state candidates by biome | Module 2 |
| `biome_chemistry_candidates.csv` | Ranked backbone candidates by biome/environment window | Module 2 |
| `world_geologic_timescale.csv` | Eon/Era/Period chronology and biotic gate markers | Module 2 and Module 3A |
| `perturbation_events.csv` | Environmental perturbation events | Module 2 and Module 3A |
| `perturbation_biome_effects.csv` | Biome effects associated with perturbations | Module 2 and Module 3A |
| `biome_period_timeseries.csv` | Biome environmental summaries by geological timeslice | Module 2 and Module 3A |
| `biome_adjacency_periods.csv` | Historical connectivity/corridor state by timeslice | Module 3A ecology and migration |
| `unique_pockets.csv` | Physical niche/refugia candidate rows | Module 2 and Module 3A |
| `pocket_history.csv` | Formation/history references for niche candidates | Module 3A and research tools |
| `module1_manifest.json` | Config, assumptions, versions, seeds, Module 0 provenance, checksums and performance | Reproducibility and audit |

The `.npz` file is a typed array container, not a human-readable substitute for the grid manifest. Consumers must use the declared array names, dimensions, units and sentinel conventions. Foreign keys such as `world_id` and `biome_id` must be preserved across joins.

### Downstream responsibilities

**Module 2** consumes Module 1 world/biome context and derives the chemistry/realm layer. Its declared outputs include `biome_chemistries.csv`, `unique_solvent_registry.csv` and `world_realm_pair.json`. Module 2 joins by `world_id` and `biome_id`; it must not silently substitute another world's chemistry.

**Module 3A** consumes Module 1 world context together with Module 2 chemistry/realm outputs. Its declared purpose includes simulating/evolving lineages, ecology, abilities and migration. It must distinguish sterile worlds from worlds whose abiotic gate passed, and must use the geological timeslices and spatial niche/habitat data rather than treating the current biome summary as the whole planetary history.

Module 1 is therefore an environmental foundation, not the life simulator.

## 6. Canonical six-world reference results

The committed reference summary records:

| World | Module 1 gate status | Surface biomes | Total biomes | Eons / Eras / Periods | Pockets |
|---|---|---:|---:|---:|---:|
| Boron/Nitrogen | VIABLE_LIFE | 12 | 16 | 3 / 6 / 12 | 360 |
| Cryogenic Silane | VIABLE_LIFE | 12 | 16 | 3 / 6 / 12 | 360 |
| Earth Prime | STERILE_WORLD | 12 | 16 | 3 / 5 / 12 | 36 |
| Nyx Sterile | STERILE_WORLD | 14 | 16 | 3 / 6 / 12 | 0 |
| Dense Siloxane | VIABLE_LIFE | 12 | 16 | 3 / 6 / 12 | 360 |
| Sulfur Chain | VIABLE_LIFE | 12 | 16 | 3 / 5 / 10 | 360 |

These are generated reference outcomes, not claims about observed planets. Earth Prime remains sterile under the supplied fixture because the required catalytic inventory is absent; the generator does not insert it. Nyx has no qualifying solvent inventory and correctly produces no pockets. The other four scenarios pass the configured environmental gate.

## 7. Reproduction and validation procedure

Run commands from the repository root unless noted otherwise.

### 7.1 Install and configure

```bash
python -m pip install -e '.[dev,kepler-dr25]'
export PYTHONPATH="core:modules/0_registry/code:modules/1_worlds/code"
export MODULE0_DATA_DIR="modules/0_registry/data"
```

The root project installs shared development tools; Module 1's own project metadata installs its package and NumPy/test dependencies. Do not replace the live Module 0 data with a test stub for release validation.

### 7.2 Run the Module 1 test suite

```bash
PYTHONPATH=modules/0_registry/code:modules/1_worlds/code \
MODULE0_DATA_DIR=modules/0_registry/data \
python -m pytest -q modules/1_worlds/tests
```

The strict live Module 0 integration tests must execute, not be silently skipped. If the Module 0 data directory is unavailable, record that as an environment limitation rather than claiming a full validation pass.

### 7.3 Production generation gate

Full-world generation is now fail-closed behind a signed production-readiness attestation bound to the exact reviewed Git commit. The CLI requires both `--approval-file` and `--expected-commit-sha`; the approval file must be stored outside the source checkout. Output paths must also resolve outside the checkout.

Do not run canonical six-world or full-system generation during an initial sandbox review. Review the bounded diagnostics and tests first. Production generation requires a separate explicit authorization after the EV-02 physical convergence blocker, exact-SHA independent review and deployment trust-root requirements are resolved.

For an authorized production run, use an external output root, for example `${XDG_STATE_HOME:-$HOME/.local/state}/genosx/outputs/module1`, and pass the externally provisioned approval file and exact reviewed commit SHA. Do not create or self-sign an approval as part of review.

### 7.4 Validate a generated bundle

```bash
module1-world-engine validate --world-dir /path/outside/checkout/earth_prime
```

Validate every world in an authorized batch, not only one sample. Check the per-world manifest and root batch manifest. Preserve checksums and exact source/config versions for any reference run.

### 7.5 What the validator checks

The output validator checks, among other invariants:
- required files exist;
- world schema and strict Module 0 provenance flags are correct;
- world viability vocabulary is valid;
- biome IDs are unique and correctly namespaced;
- biome CSV rows and world-state biome IDs agree;
- adjacency foreign keys, reciprocity, shared-border lengths and graph connectivity are valid;
- grid arrays exist, have matching shapes and unique cell IDs;
- grid cell area is consistent with the spherical surface area;
- every surface grid cell is assigned to a valid connected biome;
- geological hierarchy counts, durations and parent-child sums are valid;
- the timeline does not exceed host-star age;
- sterile worlds do not claim realized biotic history;
- biome physical strata and environment-profile fields follow the contract.

The test suite additionally covers strict live Module 0 loading, all six canonical world contracts, Earth physical sanity, historical perturbations, corridor transitions, deterministic output, pocket-budget independence and bounded `require_life` behavior.

## 8. Validation evidence and known downstream blockers

The release report records the selected six-world batch as 6/6 Module 1 bundle validation passes. It also records:
- Module 2 unmodified pipeline compatibility: 6/6 PASS, with the expected Module 2 output files produced for every world.
- Module 3A input-loader compatibility: 6/6 PASS, with 16 biomes and six Realm layers loaded for every world.
- Module 3A full evolutionary simulation: **not passed**. The recorded full-run attempt failed in the downstream Module 3A adapter when `dataclasses.asdict()` encountered a nested `mappingproxy`; a separate diagnostic also exposed an evaluator call-shape mismatch. Module 1 was not modified to hide these downstream defects.

The detailed evidence is in:
- `docs/MODULE1_V3_REPORT.md`
- `docs/LOCAL_VALIDATION.md`
- `docs/COMPARATIVE_REVIEW.md`
- `docs/final_six_world_summary.json`
- `docs/module2_compatibility_results.json`
- `docs/module3a_input_compatibility_results.json`

These records describe the evidence carried into the release. They must not be represented as a fresh test run unless the commands above have actually been rerun against the current checkout.

## 9. Scientific fidelity, assumptions and limitations

Module 1 is a deterministic, game-scale world generator. It is not yet a comprehensive, fully coupled planetary evolution simulator. The following limits must remain visible to downstream consumers:

- Climate uses a grey-atmosphere and lapse/illumination proxy approach; it is not a full GCM or detailed radiative-transfer model.
- Tectonic kinematics and internal heat are game-scale proxies, not a coupled mantle-convection solver.
- Hydrology and solvent coverage are derived from the configured inventory and phase rules; this is not a fully coupled long-term volatile-cycle model.
- Erosion and geomorphology fields are proxies, not a validated landscape-evolution reconstruction.
- Some timeline structure is constrained by configured geological slots and durations. It is a temporal environmental scaffold, not a claim that the module has simulated biological evolution.
- Some host-star and atmospheric parameters may be assumed when absent. Assumptions are recorded in the manifest and should not be silently treated as supplied observations.
- The model's viability status is a gate outcome under the implemented rules, not a guarantee of abiogenesis or a proof of life.

Before Module 3A can make robust long-duration ecological and evolutionary claims, its inputs should be assessed for the fidelity needed by those simulations. Any new time-dependent environmental solver must retain uncertainty/provenance and must not overwrite the existing canonical output contract without a versioned migration.

## 10. Recommended next engineering gates

1. Re-run the strict Module 1 suite and six-world batch in the current full repository environment; preserve exact commit, dependency and output hashes.
2. Resolve the Module 3A adapter serialization and evaluator call-shape defects in Module 3A itself; do not patch them by weakening Module 1 outputs.
3. Complete the three-model candidate comparison and merge for Module 2, using frozen Module 1 reference bundles and identical tests.
4. Complete the three-model candidate comparison and merge for Module 3A, using the same frozen Module 1 + Module 2 inputs.
5. Validate actual life simulation across all six worlds, including sterile-world no-life invariants and reproducibility.
6. Reconcile the separate EV-01/EV-02 stellar-system extension with the v3.1.0 world-generation API and this guide before promoting it into the active release.
7. Expand scientific fidelity in versioned steps where required by downstream evolution: long-term climate/atmosphere, hydrology/solvent availability, geochemistry/redox, tectonic/magnetic history, spatial habitat persistence and calibrated uncertainty.

## 11. Documentation and change-control rules

- Treat the live repository branch and commit as authoritative.
- Update this guide and the schema/API reference in place when the implementation changes.
- Change the module manifest and consumer contracts whenever inputs, outputs, schema or validation commands change.
- Do not label a capability implemented merely because it appears in a plan or a branch that is not integrated.
- Keep large generated outputs and run archives outside Git unless a small fixture is essential for regression tests.
- Report validation by layer: Module 1 generation, Module 1 bundle validation, Module 2 compatibility, Module 3A loader compatibility and Module 3A full simulation are separate results.

