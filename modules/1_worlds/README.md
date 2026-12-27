# GenosX Module 1 — Independent Planetary and World Generation

Module 1 is the general-purpose stellar-system-to-planetary-world generation engine. It generates systems and worlds from seeds, scientific formation parameters and the immutable live Module 0 registry. It does not require any historical world template or six-world mapping.

The authoritative architecture and acceptance requirements are in [INDEPENDENT_WORLD_GENERATION_SPEC.md](docs/INDEPENDENT_WORLD_GENERATION_SPEC.md).

## Strict dependencies

Module 0 is a required sibling module. It is not copied, mocked or patched by Module 1. Production world generation requires `Module0Registry.require_live_snapshot()` to report `ready_immutable`, `any_fallback == False`, and no cross-reference warnings. Missing elements remain zero; world generation never fabricates starter chemistry or catalysts.

Install and run the focused test suite from the repository root:

```bash
python -m pip install -e '.[test]'
PYTHONPATH=modules/0_registry/code:modules/1_worlds/code \
MODULE0_DATA_DIR=modules/0_registry/data \
python -m pytest -q modules/1_worlds/tests
```

## Independent generation

The default configuration is `fixtures/generation/default.json`. It runs without `canonical_mode` or `canonical_system_map`.

```bash
python genosx.py generate --config fixtures/generation/default.json
```

The generated planet count emerges from stellar mass, disk mass, metallicity, disk lifetime, radial solid distribution, embryo growth, migration and merger screening. It is not a fixed planets-per-system quota.

### Controlled design biases

The default configuration contains two explicit biases:

1. **Earth-familiar target:** the first generated system receives a conditional solar-type/temperate-orbit formation prior. A surviving planet is scored against recorded mass, radius, stellar-mass and insolation ranges. Only a candidate satisfying the envelope receives the Earth-familiar world profile. The profile currently achieves only a **bulk-environment match**: bounded spin/tilt/albedo and atmospheric pressure/molar-mass/heat-capacity priors, plus a stable-surface-water check against live Module 0 chemistry. It does not yet model atmospheric gas-species composition, Earth-calibrated weather/climate cycles or Earth-comparable continent/ocean/biome distribution, so it is not yet a complete Earth analogue. The migration trap is an explicit reduced-order prior, not a coupled disk-torque or N-body calculation. It never invents chemistry or overrides the formed orbit.
2. **Present-day scenic and dangerous regions:** every environmentally eligible world is deterministically resampled within a bounded attempt limit until its current biome/topography/environment fields support both scenic and hazardous region inventories, or the unmet gate is recorded. The inventory is explicitly current-state-only; prior eons and epochs are not assigned these present-day labels.

If either bias cannot be satisfied, the generation manifest reports it as unmet and the root status becomes `completed_with_errors`. A prior or profile name is not evidence that its target was achieved.

Module 1 continues to emit `life_presence: NOT_ASSERTED`. The Earth-familiar biosphere brief is passed downstream for Module 3A to generate high biodiversity, familiar ecological roles (lion-like terrestrial predators, orca-like marine megafauna, etc.) and additional novel lineages. It is not an organism list and does not claim that those organisms already exist.

## Population-only preview

Inspect stellar, disk and emergent planet records without generating Module 1 worlds:

```bash
python genosx.py preview-systems \
  --config fixtures/generation/default.json \
  --output outputs/system_population_preview.json
```

The preview uses the same configured formation bias and reports whether an Earth-familiar candidate satisfies the target envelope. It does not bootstrap Module 0 or create world, history or environmental handoff artifacts.

## EVs

- **EV-02A:** independent system/world generation, Earth-familiar target assessment, current-state scenic/dangerous region evidence and handoff correctness.
- **EV-02B:** spatial/geological/temporal completeness for eventual 3D reconstruction, including stratigraphic geometry, resources, subsurface structures and time-indexed world state. Existing 2D grids and reduced-order summaries do not pass this gate automatically.
- **Full EV-02 production:** requires the applicable EV-02A and EV-02B gates to pass, does not reconstruct six historical worlds, and requires explicit authorization.
- **EV-03:** reproducible descriptive statistics for synthetic stellar/planetary populations. Its audit states, sample accounting, Pearson/Spearman correlations, bootstrap metadata and artifact verification remain in force. Earth-familiar conditioned records must be stratified separately from unconditioned population records.
- **EV-04/EV-05:** observational catalog provenance and detection-bias-aware comparison; EV-03 does not claim observational calibration.

The EV-03 bounded smoke run is for software validation only:

```bash
PYTHONPATH=modules/1_worlds/code python -m module1_world_engine.ensemble_statistics \
  --count 3 --seed 222 --bootstrap-seed 9 --bootstrap-replicates 20 \
  --formation-json fixtures/ensemble/ev03_smoke_formation.json \
  --output /tmp/genosx-ev03-smoke
```

## Output and downstream ownership

World bundles include spatial grid arrays/manifests, biome and adjacency tables, hydrology, geological timescale, environmental history, chemistry candidates, physical pockets, provenance and checksums. `world_character.json` records current-state scenic/hazard region evidence.

The Module 1 → Module 3A handoff carries abiotic environmental epochs, current-state world character and an optional Earth-familiar biosphere design brief. The generated-world eligibility selector is independent of historical IDs and is validated by `schemas/environment_eligible_worlds_handoff.schema.json`. Module 3A owns abiogenesis, organisms, species, ecosystems and evolution. Environmental eligibility is not proof of life.

The six prior worlds remain optional reference/test data only. They are not production targets or required inputs. Their data may inform test cases and scientific review, but ordinary generation must not load, reproduce or map them.
