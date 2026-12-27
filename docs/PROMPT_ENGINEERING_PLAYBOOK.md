# GenosX Prompt Engineering Playbook

## Purpose
Prompts are generated from the current repository knowledge, not from memory or guesswork. This playbook defines how an agent constructs reliable prompts for research, implementation, testing, generation and review.

## Required context retrieval
Before writing a prompt, read:
1. `docs/PROJECT_RAG_GUIDE.md`
2. `docs/GENOSX_HANDOUT.md`
3. `fixtures/project_state.json`
4. `docs/PLANETARY_EVOLUTION_MASTER_PLAN.md`
5. Relevant ADRs in `docs/decisions/`
6. The target module's manifest, README, contract/schema and public API
7. The exact source files and tests to be changed
8. `docs/SCIENTIFIC_SOURCES_AND_PRIORS.md` and original references for scientific work
9. Latest run record and CI results for related behavior

Do not rely on an old prompt if its baseline commit or referenced paths no longer match.

## Prompt construction template
Every substantial prompt must include:
- **Role and objective:** what the agent is responsible for.
- **Baseline:** repository, branch, commit and relevant module versions.
- **Context:** exact documents, code, data and tests to read first.
- **Scope:** what to implement and what not to implement.
- **Design constraints:** module boundaries, determinism, units, error behavior, provenance and compatibility.
- **Scientific requirements:** source quality, uncertainty, applicability, equations and explicit distinction between evidence and assumptions.
- **Interfaces:** input/output schemas, public functions and versioning expectations.
- **Acceptance criteria:** testable outcomes, including edge cases and statistical/ensemble criteria.
- **Documentation deliverables:** domain docs, API/schema docs, ADR, changelog, run record, project state and knowledge index as applicable.
- **Validation commands:** exact commands to run and required evidence.
- **Stop conditions:** missing data, contradictory requirements, failed assumptions or unverified dependencies must be reported, not guessed around.
- **Final report:** files changed, design rationale, tests/results, known limitations, docs updated and next actions.

## Prompt types
- Research prompt: questions, target populations, preferred source hierarchy, data extraction schema, uncertainty and source ledger.
- Implementation prompt: exact module boundary, contracts, files, algorithms, failure behavior and tests.
- Generation prompt: seed, config, requested counts, fidelity tier, output path, manifest and reproducibility requirements.
- Review prompt: inspect actual source and tests, compare against contracts, identify correctness gaps and provide evidence with paths/line references.
- Migration prompt: old/new schemas, compatibility window, migration code, rollback and versioned tests.

## Quality rules
- One prompt should have one primary objective and bounded secondary tasks.
- Use exact repository paths and stable identifiers.
- Do not paste the entire handout into every prompt; instruct the agent to read the canonical docs and retrieve only relevant sections.
- Never use generated output as proof of source correctness without linking it to the exact commit and config.
- Require docs and tests in the same change as implementation.
- If the prompt is intended for Gemini/Claude/other agents, request machine-readable deliverables and a concise handoff report so results can be compared consistently.
- Prompts must not ask an agent to bypass tests, fabricate scientific values or silently change module contracts.

## Prompt preflight
Before sending, verify:
- [ ] Current baseline commit is correct.
- [ ] Every referenced path exists.
- [ ] Input files and permissions are available.
- [ ] Interfaces and ownership boundaries are unambiguous.
- [ ] Acceptance tests can actually be run.
- [ ] Required documentation outputs are listed.
- [ ] Stop conditions and uncertainty reporting are explicit.
