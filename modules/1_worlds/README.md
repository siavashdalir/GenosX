# GenosX Module 1 — Final Hybrid Release (v3.1.0)

This is the selected and reconciled Module 1 release for GenosX. It preserves the validated CGPT causal generation core and generated reference outputs, reorganizes the source into domain modules following the cleaner Gemini subsystem layout, and adds the comparative decisions and regression guards arising from the Claude/Gemini/CGPT review.

**Start here:**
- [Independent Technical Review Brief](docs/INDEPENDENT_REVIEW_BRIEF.md) — concise orientation for an independent LLM/reviewer, including Module 1 purpose, architecture, data flow, scientific boundaries, validation status and EV-01/EV-02 separation.
- [Complete Technical and Operating Guide](docs/MODULE1_COMPLETE_GUIDE.md) — detailed scientific procedure, execution order, artifacts, downstream contracts, validation workflow and limitations.

## Strict dependencies

Module 0 is a required sibling module. It is not copied, mocked, or patched by Module 1. In the GenosX repository, install with the repository paths:

```bash
python -m pip install -e ".[dev,kepler-dr25]"
PYTHONPATH=../0_registry/code:code MODULE0_DATA_DIR=../0_registry/data pytest -q
```

The runtime requires `Module0Registry.require_live_snapshot()` to report `ready_immutable`, `any_fallback == False`, and no cross-reference warnings. Missing elements remain zero; world nudging never fabricates a starter chemistry inventory.

## Generate six canonical worlds (production-gated)

Run from `modules/1_worlds/`:

```bash
module1-world-engine generate-many \
  --configs fixtures/six_worlds \
  --output-root "${XDG_STATE_HOME:-$HOME/.local/state}/genosx/outputs/module1" \
  --module0-data-dir ../0_registry/data \
  --module0-archive ../0_registry/module0_v3_final_hybrid.zip \
  --approval-file /secure/path/production-approval.json \
  --expected-commit-sha "$GENOSX_REVIEWED_COMMIT_SHA"
```

The reference outputs attached to this release were produced at 64×128 for the six-world batch. Earth Prime also has a separate 96×192 high-resolution validation run. The generator default remains 96×192.

The generation command above is production-only and requires an independently issued signed attestation for the exact reviewed commit. Do not use it during a sandbox review. Keep the output path outside the source checkout.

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

## Integrated stellar-system and EV extension

The integrated extension adds deterministic reduced-order disk/planet formation, bounded population previews, a sky catalogue, per-system formation audits, resolution sensitivity analysis, planetary thermal/impact/geological histories, Earth-analogue selection and compact Module 3A environment handoffs. It is not an N-body or hydrodynamic disk solver, and its population priors require empirical validation.

The root `genosx` command runs the shared contract/capability pipeline. Full-world generation requires a signed production-readiness attestation bound to the exact reviewed Git commit; ordinary generation commands without that approval fail closed. Keep review outputs, source data and runtime state outside the checkout.

## Layout

- `code/module1_world_engine/`: engine, geophysics, surface grid, climate, hydrology, geochemistry, biome, geology, pocket, serialization and validation subsystems.
- `tests/`: strict live Module 0 integration tests, determinism, six-world contract, physical sanity and bounded nudge checks.
- `fixtures/six_worlds/`: canonical reference configurations.
- `docs/`: independent review brief, complete operating guide, schema/API, assumptions, implementation rationale, validation and cross-module evidence.

The v3.1.0 world-generation baseline and the reduced-order stellar-system/EV extension now coexist on `main`. The extension adds system formation, system-level orchestration, population statistics, formation audits, mesh-sensitivity diagnostics, observation operators, calibration protocols and downstream environment handoffs. These are implementation foundations, not a scientific release certificate. Production generation remains protected by signed exact-commit approval and must not be run during an initial sandbox review. See the [EV remediation specification](docs/EV_REMEDIATION_AND_EV03_SPEC.md) and the repository-level [sandbox review handout](../../docs/reviews/GENOSX_MAIN_INTEGRATION_SANDBOX_REVIEW.md) for the evidence boundary.

See [Comparative Review](docs/COMPARATIVE_REVIEW.md) for candidate-by-candidate analysis and merge rationale.
