# GenosX Project RAG and Working Guide

This is the entry point for any agent or contributor resuming GenosX. Read this file first, then follow the task-specific routing below. Repository source, versioned contracts, tests and current domain documentation are authoritative. This guide is a retrieval map, not a substitute for inspecting the relevant implementation.

## Mandatory startup sequence
1. Read `docs/GENOSX_HANDOUT.md`.
2. Read `docs/PLANETARY_EVOLUTION_MASTER_PLAN.md`.
3. For generation-module or cross-module architecture work, read `docs/SCIENTIFIC_DEPENDENCY_AND_ENRICHMENT_ARCHITECTURE.md` and `docs/GENERATION_MODULE_GUIDELINES.md`; also read the owning module's generation/enrichment guide.
4. Read `docs/SCIENTIFIC_SOURCES_AND_PRIORS.md` before changing scientific values or algorithms.
5. Read `fixtures/project_state.json` for the current project snapshot.
6. Read the relevant module manifest, README, public API/schema, source and tests.
7. Check the target GitHub branch, open PRs and latest CI before editing.
8. Inspect the exact current Module 0 snapshot and Module 1 source. Do not rely only on summaries or prior chat context.

## Where knowledge lives
- Canonical chemistry, matter, physical/exotic primitives, ecological rules and morphology: `modules/0_registry/data/0a..0f` and `modules/0_registry/code/module0_registry/`.
- Module 0 contract and validation: `modules/0_registry/contracts/` and `tests/0_registry/`.
- Planetary generation and world environment: `modules/1_worlds/code/module1_world_engine/`.
- Scientific sources and empirical priors: `docs/SCIENTIFIC_SOURCES_AND_PRIORS.md` and versioned data under Module 0.
- Current project status and compact fixtures: root `fixtures/`.
- Generated simulation outputs: root `outputs/`; never store bulky generated worlds inside a module.
- Architecture, domain explanations, operating instructions and prompt guidance: root `docs/`.
- JSON-driven whole-project orchestration and module adapter contract: `docs/JSON_PIPELINE_AND_MODULE_CONTRACT.md`.
- Cross-module scientific dependencies, formula/model governance, change propagation and progressive enrichment: `docs/SCIENTIFIC_DEPENDENCY_AND_ENRICHMENT_ARCHITECTURE.md`.
- Required practices for every generation/simulation module: `docs/GENERATION_MODULE_GUIDELINES.md` and the owning module's `GENERATION_AND_ENRICHMENT_GUIDELINES.md`.

## Documentation is the live knowledge base
**Edit the existing canonical section when knowledge changes. Do not append dated change entries, numbered update records, session histories or duplicate explanations.** If a new result changes the content of section 3.1, revise section 3.1 in place so it describes the current model. Remove obsolete statements, assumptions and examples in the same edit. Add a new section only when the subject genuinely has no appropriate home.

Each document should explain the current state of its subject: purpose, implementation, rationale, equations/algorithms, inputs and outputs, assumptions, limits, evidence and relevant code/tests. Keep the document's existing organization and numbering stable where possible; renumber only when the structure itself changes.

### Documentation ownership and update rules
- Algorithm or behavior change: edit the relevant domain/algorithm guide and module README/API documentation. For cross-module execution changes, also revise `JSON_PIPELINE_AND_MODULE_CONTRACT.md` and the top-level handout.
- Scientific value or source change: edit the relevant scientific-source entry and the affected Module 0 data description; include units, applicability, uncertainty and source.
- Input/output/schema/API change: edit the owning contract/schema and its examples and compatibility guidance.
- Architecture decision: update the relevant architecture section or ADR only when a durable decision needs a dedicated record.
- Prompt workflow change: edit the applicable section of this guide or `PROMPT_ENGINEERING_PLAYBOOK.md`.
- Directory or repository workflow change: update this guide, the handout and `knowledge_index.json` so paths and retrieval instructions stay accurate.
- Tests: treat source and tests as the evidence of actual behavior; update docs when the behavior, assumptions or usage described by docs changes.
- Simulation generation: put generated artifacts in `outputs/` and maintain the output's own manifest/provenance. Do not create a separate narrative run log or a documentation entry for every execution.

Do not update a document merely to say that something changed. Update it because the current explanation, instructions, data, interface or supported behavior needs to be different.

## Box policy
Use Box for bulky generated output archives, large comparison packages, research bundles and release handoffs that should not inflate Git. Locate the correct GenosX Box folder first; inspect its children before writing. Keep source code and canonical schemas in GitHub, not Box. Store exact Box links and item IDs in the relevant output manifest or handout when needed. Never overwrite or reorganize unrelated Box content. Use descriptive release folders with separate `outputs/`, `reports/` and (when needed) `research/` subfolders.

## GitHub policy
- Repository: `siavashdalir/GenosX`.
- Read the target branch and current tree before changes.
- Create a focused branch from current `main`; do not work directly on `main`.
- Put reusable code in the relevant `modules/<id>_<name>/code/` package.
- Put tests beside module tests or in root integration tests, following existing conventions.
- Put contracts/schemas with the module that owns them; explain cross-module contracts in `docs/`.
- Keep generated outputs out of module directories and out of Git unless a tiny golden fixture is required.
- Run formatting, static checks, unit/integration tests and deterministic replay before PR.
- Inspect CI, fix failures, and verify merge state. Never report a PR as merged without checking GitHub.
- Preserve historical source packages under `archive/` or external Box references when they remain useful; do not let historical versions displace the current canonical implementation.

## Prompt creation
Before drafting an agent prompt, read the handout, current master plan, current module contract, relevant code and tests, and the latest project-state snapshot. Prompts must name exact repository paths, expected interfaces, forbidden changes, acceptance tests, provenance requirements and deliverables. Prompts must not instruct an agent to invent missing science or bypass failed validation.

## Scientific research workflow
1. Search primary literature, NASA/ESA/JPL/National Academies, peer-reviewed reviews and data repositories.
2. For each scientific claim, capture the measured population, time period, units, method, uncertainty and caveats.
3. Separate observed Solar System constraints from extrapolated exoplanet priors and game tuning.
4. Update the existing scientific-source entry before introducing or changing a numeric prior in Module 0.
5. Include tests for units, bounds, schema and sampling behavior.
6. Cite sources in the relevant domain documentation and preserve URL/DOI and provenance with generated outputs.

## Output workflow
Generated outputs belong in `outputs/<descriptive_run_name>/`, with system/planet subfolders, generation configuration, seeds, registry hashes, source-data version, checksums, validation report and summary index. Large archives may be uploaded to Box. Keep only compact golden regression inputs/outputs under root `fixtures/`.

## Current project state
`fixtures/project_state.json` is a concise snapshot of the current focus, implemented capabilities, known limitations and next engineering priorities. Edit those fields in place when the actual project state changes. It is not a chronological diary; do not append session notes, change numbers or per-run history.

## Prompt engineering retrieval rule
Before writing any substantial prompt, follow `docs/PROMPT_ENGINEERING_PLAYBOOK.md`. Retrieve the current handout, project-state snapshot, master plan, relevant ADRs, module contract/schema, source/tests and scientific sources. Prompts must specify exact paths, baseline commit, scope, interfaces, forbidden changes, acceptance tests, required in-place documentation updates, provenance and stop conditions.

## Quality gate
A change is not ready if code and documentation disagree, changed interfaces lack contract/schema updates, scientific values lack sources/applicability/uncertainty, output artifacts lack their own provenance/validation manifest, prompt references are stale, or the project-state/index points to missing files. Update canonical documents in place in the same branch/PR as the implementation.