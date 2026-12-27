# GenosX

GenosX is a modular scientific simulation project. Its long-term objective is to generate reproducible stellar systems and detailed planetary worlds whose physical, geological, environmental and chemical histories can support downstream prebiotic chemistry, life emergence, biological evolution and eventual 3D reconstruction.

## Current repository state

- `modules/0_registry/`: immutable scientific catalog and registry inputs used by Module 1.
- `modules/1_worlds/`: active planetary/world-generation implementation, system-formation extension, environmental history, schemas, tests and EV-03 population diagnostics.
- `modules/2_chemistry/`: downstream chemistry work and contracts; not part of the current Module 1 generation runtime.
- `modules/3a_evolution/`: downstream biological/evolutionary responsibility; Module 1 supplies abiotic environmental inputs and never asserts realized life.
- `modules/3b_lore/`: normalized single-file Gemini/Drive runner.
- `integrations/`: cross-module contracts and handoff documentation.
- `archive/v0/`: historical code and small output snapshots.

The six historical worlds are optional reference/test data only. They are not required production inputs, canonical host-system targets or prerequisites for independent Module 1 generation.

## Module 1 generation objective

Module 1 must generate planetary systems and complete abiotic worlds from seeds, stellar/disk/planet formation parameters and the live Module 0 registry. Ordinary generation must work without historical scenario files or six-world mappings.

The default generation profile includes two controlled design biases:
1. an Earth-familiar, environmentally eligible target world, selected from an independently generated solar-type system and temperate-orbit candidate; and
2. present-day scenic and dangerous region inventories for every environmentally eligible world.

These are explicit conditional design biases, not permission to fabricate chemistry, override physical formation outcomes or assert life. Module 1 records environmental eligibility only. Organisms, biodiversity and evolution belong to downstream Module 3A. The Earth-familiar biosphere brief asks that downstream generation include familiar ecological roles (such as lion-like terrestrial predators and orca-like marine megafauna) plus novel evolutionary lineages, without copying Earth species verbatim.

The scenic/dangerous region inventory applies to the final/current state only. Prior eons and epochs must be based on their own historical environmental evidence.

See [Independent World Generation Specification](modules/1_worlds/docs/INDEPENDENT_WORLD_GENERATION_SPEC.md) for the authoritative architecture and EV acceptance requirements.

## Setup and tests

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
```

For focused Module 1 validation:

```bash
PYTHONPATH=modules/0_registry/code:modules/1_worlds/code \
MODULE0_DATA_DIR=modules/0_registry/data \
python -m pytest -q modules/1_worlds/tests
```

To inspect the deterministic population and Earth-familiar target assessment without generating planetary worlds:

```bash
python genosx.py preview-systems \
  --config fixtures/generation/default.json \
  --output outputs/system_population_preview.json
```

This preview is not the full EV-02 production batch. EV-02 is split into EV-02A (independent generation and world-design behavior) and EV-02B (spatial, geological and temporal completeness for eventual 3D reconstruction). Existing 2D grids and reduced-order geology do not establish 3D readiness. The full EV-02 batch remains a separate production operation and requires both gates plus explicit authorization. EV-03 is a descriptive synthetic-population statistics layer; it is not observational calibration. EV-04/EV-05 own observational catalog ingestion and detection-bias-aware comparisons.

Keep API keys, OAuth tokens, credentials and run-time state outside this repository.
