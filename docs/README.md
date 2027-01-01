# GenosX Documentation

Start with [Project RAG Guide](PROJECT_RAG_GUIDE.md). It defines how to retrieve the current project knowledge and where each subject is documented.

## Core documents
- [Master handout](GENOSX_HANDOUT.md) — project purpose, module boundaries and generation workflow.
- [Main integration sandbox review handout](reviews/GENOSX_MAIN_INTEGRATION_SANDBOX_REVIEW.md) — exact main merge baseline, clone/verification steps, safe test sequence, EV-01–EV-07 review scope and release boundaries.
- [Planetary evolution master plan](PLANETARY_EVOLUTION_MASTER_PLAN.md) — scientific target architecture, implemented scope and remaining acceptance gates.
- [Scientific dependency, formula registry and progressive enrichment architecture](SCIENTIFIC_DEPENDENCY_AND_ENRICHMENT_ARCHITECTURE.md) — SDDG, SFMR, SAR, SCPE, solver framework and PEE target architecture; explicitly distinguishes specification from implementation.
- [Generation module guidelines](GENERATION_MODULE_GUIDELINES.md) — cross-module requirements for scientific ownership, formulas/models, dependency declarations, runtime lineage, change propagation, enrichment and tests.
- [JSON pipeline and module contract](JSON_PIPELINE_AND_MODULE_CONTRACT.md) — one JSON entry point from Module 0 through registered later modules.
- [Documentation maintenance](DOCS_MAINTENANCE_PROTOCOL.md) — how to revise canonical documentation in place.
- [Prompt engineering playbook](PROMPT_ENGINEERING_PLAYBOOK.md) — how prompts are assembled from current project knowledge.
- [Scientific sources and priors](SCIENTIFIC_SOURCES_AND_PRIORS.md) — evidence, empirical priors and applicability caveats.
- [Module 1 generation and enrichment guidelines](../modules/1_worlds/docs/GENERATION_AND_ENRICHMENT_GUIDELINES.md) — Module 1's domain-specific application and gravity/mineral examples.
- [Candidate implementation review](MODULE1_CANDIDATE_IMPLEMENTATION_REVIEW.md) — Claude/Gemini/CGPT design comparison.
- [Machine-readable knowledge index](knowledge_index.json) — task routing for retrieval.

- [Machine-readable contracts and capability registries](MACHINE_READABLE_CONTRACTS_AND_REGISTRIES.md) — module-owned contracts, versioned capability declarations and registry validation.

## Decisions and prompts
- `decisions/` — durable architecture decisions; use [ADR template](decisions/ADR-TEMPLATE.md) when a separate decision record is genuinely useful.
- `prompts/` — reusable prompts linked to their baseline and expected deliverables.

## Current project state and outputs
- `../fixtures/project_state.json` — concise current-state snapshot, not a chronological log.
- `../fixtures/` — compact scenarios and regression fixtures.
- `../outputs/` — generated simulation artifacts and their local provenance/validation manifests.