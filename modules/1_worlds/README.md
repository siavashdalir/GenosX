# GenosX Module 1 — Final Hybrid Release (v3.1.0)

This is the selected and reconciled Module 1 release for GenosX. It preserves the validated CGPT causal generation core and generated reference outputs, reorganizes the source into domain modules following the cleaner Gemini subsystem layout, and adds the comparative decisions and regression guards arising from the Claude/Gemini/CGPT review.

**Start here:** [Complete Technical and Operating Guide](docs/MODULE1_COMPLETE_GUIDE.md). It documents the module boundary, scientific procedure, execution order, output artifacts, downstream contracts, validation workflow, limitations and next engineering gates.

## Strict dependencies

Module 0 is a required sibling module. It is not copied, mocked, or patched by Module 1. In the GenosX repository, install with the repository paths:

```bash
python -m pip install -e ".[test]"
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

## Layout

- `code/module1_world_engine/`: engine, geophysics, surface grid, climate, hydrology, geochemistry, biome, geology, pocket, serialization and validation subsystems.
- `tests/`: strict live Module 0 integration tests, determinism, six-world contract, physical sanity and bounded nudge checks.
- `fixtures/six_worlds/`: canonical reference configurations.
- `docs/`: complete operating guide, schema/API, assumptions, implementation rationale, validation and cross-module evidence.

See [Complete Technical and Operating Guide](docs/MODULE1_COMPLETE_GUIDE.md) for the full procedure and downstream Module 2/3A responsibilities. See `docs/COMPARATIVE_REVIEW.md` for candidate-by-candidate analysis and merge rationale.
