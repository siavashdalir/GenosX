# Documentation Maintenance

## Principle
GenosX documentation describes the current system. It is a maintained knowledge base, not a journal of edits. When implementation or understanding changes, revise the relevant existing section directly. Do not append dated update entries, numbered change records, session summaries or duplicate versions of the same explanation.

## How to update a document
1. Find the existing section that owns the subject.
2. Read the whole section and the related source, tests, contracts and scientific references.
3. Rewrite that section so it accurately describes the current behavior and rationale.
4. Remove obsolete claims, superseded algorithms, stale paths and contradictory examples.
5. Update cross-references, tables, equations, examples and diagrams affected by the change.
6. Add a new section only if the subject has no suitable existing home.
7. Check that the updated document agrees with source code, tests and schemas.

Preserve useful headings and numbering. For example, if section `3.1` describes the old impact model, replace its contents with the current impact model; do not add `3.1.1 Update 14` or a dated paragraph explaining that the section was changed.

## Which canonical document owns each subject
| Subject that changed | Edit the current authoritative location |
|---|---|
| Project purpose, module boundaries, overall workflow | `docs/GENOSX_HANDOUT.md` |
| Target architecture, subsystem responsibilities and roadmap | `docs/PLANETARY_EVOLUTION_MASTER_PLAN.md` |
| Scientific evidence, numeric priors and applicability | `docs/SCIENTIFIC_SOURCES_AND_PRIORS.md` and the owning Module 0 data documentation |
| Algorithm, physical assumptions, model limits and domain behavior | The relevant domain guide and module README |
| Cross-module scientific dependencies, formula/model registry, change propagation and enrichment architecture | `docs/SCIENTIFIC_DEPENDENCY_AND_ENRICHMENT_ARCHITECTURE.md` |
| Generation-module documentation and implementation requirements | `docs/GENERATION_MODULE_GUIDELINES.md` and the owning module's generation guide |
| Public inputs, outputs and compatibility | The owning contract/schema and API documentation |
| Long-lived architecture choice | The relevant ADR or existing architecture section |
| Prompt construction and agent handoff | `docs/PROMPT_ENGINEERING_PLAYBOOK.md` |
| Retrieval paths and working procedure | `docs/PROJECT_RAG_GUIDE.md` and `docs/knowledge_index.json` |
| Current progress, actual capabilities, blockers and next priorities | `fixtures/project_state.json` |

## Simulation outputs
Generated artifacts must carry enough provenance to be interpreted and reproduced: configuration, seed, code revision, Module 0 snapshot/prior version, schema version, output checksums and validation results. Store this information in the output's own manifest beside the generated data. Do not create a separate documentation run record for every generation, and do not add a documentation entry just to report that a run happened.

Update the relevant domain documentation only when a run changes the supported scientific interpretation, calibration, model assumptions, algorithm behavior or known limitations. Update `fixtures/project_state.json` only when the project's actual capabilities, blockers or priorities change.

## Documentation quality standard
- Explain what the current system does and why it does it.
- Distinguish implemented behavior from planned behavior.
- State assumptions, units, coordinate/time conventions, validity ranges and uncertainty.
- Link scientific claims to source IDs and bibliographic entries.
- Include diagrams or pseudocode where they materially clarify complex pipelines.
- Prefer focused domain guides over one enormous document.
- Use stable relative repository links.
- Remove stale statements in the same edit that makes them stale.
- Do not copy transient chat history into canonical docs; retain only durable knowledge that helps implement, validate or use the system.
- Avoid update logs, change-number headings, duplicated historical descriptions and prose whose only purpose is to narrate edits.

## Review gate
Documentation is ready when it accurately describes the current code, interfaces, scientific evidence, outputs and workflows; relevant links resolve; and no obsolete description remains alongside the new one. CI checks structural consistency, while the author and reviewer check technical accuracy.