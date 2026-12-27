# Machine-Readable Contracts and Capability Registries

## Status
Initial contract and registry foundation implemented; the complete PEE/SDDG/SFMR/SAR/SCPE runtime is not yet implemented.

## Ownership
Module 0 owns 0A-0F domain semantics and its snapshot contract. Module 1 owns planetary generation, world/history schemas and its EV validation work packages. The root registry indexes module-owned declarations; it does not redefine domain science. EV-01, EV-02 and EV-03 are Module 1 Ensemble Validation capabilities, not separate modules.

## Canonical files
- `contracts/registry.json`: root registry index.
- `core/genosx_core/registry.py`: typed contracts, deterministic registry loader, capability resolver and JSON Schema port validation.
- `modules/0_registry/contracts/module_contract.json`: Module 0 capability declaration.
- `modules/1_worlds/contracts/module_contract.json`: Module 1 and EV capability declarations.
- `contracts/schemas/`: shared request/result schemas.
- Existing Module 0 and Module 1 domain schemas remain authoritative.

## Guarantees
Stable identifiers and exact versions; duplicate/ownership/dependency/reference errors fail closed; loading does not import implementations; JSON Schema ports are validated; domain objects remain validated by their owning module; inactive capabilities are excluded by default.

## Initial registrations
Module 0 live snapshot loader; Module 1 system and single-system generation; EV-01 catalogue sizing; EV-02 formation audit; EV-03 ensemble diagnostics.

## Next gates
Integrate resolution into the JSON pipeline; add typed runtime envelopes and adapter policy; implement PEE resolve/validate/plan/enrich/publish; implement SDDG runtime lineage, SFMR scientific model metadata, SAR artifact identity and SCPE impact/recomputation planning.
