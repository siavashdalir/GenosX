# GenosX Module 1 — Final Hybrid Release (v3.1.0)

This is the selected and reconciled Module 1 release for GenosX. It preserves the validated CGPT causal generation core and generated reference outputs, reorganizes the source into domain modules following the cleaner Gemini subsystem layout, and adds the comparative decisions and regression guards arising from the Claude/Gemini/CGPT review.

## Strict dependencies

Module 0 is a required sibling module. It is not copied, mocked, or patched by Module 1. In the GenosX repository, install with the repository paths:

```bash
python -m pip install -e ".[test]"
PYTHONPATH=../0_registry/code:code MODULE0_DATA_DIR=../0_registry/data pytest -q
```

The runtime requires `Module0Registry.require_live_snapshot()` to report `ready_immutable`, `any_fallback == False`, and no cross-reference warnings. Missing elements remain zero; world nudging never fabricates a starter chemistry inventory.

## Generate six canonical worlds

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

## Layout

- `code/module1_world_engine/`: engine, geophysics, surface grid, climate, hydrology, geochemistry, biome, geology, pocket, serialization and validation subsystems.
- `tests/`: strict live Module 0 integration tests, determinism, six-world contract, physical sanity and bounded nudge checks.
- `fixtures/six_worlds/`: canonical reference configurations.
- `docs/`: schema/API, assumptions, implementation rationale, validation and cross-module evidence.

See `docs/COMPARATIVE_REVIEW.md` for candidate-by-candidate analysis and merge rationale.

## Experimental system-population and EV-03 tools

The EV extension is developed on `feat/module1-ev03-remediation`; it does not replace or silently revise the selected v3.1.0 reference outputs. The procedural system generator, audited formation ledger, reduced-order history, canonical handoff contracts and EV-03 statistics remain explicitly limited by the assumptions documented in [EV remediation and EV-03 specification](docs/EV_REMEDIATION_AND_EV03_SPEC.md).

A bounded three-system EV-03 smoke run is available from the repository root:

```bash
PYTHONPATH=modules/1_worlds/code python -m module1_world_engine.ensemble_statistics \
  --count 3 --seed 222 --bootstrap-seed 9 --bootstrap-replicates 20 \
  --formation-json fixtures/ensemble/ev03_smoke_formation.json \
  --output /tmp/genosx-ev03-smoke
```

This command is for software validation only. It does not run the EV-02 production batch, regenerate the six historical Module 0/v0 worlds, or perform EV-04/EV-05 observational comparison.

The EV-02 disk-resolution sensitivity helper is available as `module1_world_engine.resolution_analysis.analyze_resolution_sensitivity`; it reports deterministic changes across radial discretizations and does not claim physical convergence.

### Preview the emergent system population (no world generation)

Before preparing the six canonical system/planet mappings, inspect a deterministic
population-only preview:

```bash
python genosx.py preview-systems \
  --config fixtures/generation/default.json \
  --output outputs/canonical_population_preview.json
```

This lists each generated host star, disk and emergent planet ID/properties.
It does not bootstrap Module 0 or generate Module 1 worlds, histories or
environment handoffs. The preview marks canonical mappings as unassigned.
Review its records before explicitly filling `canonical_system_map`; do not
infer scenario identity from a generated planet's position or label.
