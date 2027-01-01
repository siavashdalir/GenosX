# GenosX Generation Module Guidelines

## Status

**Status:** Normative design guidelines for new and materially revised generation modules.  
**Runtime enforcement:** Not yet implemented across GenosX.

These guidelines define what every generation or simulation module must document and, as the shared architecture is implemented, register at runtime. They apply to Module 0 providers, Module 1, Module 2, Module 3A and all future modules that create, transform, simulate or enrich scientific data.

The authoritative architecture is [Scientific Dependency, Formula Registry and Progressive Enrichment Architecture](SCIENTIFIC_DEPENDENCY_AND_ENRICHMENT_ARCHITECTURE.md).

## 1. Core rule

A generation procedure must never emit an unexplained scientific value.

For every generated or derived datum, the module must be able to identify:

- what the datum means;
- its unit and dimensional type;
- its spatial and temporal scope;
- whether it was supplied, observed, sampled, assumed, calculated, simulated, reconstructed or approximated;
- which inputs and assumptions contributed to it;
- which formula/model and version produced it;
- which other outputs depend on it;
- how it can be validated and, where applicable, recalculated.

The dependency relationship must be declared before execution and the actual lineage must be recorded during execution.

## 2. Required module documentation

Every generation module must maintain a canonical module guide containing the following sections. Existing authoritative documents may satisfy a section; do not duplicate the same content across files.

### 2.1 Identity and scientific ownership

- Stable module ID, name, version and status.
- Scientific responsibilities and explicit non-responsibilities.
- Authoritative owner for each output domain.
- Upstream and downstream module relationships.
- Capability IDs provided and consumed.

### 2.2 Inputs and outputs

For every public input and output, document:

- stable field/artifact/capability ID;
- schema and schema version;
- meaning, unit and dimensional constraints;
- coordinate reference system and spatial resolution, if spatial;
- time convention, interval and temporal resolution, if temporal;
- allowed/missing/unknown states;
- quality and uncertainty semantics;
- source and provenance requirements;
- compatibility and migration policy.

Large arrays and spatial/temporal artifacts should be stored as separate artifacts and referenced by stable IDs, not copied into oversized general-purpose JSON handoffs.

### 2.3 Scientific formula and model inventory

List every formula, algorithm, parameterization, solver and scientific model used by the module.

Each entry must link to or declare:

- stable ID and version;
- inputs/outputs and units;
- equation or model description;
- implementation path and code version/hash;
- assumptions and validity domain;
- source references and evidence status;
- uncertainty behavior;
- validation tests and numerical tolerances;
- known limitations;
- dependency and propagation declarations.

Do not duplicate a formula implementation already owned by another domain without documenting why. Reuse the registered authoritative implementation where its validity domain applies.

### 2.4 Dependency and influence declarations

Declare dependencies for all generated outputs, including:

- computational inputs;
- mathematical relationships;
- physical/chemical influences;
- constraints;
- conditional relationships;
- temporal/state transitions;
- validation dependencies.

For each relationship, specify direction, conditions, spatial/temporal scope, model/formula identity and propagation behavior. A vague statement such as “climate depends on gravity” is insufficient for executable propagation. State which climate quantities are affected, through which model, under what conditions, and whether recalculation or a simulation is required.

### 2.5 Generation and lineage behavior

Document the actual generation sequence and record at runtime:

- source artifact IDs and revisions;
- input datum identifiers and values or immutable references;
- formula/model IDs and versions;
- configuration and assumption identifiers;
- seed and stable deterministic substream keys;
- output artifact IDs and revisions;
- dependency edges used in that execution;
- code revision, run ID, hashes and validation outcomes.

Generation order must not accidentally change random streams for unrelated entities. Randomness must derive from stable identifiers and documented seed derivation.

### 2.6 Change propagation

For each output and dependency, define what happens when an upstream input, formula, model or assumption changes.

Select the applicable actions:

- direct recalculation;
- field/region recomputation;
- constraint reevaluation;
- equilibrium/coupled solve;
- time-dependent simulation rerun;
- dependent artifact invalidation;
- migration;
- scientific review;
- unsupported/no automatic propagation.

Declare which outputs remain valid and which become stale. If a safe propagation rule cannot be specified, the module must fail closed for that change and report the missing scientific rule.

### 2.7 Progressive enrichment

Every module that produces reusable artifacts must declare:

- capabilities it can provide;
- minimum source inputs required;
- supported spatial and temporal scopes/resolutions;
- whether each capability supports eager and/or lazy generation;
- historical compatibility and enrichment requirements;
- expected compute/storage costs where practical;
- failure and partial-result semantics;
- artifact versioning and supersession behavior.

A consumer requests a capability through a stable contract, not by reaching into another module's private file layout.

## 3. Required artifact and datum states

Do not overload a null value or numeric zero to communicate scientific availability.

At minimum, distinguish:

- **available**
- **not_generated**
- **unknown**
- **not_applicable**
- **insufficient_source_data**
- **insufficient_resolution**
- **incompatible**
- **stale**
- **generation_failed**
- **unsupported**

