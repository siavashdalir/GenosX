# GenosX Documentation

Start with [Project RAG Guide](PROJECT_RAG_GUIDE.md). It defines how to retrieve the current project knowledge and where each subject is documented.

## Core documents
- [Master handout](GENOSX_HANDOUT.md) — project purpose, module boundaries and generation workflow.
- [Planetary evolution master plan](PLANETARY_EVOLUTION_MASTER_PLAN.md) — scientific target architecture, implemented scope and remaining acceptance gates.
- [JSON pipeline and module contract](JSON_PIPELINE_AND_MODULE_CONTRACT.md) — one JSON entry point from Module 0 through registered later modules.
- [Documentation maintenance](DOCS_MAINTENANCE_PROTOCOL.md) — how to revise canonical documentation in place.
- [Prompt engineering playbook](PROMPT_ENGINEERING_PLAYBOOK.md) — how prompts are assembled from current project knowledge.
- [Scientific sources and priors](SCIENTIFIC_SOURCES_AND_PRIORS.md) — evidence, empirical priors and applicability caveats.
- [Candidate implementation review](MODULE1_CANDIDATE_IMPLEMENTATION_REVIEW.md) — Claude/Gemini/CGPT design comparison.
- [Machine-readable knowledge index](knowledge_index.json) — task routing for retrieval.

## Decisions and prompts
- `decisions/` — durable architecture decisions; use [ADR template](decisions/ADR-TEMPLATE.md) when a separate decision record is genuinely useful.
- `prompts/` — reusable prompts linked to their baseline and expected deliverables.

## Current project state and outputs
- `../fixtures/project_state.json` — concise current-state snapshot, not a chronological log.
- `../fixtures/` — compact scenarios and regression fixtures.
- `../outputs/` — generated simulation artifacts and their local provenance/validation manifests.