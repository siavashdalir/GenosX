# GenosX Project RAG and Working Guide

This is the entry point for any agent or contributor resuming GenosX. Read this file first, then follow the task-specific routing below. Treat repository source and versioned contracts as authoritative; summaries are navigation aids, not substitutes for source inspection.

## Mandatory startup sequence
1. Read `docs/GENOSX_HANDOUT.md`.
2. Read `docs/PLANETARY_EVOLUTION_MASTER_PLAN.md`.
3. Read `docs/SCIENTIFIC_SOURCES_AND_PRIORS.md` before changing scientific values or algorithms.
4. Read root `README.md`, relevant `module.mf`, module README, public API/schema and tests.
5. Check GitHub `main`, active branches, open PRs and latest CI before editing. Do not assume prior branch or PR status.
6. Inspect the exact current Module 0 snapshot and Module 1 source. Do not rely only on prior assistant summaries.

## Where to look
- Canonical chemistry, matter, physical/exotic primitives, ecological rules and morphology: `modules/0_registry/data/0a..0f` and `modules/0_registry/code/module0_registry/`.
- Module 0 contract and validation: `modules/0_registry/contracts/`, `modules/0_registry/tests/`.
- Planetary generation and world environment: `modules/1_worlds/code/module1_world_engine/`.
- Scientific sources and empirical priors: `docs/SCIENTIFIC_SOURCES_AND_PRIORS.md` and versioned data under Module 0.
- Project state, minimal golden configs and fixtures: root `fixtures/`.
- Generated simulation outputs: root `outputs/` only; never store bulky generated worlds inside a module.
- Master architecture and project handout: root `docs/`.

## Box policy
Use Box for bulky generated output archives, large comparison packages, research bundles and release handoffs that should not inflate Git. Locate the correct GenosX Box folder first; inspect its children before writing. Keep source code and canonical schemas in GitHub, not Box. Store Box links and item IDs in the corresponding output manifest or handout. Never overwrite or reorganize unrelated Box content. Use a descriptive release folder with separate `outputs/`, `reports/`, and (when needed) `research/` subfolders.

## GitHub policy
- Repository: `siavashdalir/GenosX`.
- Read the target branch and current tree before changes.
- Create a focused branch from current `main`; do not work directly on main.
- Put reusable code in the relevant `modules/<id>_<name>/code/` package.
- Put tests beside module tests or in root integration tests, following existing conventions.
- Put contracts/schemas with the module that owns them; explain cross-module contracts in `docs/`.
- Keep generated outputs out of module directories and out of Git unless a tiny golden fixture is required.
- Run formatting, static checks, unit/integration tests and deterministic replay before PR.
- Inspect CI, fix failures, and verify merge state. Never report a PR as merged without checking GitHub.
- Do not discard or rewrite historical source packages; preserve them under `archive/` or external Box references.

## Prompt creation
Before drafting any agent prompt, read the handout, current master plan, current module contract, relevant code and tests, and the latest project-state fixture. Prompts must name exact repository paths, expected interfaces, forbidden changes, acceptance tests, provenance requirements and deliverables. Prompts must not instruct an agent to invent missing science or bypass failed validation.

## Scientific research workflow
1. Search primary literature, NASA/ESA/JPL/National Academies, peer-reviewed reviews and data repositories.
2. Record exact claim, measured population, time period, units, method, uncertainty and caveats.
3. Separate observed solar-system constraints from extrapolated exoplanet priors and game tuning.
4. Add a source record before adding a numeric prior to Module 0.
5. Include tests for units, bounds, schema and sampling behavior.
6. Cite sources in code comments/docs and preserve URL/DOI in output provenance.

## Output workflow
Generated outputs belong in `outputs/<run_id>/`, with system/planet subfolders, run config, seeds, registry hashes, source-data version, checksums, validation report and summary index. Large archives may be uploaded to Box. Keep a small fixture under root `fixtures/` only when it is a compact golden regression input/output.

## Resume / state update
At the end of a work session update `fixtures/project_state.json` with: current branch/commit, completed tasks, tests and exact results, known blockers, next actions, active output/Box links and relevant source references. Also update docs changelog. Do not store secrets, access tokens or personal information.
