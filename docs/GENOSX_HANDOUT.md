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

## EV-01 through EV-07 status and release boundaries

- **EV-01:** catalogue sizing and lightweight sky-catalogue implementation exist. The renderer-density acceptance remains open; the planned 144-entry catalogue is a product target, not an astrophysical occurrence prediction.
- **EV-02:** formation conservation, ancestry replay, adversarial accounting tests and production-gate remediation are implemented in the feature branch. Production remains blocked pending a clean exact-SHA independent approval, provisioned external trust root/runtime, and separate owner authorization. Physical formation-mesh non-convergence is still a scientific blocker.
- **EV-03:** deterministic synthetic population statistics and bounded diagnostic entry points exist. This is not empirical calibration.
- **EV-04:** Lupus/CDS acquisition and provenance-verification capability exists. A bounded live runner now acquires and verifies the official 2016 tables; its first GitHub Actions run is queued, so real-data verification is still pending.
- **EV-05:** Lupus continuum and Kepler DR25 operators exist. A selective acquirer retrieves one KIC's DR25 assets without executing the 670 GB bulk script; the builder follows pinned KeplerPORTs and its R_star/a geometry. The live runner exercises Lupus with real sample membership/distances/RMS and synthetic latent masses, then builds a 101×101 Kepler contour and tests 30 synthetic planets. The run is queued, not yet verified.
- **EV-06:** preregistration/protocol validation exists only. No empirical likelihood fitting, posterior sampling, parameter calibration or posterior predictive analysis has been completed.
- **EV-07:** bounded physical formation-mesh sensitivity analysis exists and reports scientific_convergence_certified=false; a separate regression check confirms reporting/accounting ledger-grid independence for fixed formation output. Independent N-body/hydrodynamic benchmarks, blind holdout and scientific release review remain open.

The authoritative detailed scope, exit criteria and current evidence for each EV are in modules/1_worlds/docs/EV_REMEDIATION_AND_EV03_SPEC.md. A passing software test suite does not itself complete a scientific EV or authorize production.

## Bounded generation authorization

For testing, debugging, reproduction and validation, run any generation task reasonably needed across Module 1 and EV-01–EV-07. This includes deterministic synthetic systems, small ensembles, fixture data, observation-operator realizations, seed sweeps, mesh/time-step sensitivity batches and regeneration of bounded diagnostic artifacts. Prefer explicit size/time/resource ceilings, fixed and recorded seeds, external output directories, versioned settings and artifact hashes. Inspect failures and generated outputs rather than treating command completion as proof of correctness.

This authorization is intentionally broader than the previous “unit fixtures only” restriction: bounded scientific-behavior experiments are permitted when they help diagnose or validate the implementation. It does not authorize an unbounded/full production population, does not turn synthetic fixtures into empirical evidence, does not waive EV-02 approval/security gates, and does not replace the owner's separate explicit authorization for the final production generation.

## Validation requirements

**Temporary validation PR warning:** PR #3 (`[Validation] EV-02 remediation regression suite`) is a draft workflow trigger against the temporary base `ci/ev02-validation-base` at `db814edaec61620cd90c7c822ce5d6dfd35e671a`. It is not a merge proposal and must not be merged. The actual EV-01–EV-07 review and any merge decision must use a separate review process against the exact then-current branch HEAD.
- Deterministic replay for identical seed, config and registry version.
- Conservation/consistency checks for mass, energy budgets, orbital ordering/stability and timeline continuity.
- Statistical calibration tests over ensembles, not only one seed.
- Explicit uncertainty propagation and provenance.
- Cross-module schema and compatibility tests.
- Sterile worlds remain sterile unless the configured chemistry and environmental gates pass.

## Project knowledge and documentation
The repository documentation is the maintained operational memory and prompt-engineering knowledge base. Start with `docs/PROJECT_RAG_GUIDE.md`, follow `docs/knowledge_index.json`, and read `fixtures/project_state.json` for the current project snapshot. Substantial prompts must follow `docs/PROMPT_ENGINEERING_PLAYBOOK.md`.

When implementation or scientific understanding changes, revise the existing canonical section directly. Replace obsolete descriptions rather than appending numbered updates, dated entries, changelog notes or session histories. Keep code, tests, contracts and their current documentation consistent in the same branch/PR. Generated outputs carry their own provenance and validation manifest; routine executions do not create documentation run records.