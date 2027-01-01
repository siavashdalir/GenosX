# Machine-Readable Contracts and Capability Registries

## Status
Initial contracts, shared capability executor, PEE orchestration, persistent SAR, typed SDDG, versioned SFMR metadata and SCPE dry-run planning with conservative scope evaluation implemented. Scientific model execution and automatic change propagation remain disabled.

## Ownership
Module 0 owns 0A-0F domain semantics and its snapshot contract. Module 1 owns planetary generation, world/history schemas and its EV validation work packages. The root registry indexes module-owned declarations; it does not redefine domain science. EV-01, EV-02 and EV-03 are Module 1 Ensemble Validation capabilities, not separate modules.

## Canonical files
- `contracts/registry.json`: root registry index.
- `core/genosx_core/registry.py`: typed contracts, deterministic registry loader, capability resolver and JSON Schema port validation.
- `core/genosx_core/executor.py`: common adapter execution protocol and fail-closed external-review gate.
- `core/genosx_core/pee.py`: resolve, validate, plan, enrich and artifact-receipt orchestration.
- `core/genosx_core/sar.py`: persistent immutable artifact revisions and content-integrity lookup.
- `core/genosx_core/sddg.py`: typed runtime dependency graph, lineage registration and impact queries.
- `core/genosx_core/sfmr.py`: exact-version scientific formula/model metadata registry.
- `core/genosx_core/scpe.py`: review-only change-impact and recomputation planning, including explicit conditional, entity/region and Myr-interval scope evaluation plus exact SFMR coupled-solver contract checks for affected feedback groups.
- `modules/1_worlds/code/module1_world_engine/gravity.py`: bounded Newtonian surface gravity with optional mass-radius covariance, named missing-input errors, fixed-column isothermal hydrostatic profile and altitude-specific pressure uncertainty.
- `modules/1_worlds/contracts/scientific_models.json`: Module 1-owned initial scientific model declarations.
- `modules/0_registry/contracts/module_contract.json`: Module 0 capability declaration.
- `modules/1_worlds/contracts/module_contract.json`: Module 1 and EV capability declarations.
- `contracts/schemas/`: shared request/result schemas.
- Existing Module 0 and Module 1 domain schemas remain authoritative.

## Guarantees
Stable identifiers and exact versions; duplicate/ownership/dependency/reference errors fail closed; loading does not import implementations; JSON Schema ports are validated; domain objects remain validated by their owning module; inactive capabilities are excluded by default.

## Initial registrations
Module 0 live snapshot loader; Module 1 system and single-system generation; EV-01 catalogue sizing; EV-02 formation audit; EV-03 ensemble diagnostics.

## Current runtime behavior
Module 0 live-snapshot bootstrap and Module 1 generation use registered adapters. Module 1 generation is orchestrated through PEE and its pipeline manifest records persistent SAR artifact receipts, provenance and SDDG lineage receipts. PEE defaults to the SQLite-backed SAR adapter at `.genosx/sar.sqlite3`, configurable with `GENOSX_SAR_PATH`; the in-memory registrar remains available as an explicit test adapter. SAR stores immutable JSON-compatible artifact revisions, supports lookup by artifact ID/content hash and verifies content integrity. When PEE provenance includes an input fingerprint, SAR writes a versioned lineage-outbox event in the same transaction as the artifact revisions. SDDG projects these events at least once with idempotent node/edge writes; PEE blocks completion when the current request's lineage event cannot be reconciled. Graph projection and outbox acknowledgement are still separate transactions, and no background retry worker or complete legacy-artifact audit exists.

SDDG persists typed nodes/edges, supports upstream/downstream and impact queries, detects feedback components, and receives PEE input-fingerprint and artifact-lineage records. SCPE remains review-only. It evaluates declared equality, entity/region and Myr-interval scopes, and can validate exact SFMR solver contracts for affected strongly connected dependency groups. Solver plans report missing state variables, initial-condition sources and boundary-condition sources; no solver is executed or currently registered as an executable Module 1 capability. Gravity/hydrostatic calculations now report named missing inputs, support declared mass-radius and temperature-molar-mass covariance pairs, and expose altitude-specific pressure uncertainty. The two-reservoir thermal model now applies core-mantle conductance over an explicit core-mantle boundary area using the configured `core_radius_fraction` (default 0.55, a provisional Earth-like prior). The history adapter separates radiogenic and tidal heat inputs and records their provenance; the default radiogenic source remains a mass-scaled aggregate prior with one decay half-life, and the default tidal source remains a constant moon-derived proxy. Cross-pair covariance and variable-gravity atmosphere models remain outside this bounded proof; thermal source and structural priors still require planetary-specific calibration.

EV-02 carries an `external_production_review` execution gate. Both PEE and the low-level executor require a Claude `production_ready` attestation tied to the exact code commit SHA. EV-02 must not be executed until that review exists and matches the selected commit.

## Next gates
1. Scientifically calibrate formation and thermal models against independent observational/benchmark datasets; keep all four current SFMR definitions pending until evidence meets the documented acceptance criteria.
2. Add and validate domain-specific coupled-solver contracts only after required physical models, state variables, initial/boundary conditions and conservation checks are defensible.
3. Complete SAR/SDDG reconciliation with a full legacy-artifact audit, operational retry policy and a single-transaction shared-SQLite projection/acknowledgement path or equivalent recovery proof.
4. Extend PEE's capability resolution and controlled enrichment-provider behavior without weakening immutable artifact or execution-gate guarantees.

The bounded gravity proof registers Newtonian spherical surface gravity and fixed-column isothermal hydrostatic formulas in the Module 1 SFMR catalog. Both remain `validation_status=pending` and `executable_authority=false`. The proof is not production recalculation authority.
