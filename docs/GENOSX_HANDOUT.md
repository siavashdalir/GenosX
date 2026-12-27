# GenosX Master Handout

## Project purpose
GenosX is a deterministic, reproducible procedural planetary and life-simulation project. Module 0 is the canonical scientific/game registry. Module 1 generates solar systems, planets, planetary histories and environmental state. Later modules consume those outputs to generate chemistry, life, evolution, ecology and progression.

## Current baseline
- Repository: `siavashdalir/GenosX`.
- Module 0: `modules/0_registry` (0A–0F registries, evaluators, immutable snapshot).
- Module 1: `modules/1_worlds` (strict Module 0-driven world generation plus a reduced-order stellar-system population and planetary thermal/impact history extension).
- Historical Module 1 candidate implementations: Claude, Gemini and CGPT packages in Box under GenosX candidate folders. Their comparative review and selected reference outputs are retained as historical reference material.
- The six-world reference output bundles are not fresh regenerations from the final modularized source. Do not claim otherwise.
- Existing Module 1 assumptions include game-scale climate, tectonic, erosion and historical proxies rather than a high-resolution geophysical simulation.

## Scientific integrity
Every empirical parameter must carry value/range, units, target population, epoch/regime, source DOI/URL, source date, uncertainty, extrapolation rule and confidence. Never treat Earth-only impact frequencies as universal constants. Never fabricate missing chemistry or silently nudge a sterile planet into viability. Separate observations, fitted models, assumptions and game-design controls.

## Target generation flow
1. Read and validate the Module 0 immutable snapshot.
2. Generate a star and its protoplanetary disk.
3. Generate orbital architecture and planetesimal/embryo populations.
4. Evolve accretion, migration, collisions and final planetary-system stability.
5. Evolve each planet's composition, differentiation, interior heat, atmosphere, volatile inventory, magnetic field, impacts and surface.
6. Derive time-dependent geology, climate, hydrology, geochemistry and habitat fields.
7. Derive geological hierarchy from causally supported transitions and boundary events.
8. Export versioned, checksummed, provenance-rich outputs for downstream modules.

## One-command target
The implemented entry point accepts one JSON settings file and uses its system count and master seed:
```bash
genosx generate --config fixtures/generation/default.json
```
The JSON settings file selects Module 1 and any registered later-module adapters. Module 0 is loaded strictly before execution. Outputs are written outside modules, under `outputs/`. See `docs/JSON_PIPELINE_AND_MODULE_CONTRACT.md` for the shared context and adapter contract.

## Directory contract
- `modules/`: reusable source, tests, contracts and module-specific technical documentation.
- `fixtures/`: small configs, golden tests and reference snapshots needed for development.
- `outputs/`: generated solar systems, planets, histories and validation reports; not committed by default.
- `docs/`: current handout, architecture, scientific sources, algorithm explanations, schemas and operating/RAG guidance.
- `archive/`: immutable historical implementations and superseded releases.

## Module boundaries
Module 0 owns canonical scientific registries, empirical priors, units, provenance and reusable evaluators. Module 1 owns stochastic/physical generation and planetary time evolution. Module 1 may consume Module 0 data but must not silently rewrite registry semantics. Changes to Module 0 schemas require versioning, contract updates and migration tests.

## Current implementation boundary

Module 1 now generates seeded stellar/disk/planet populations using a reduced-order statistical accretion, migration and mutual-Hill merger screen. Each generated planet is passed through the existing strict world generator and receives a `planetary_evolution.json` sidecar containing a lumped thermal history, sampled atmosphere-coupled impacts and heuristic geological boundary candidates. This is not an N-body formation solver or a fully coupled billion-year simulation: time-dependent climate, hydrology, atmosphere loss, tectonics and geochemistry still need to be coupled in the next solver stage.

The top-level runner bootstraps Module 0 and executes Module 1. Modules 2 and later plug into the same runner through explicit `module_executors` adapters; requesting a module without an adapter fails rather than silently skipping it.

## Validation requirements
- Deterministic replay for identical seed, config and registry version.
- Conservation/consistency checks for mass, energy budgets, orbital ordering/stability and timeline continuity.
- Statistical calibration tests over ensembles, not only one seed.
- Explicit uncertainty propagation and provenance.
- Cross-module schema and compatibility tests.
- Sterile worlds remain sterile unless the configured chemistry and environmental gates pass.

## Project knowledge and documentation
The repository documentation is the maintained operational memory and prompt-engineering knowledge base. Start with `docs/PROJECT_RAG_GUIDE.md`, follow `docs/knowledge_index.json`, and read `fixtures/project_state.json` for the current project snapshot. Substantial prompts must follow `docs/PROMPT_ENGINEERING_PLAYBOOK.md`.

When implementation or scientific understanding changes, revise the existing canonical section directly. Replace obsolete descriptions rather than appending numbered updates, dated entries, changelog notes or session histories. Keep code, tests, contracts and their current documentation consistent in the same branch/PR. Generated outputs carry their own provenance and validation manifest; routine executions do not create documentation run records.