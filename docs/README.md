# GenosX Documentation Index

Start with [Project RAG Guide](PROJECT_RAG_GUIDE.md). The guide defines mandatory reading and routes tasks through the repository knowledge base.

## Core documents
- [Master handout](GENOSX_HANDOUT.md) — purpose, module boundaries and baseline.
- [Planetary evolution master plan](PLANETARY_EVOLUTION_MASTER_PLAN.md) — target architecture and acceptance gates.
- [Documentation maintenance protocol](DOCS_MAINTENANCE_PROTOCOL.md) — mandatory updates on every generation and code change.
- [Prompt engineering playbook](PROMPT_ENGINEERING_PLAYBOOK.md) — how prompts are assembled from current project knowledge.
- [Scientific sources and priors](SCIENTIFIC_SOURCES_AND_PRIORS.md) — source index and empirical caveats.
- [Candidate implementation review](MODULE1_CANDIDATE_IMPLEMENTATION_REVIEW.md) — Claude/Gemini/CGPT design comparison.
- [Machine-readable knowledge index](knowledge_index.json) — task routing for retrieval.
- [Changelog](CHANGELOG.md) and [work log](WORK_LOG.md) — durable project history.

## Decisions and prompts
- `decisions/` — Architecture Decision Records (ADRs); use [ADR template](decisions/ADR-TEMPLATE.md).
- `prompts/` — reusable multi-stage prompts, each linked to its baseline and required deliverables.

## Execution memory
- `../fixtures/project_state.json` — current project state.
- `../fixtures/runs/` — immutable run records, with one record per generation attempt.