Each status must have documented semantics. Numeric zero is a valid measured or modeled value only when the scientific process establishes zero.

For historical recovery, also classify provenance as:

- **original**
- **reconstructed**
- **derived**
- **approximate**
- **regenerated**
- **unavailable**

A result's availability status and provenance class are separate dimensions.

## 4. Change request and propagation procedure

Before changing a canonical scientific input:

1. Create a typed change request that identifies the target datum/artifact revision.
2. Declare change semantics: physical scenario change, source correction, formula/model correction, assumption/prior change, representation migration or hypothetical branch.
3. Validate units, domain and authority to change the input.
4. Query the SDDG for direct and transitive impact, including conditional and spatial/temporal scope.
5. Resolve the required SFMR implementations and solver groups.
6. Identify missing dependencies, unsupported edges and artifacts that cannot be safely recomputed.
7. Produce a dry-run impact report and execution plan.
8. Obtain the required approval before canonical mutation.
9. Execute in dependency order and use registered solvers for coupled systems.
10. Validate outputs and invariants; publish a new immutable revision only after successful validation.
11. Preserve old artifacts and record supersession, hashes and complete lineage.

Hypothetical experiments must use isolated scenario branches. They must not overwrite canonical world state.

## 5. Formula/model quality requirements

- Check dimensional consistency and units at interfaces.
- Declare validity domains and boundary conditions.
- Distinguish established laws, empirical fits, approximations, game-scale proxies and hypotheses.
- Preserve scientific references and source quality.
- Test known reference cases, boundary cases, limiting behavior and invalid inputs.
- Define numerical tolerances and uncertainty propagation.
- Record solver convergence and conservation/invariant checks where relevant.
- Version formula/model changes; do not silently replace an implementation under the same identity.
- Do not execute AI-generated scientific code as authoritative until reviewed, registered, tested and approved under the project's implementation policy.

## 6. Cycles and coupled systems

A dependency cycle must be classified as either:

- a genuine coupled physical/chemical feedback system; or
- an unintended software dependency cycle.

Genuine feedback requires a registered coupled model/solver with explicit state variables, equations, initialization, boundary conditions, convergence criteria, numerical tolerances, failure semantics and validation. Unintended cycles must be resolved in module architecture.

The graph must not pretend every scientific process is a one-way calculation chain.

## 7. Reproducibility and revision rules

- Keep entity identity separate from artifact and world revision.
- Do not destructively overwrite published scientific artifacts.
- Record all model/formula versions, configuration, source revisions, seed derivation and code revision.
- Reuse existing artifacts only when their dependency fingerprints remain valid.
- Mark downstream results stale when their governing inputs/models change.
- Publish related outputs as a consistent revision; do not expose a partially updated state as complete.
- Document platform-dependent numerical reproducibility limits.

## 8. Required tests for each generation module

Every module must provide tests for:

1. schema and unit validation;
2. deterministic replay and stable random-stream derivation;
3. formula/model reference cases and validity boundaries;
4. graph node/edge registration for a generation path;
5. actual lineage matching the declared dependency contract;
6. direct dependency impact analysis;
7. conditional dependency activation/deactivation;
8. spatial/temporal scope limiting unnecessary recomputation;
9. stale-artifact invalidation when an upstream input or model changes;
10. unaffected-artifact preservation;
11. coupled-system convergence and non-convergence behavior, where applicable;
12. uncertainty propagation or explicit uncertainty limitations;
13. missing/unknown/incompatible source-data behavior;
14. immutable prior revisions and reproducible enrichment;
15. downstream consumer contract compatibility.

Tests must distinguish software correctness from empirical scientific validation. Passing unit and integration tests does not prove that a model is observationally calibrated.

## 9. Definition of done for a new generation capability

A new capability is not complete merely because it writes a new field or file. It is complete only when:

- its scientific owner and public contract are documented;
- its formula/model is registered or explicitly identified as not yet executable;
- its input/output units, scopes, assumptions and uncertainty are specified;
- its dependency relationships are declared;
- runtime lineage is recorded;
- propagation and invalidation behavior is defined;
- artifacts are versioned and immutable;
- validators and tests cover normal and failure behavior;
- historical compatibility is assessed;
- downstream consumers can request and validate it without depending on private file paths.

## 10. Rollout policy

These guidelines are the target standard. Do not claim existing modules comply until code, schemas, tests and runtime evidence demonstrate compliance.

Adopt them incrementally:

1. Apply the documentation requirements immediately to new and materially changed generation procedures.
2. Define common schemas and registries before introducing automatic propagation.
3. Pilot graph/lineage registration in one bounded Module 1 generation path.
4. Pilot formula registration using existing, well-understood calculations.
5. Add read-only impact analysis before enabling mutation.
6. Add controlled recalculation and PEE enrichment after the dry-run path is validated.
7. Extend the same interfaces to all modules and enforce compliance in CI.

See the [architecture specification](SCIENTIFIC_DEPENDENCY_AND_ENRICHMENT_ARCHITECTURE.md) for the complete component and lifecycle design.
