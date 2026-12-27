# Documentation Maintenance Protocol

## Non-negotiable rule
Documentation is a maintained subsystem of GenosX. Every code generation, simulation generation, research update, algorithm change, schema change, test change, release or workflow change must trigger a documentation impact review. Documentation updates belong in the same branch and PR as the work they describe.

## What must be updated

| Change type | Required updates |
|---|---|
| Every simulation run (success/failure/partial) | run record, project state, output manifest/checksums, validation status |
| New or changed algorithm | domain/algorithm guide, relevant ADR if decision is durable, module README/API docs, changelog |
| Scientific parameter/source | Module 0 source metadata, scientific source index, domain guide, uncertainty/applicability notes, tests |
| Input/output/schema/API change | schema/contract, examples, migration notes, downstream compatibility docs/tests, changelog |
| New module/subsystem | handout, master plan, module README/manifest, knowledge index, dependency map |
| Prompt workflow change | prompt playbook, RAG guide, reusable prompt template |
| Directory/repository workflow change | RAG guide, handout, knowledge index and CI/docs checks |
| Bug fix or validation change | tests, relevant docs if behavior/limitations changed, work log |
| Release/merge | changelog, release notes, project state, source/output provenance |

## Per-generation lifecycle
1. **Prepare:** allocate run ID; capture git commit, config, seed, registry snapshot hash, schema versions and environment.
2. **Execute:** store outputs outside modules; preserve deterministic random-stream metadata.
3. **Validate:** record tests, physical invariants, statistical calibration, schema validation and downstream contract results.
4. **Record:** write immutable run record and checksums. If outputs are large, upload them to Box and store the exact folder/file IDs and checksums in Git.
5. **Interpret:** update domain guides only when the run reveals a new result, calibration shift, limitation or model change. Do not rewrite stable background text for every routine run.
6. **Synchronize:** update project state, changelog/work log where applicable and knowledge index if retrieval structure changed.
7. **Review:** ensure docs do not claim more than the code/tests/results demonstrate.

## Required run record fields
- run ID and timestamp (UTC);
- status: planned/running/succeeded/failed/partial;
- command and normalized configuration;
- requested and actual system/planet counts;
- master seed and random-stream derivation;
- Git commit and dirty-tree state;
- Module 0 registry version, snapshot hash and source-prior version;
- Module 1/API/schema version and fidelity tier;
- runtime/dependency/platform information;
- outputs, checksums, storage locations and Box identifiers;
- validation suite names, exact commands, pass/fail counts and report locations;
- warnings, approximations, failures and known limitations;
- next actions and links to relevant docs/ADRs.

## Documentation quality standard
- Explain both **what** the system does and **why** it does it.
- Distinguish implemented behavior from planned behavior.
- State assumptions, units, coordinate/time conventions, validity ranges and uncertainty.
- Link each scientific claim to a source ID and bibliographic entry.
- Include diagrams or pseudocode where they materially clarify complex pipelines.
- Prefer focused domain guides over one enormous document.
- Use stable IDs and relative repository links.
- Date/version documents when their contents are release-specific.
- Remove stale statements in the same change that makes them stale.
- Never copy transient chat history into canonical docs; extract durable decisions and verified facts.

## Documentation review gate
A PR is not ready when:
- code and docs disagree;
- changed interfaces lack schema/API updates;
- scientific numbers lack source/applicability/uncertainty;
- generated outputs lack a run record;
- a prompt/playbook references nonexistent paths;
- project state or retrieval index points to stale files;
- validation is described as successful without actual evidence.

## Ownership
The author of a code/data/generation change owns its documentation updates. The reviewer checks accuracy and completeness. The project RAG guide defines process; module contracts define interfaces; source code/tests define implemented behavior.
