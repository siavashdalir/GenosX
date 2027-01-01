# GenosX Module 1 — Final Hybrid Release (v3.1.0)

This is the selected and reconciled Module 1 release for GenosX. It preserves the validated CGPT causal generation core and generated reference outputs, reorganizes the source into domain modules following the cleaner Gemini subsystem layout, and adds the comparative decisions and regression guards arising from the Claude/Gemini/CGPT review.

**Start here:**
- [Independent Technical Review Brief](docs/INDEPENDENT_REVIEW_BRIEF.md) — concise orientation for an independent LLM/reviewer, including Module 1 purpose, architecture, data flow, scientific boundaries, validation status and EV-01/EV-02 separation.
- [Complete Technical and Operating Guide](docs/MODULE1_COMPLETE_GUIDE.md) — detailed scientific procedure, execution order, artifacts, downstream contracts, validation workflow and limitations.

## Strict dependencies

Module 0 is a required sibling module. It is not copied, mocked, or patched by Module 1. In the GenosX repository, install with the repository paths:

```bash
python -m pip install -e ".[dev]"
PYTHONPATH=../0_registry/code:code MODULE0_DATA_DIR=../0_registry/data pytest -q
```

The runtime requires `Module0Registry.require_live_snapshot()` to report `ready_immutable`, `any_fallback == False`, and no cross-reference warnings. Missing elements remain zero; world nudging never fabricates a starter chemistry inventory.

## Generate six canonical worlds

Run from `modules/1_worlds/`:

```bash
module1-world-engine generate-many \
  --configs fixtures/six_worlds \
  --output-root outputs/module1 \
  --module0-data-dir ../0_registry/data \
  --module0-archive ../0_registry/module0_v3_final_hybrid.zip
```

The reference outputs attached to this release were produced at 64×128 for the six-world batch. Earth Prime also has a separate 96×192 high-resolution validation run. The generator default remains 96×192.

## Validate an output bundle

```bash
module1-world-engine validate --world-dir outputs/module1/earth_prime
```

## Observational calibration foundation (opt-in)

The active source tree now includes isolated, versioned calibration utilities for:
- importing and provenance-checking the published Lupus ALMA Survey I tables;
- acquiring target-specific Kepler Q1–Q17 DR25 source assets without executing the archive bulk-download script;
- building/verifying Kepler DR25 completeness products and applying geometric-transit and pipeline-recovery observation operators;
- forward-simulating Lupus-like 890 μm continuum observations with explicit nuisance parameters and censoring;
- evaluating an Earth-reference long-lived radiogenic-heating benchmark;
- calculating surface gravity with explicit uncertainty handling and fixed-column isothermal hydrostatic profiles;
- providing opt-in impact-event, thermal-evolution, geological-boundary and planetary-history utilities, backed by a versioned Module 0 planetary-prior dataset.

These utilities are opt-in scientific tooling. They do not run during ordinary world generation or replace the v3.1.0 WorldEngine pipeline, and they do not alter canonical world outputs or constitute an empirical calibration or production-readiness claim. Source-data downloads must be explicitly requested and are stored outside the repository checkout. The Kepler builder requires the optional dependencies in `.[kepler-dr25]`; JSON Schema validation is provided by the base project dependency. The Lupus request contract is under `contracts/schemas/`.

Focused tests live beside the Module 1 tests. They have been ported but have not yet been executed in this environment; see the validation record before relying on them.

## Layout

- `code/module1_world_engine/`: engine, geophysics, surface grid, climate, hydrology, geochemistry, biome, geology, pocket, serialization and validation subsystems.
- `tests/`: strict live Module 0 integration tests, determinism, six-world contract, physical sanity and bounded nudge checks.
- `fixtures/six_worlds/`: canonical reference configurations.
- `docs/`: independent review brief, complete operating guide, schema/API, assumptions, implementation rationale, validation and cross-module evidence.

The active v3.1.0 release is on `main`. The EV-01/EV-02 stellar-system ensemble extension is separate on `feat/module1-ensemble-validation`; it is not part of this release, and its full production output batch has not yet been generated. See the [Independent Technical Review Brief](docs/INDEPENDENT_REVIEW_BRIEF.md) for the exact distinction and current evidence boundary.

See [Comparative Review](docs/COMPARATIVE_REVIEW.md) for candidate-by-candidate analysis and merge rationale.
