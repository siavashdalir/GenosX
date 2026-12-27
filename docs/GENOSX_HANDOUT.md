# GenosX Master Handout

## Project purpose
GenosX is a deterministic, reproducible procedural planetary and life-simulation project. Module 0 is the canonical scientific/game registry. Module 1 generates solar systems, planets, planetary histories and environmental state. Later modules consume those outputs to generate chemistry, life, evolution, ecology and progression.

## Current baseline
- Repository: siavashdalir/GenosX
- Module 0: modules/0_registry (0A–0F registries, evaluators, immutable snapshot).
- Module 1: modules/1_worlds (v3.1 hybrid planetary/world engine).
- Historical Module 1 candidate implementations: Claude, Gemini and CGPT packages in Box under GenosX/{claude,gemini,cgpt}/module_1. Their comparative review and selected reference outputs are in Box folder GenosX/module_1_final_v3_1.
- The current Module 1 source has a validated biome/world pipeline, but its six reference output bundles are not fresh regenerations from the final modularized source. Do not claim otherwise.
- Existing Module 1 assumptions explicitly describe game-scale climate, tectonic, erosion and historical proxies rather than a high-resolution geophysical simulation.

## Scientific integrity
Every empirical parameter must carry: value/range, units, target population, epoch/regime, source DOI/URL, source date, uncertainty, extrapolation rule and confidence. Never treat Earth-only impact frequencies as universal constants. Never fabricate missing chemistry or silently nudge a sterile planet into viability. Separate observations, fitted models, assumptions and game-design controls.

## Target generation flow
1. Read and validate Module 0 immutable snapshot.
2. Generate a star and its protoplanetary disk.
3. Generate orbital architecture and planetesimal/embryo populations.
4. Evolve accretion, migration, collisions and final planetary system stability.
5. Evolve each planet's composition, differentiation, interior heat, atmosphere, volatile inventory, magnetic field, impacts and surface.
6. Derive time-dependent geology, climate, hydrology, geochemistry and habitat fields.
7. Derive geological hierarchy from causally supported transitions and boundary events.
8. Export versioned, checksummed, provenance-rich outputs for downstream modules.

## One-command target
The intended user interface is a single command taking number of systems and seed, for example:
`genosx generate --systems 6 --seed 12345`
Defaults and generation constraints come from Module 0 and a versioned global configuration. Outputs are written outside modules, under `outputs/`.

## Directory contract
- `modules/`: reusable source, tests and module-specific technical documentation only.
- `fixtures/`: small configs, golden tests, reference snapshots and project state needed to resume work. No production output dumps.
- `outputs/`: generated solar systems, planets, histories and validation reports. Not committed by default.
- `docs/`: master handout, architecture, scientific sources, algorithm decisions, schemas, operational/RAG guide and changelog.
- `archive/`: immutable historical implementations and superseded releases.

## Module boundaries
Module 0 owns canonical scientific registries, empirical priors, units, provenance and reusable evaluators. Module 1 owns stochastic/physical generation and planetary time evolution. Module 1 may consume Module 0 data but must not silently rewrite registry semantics. Changes to Module 0 schemas require versioning, contract updates and migration tests.

## Validation requirements
- deterministic replay for identical seed, config and registry version;
- conservation/consistency checks for mass, energy budgets, orbital ordering/stability and timeline continuity;
- statistical calibration tests over ensembles, not only one seed;
- explicit uncertainty propagation and provenance;
- cross-module schema and compatibility tests;
- sterile worlds remain sterile unless the configured chemistry and environmental gates pass.


## Project knowledge and documentation lifecycle
The GenosX repository documentation is the maintained operational memory and prompt-engineering knowledge base. Agents must start from `docs/PROJECT_RAG_GUIDE.md`, follow `docs/knowledge_index.json`, and read the current `fixtures/project_state.json` before acting. Substantial prompts must follow `docs/PROMPT_ENGINEERING_PLAYBOOK.md`.

Every generation attempt (successful, failed or partial) requires an immutable run record under `fixtures/runs/<run_id>/`, with configuration, seeds, source/code/schema versions, outputs/checksums and validation evidence. Every meaningful implementation, research, schema, algorithm, test or workflow change requires a documentation impact review and synchronized updates in the same branch/PR. Update the relevant domain guide, ADR, schema/API docs, changelog, work log, project state and machine-readable knowledge index as applicable. See `docs/DOCS_MAINTENANCE_PROTOCOL.md` for the mandatory lifecycle.
