# Module 1 Candidate Review and Merge Decisions

## Executive decision

**Selected foundation: CGPT's causal generation engine and reference outputs.** The final release keeps its strict Module 0 integration, explicit abiotic-to-biotic gate, physical-cell pocket selection, full CSV/JSON/NPZ output contract, and verified Module 2 compatibility evidence. Its large v3 engine source was reorganized into domain modules following the clearer Gemini subsystem layout.

This is a *selective engineering merge*, not concatenation. The three candidates use incompatible internal types, world-grid representations, and pocket semantics; directly combining their source files would create two competing contracts.

## Candidate-by-candidate assessment

### Claude

**Strengths**
- Strongest breadth of direct physics/geography test cases among the candidates: planetary bounds, cell geometry, neighbors, plate motion, relief, ocean coverage, drainage and erosion.
- Separated domain algorithms and documented limits.
- Produced six reference-world bundles with detailed CSV/JSON/grid artifacts.

**Rejected for production use**
- `geochemistry.py` supplies a hard-coded `ROCK_BACKGROUND` (including Fe, Mg, P and other rock elements) when the scenario omits them. That violates the Module 0 contract that omitted abundances are zero; it changes the world chemistry and can turn a catalyst-deficient world into a viable one.
- `niche_allocator.py` emits exactly the requested pocket quota by repeatedly assigning the same biome cells and constructing temperatures, pressures and realm hints. These are plausible records, not validated distinct local cell candidates.
- Earth Prime is consequently marked `VIABLE_LIFE`, while the strict registry evidence shows its catalyst score is zero.
- The README itself identifies gaps in direct tests for climate, biome partitioning, history, pockets and serializers.

**Retained**: test design themes for physical sanity, geography, hydrology and deterministic grid behavior; assumptions disclosure. The incompatible code was not grafted into the selected engine.

### Gemini

**Strengths**
- Best domain decomposition and typed API organization: orbital, planetary, interior, surface grid, tectonics, relief, climate, hydrology, biome partition, time scale, perturbations, chemistry, pockets, provenance, serializers and validators.
- Broadest test organization around determinism, atomic batch I/O, biome contiguity, perturbations, sterile worlds, physics and Module 0 integration.
- Preserves six-world inputs and has the separate Earth Prime production-resolution run.

**Rejected for production use**
- `engine.py` assigns `VIABLE_LIFE` when a surface biome has at least one Module 0 polymer/solvent candidate. It does not require the separate live abiotic-to-biotic redox and catalytic score thresholds before making that world-level claim. This is why its Earth Prime output is viable despite the absence of any catalyst inventory.
- `pockets.py` loops over the requested quota, cycles through ranked biomes and picks a cell by index; it then generates pocket-local temperature, pressure, shielding and realm hints. Repeated cell IDs and unverified phase/shield conditions are possible. This is a quota allocator, not a physical cell candidate selector.
- It verified 28 tests in its own reported environment, but its report states Module 2 and Module 3A integration were not run.

**Retained**: subsystem boundaries, typed interfaces as an architectural goal, schema documentation, reproducibility/atomic-write test themes, and the perturbation precision fix pattern. The final code structure now follows those clearer boundaries.

### CGPT

**Strengths**
- Explicitly separates polymer/solvent candidate ranking from the abiotic-to-biotic gate. The gate requires stable solvent, persistent energy gradient, live Module 0 redox threshold and polymer-specific catalyst loading.
- Does not invent missing trace elements during bounded `require_life` nudging.
- Pocket candidates are sampled from distinct surface cells, checked against live Module 0 solvent phase and a measurable shielding score; the requested budget is a cap, not a promise.
- Includes the richer output contract: spatial arrays, hydrology, chemistry candidates/pools, geologic timeline, perturbation effects, period-indexed biome/corridor history and provenance/checksum manifests.
- The attached six-world run reports all six Module 1 bundles loaded by the unmodified Module 2 pipeline. The separate Module 3A attempt reached an adapter-side `dataclasses.asdict(mappingproxy)` exception; this is not represented as a Module 1 success.

**Limitations to keep visible**
- The generator is a game-scale physics proxy, not a numerical GCM, mantle convection solver or climate/erosion reconstruction. Several host parameters are explicitly assumed.
- The six historical reference scenarios were generated at 64×128; the separate Earth Prime diagnostic run is 96×192. These are historical output facts, not target generation settings.
- Core v3 generation had been concentrated in a long file. The final source now splits the same implementations into subsystem modules while retaining `v3_engine.py` as a compatibility facade.

## Historical v0 findings and limitations (reference only)

1. **Missing chemistry stays missing.** No background rock inventory or automatic catalyst insertion is allowed. The old Earth Prime reference result is not a production target. The new Earth-familiar world must be generated independently and may be considered environmentally eligible only when its actual live Module 0 inventory and abiotic gate support that result; do not edit a historical scenario to force viability.
2. **World life status uses the biotic gate, not merely chemistry candidates.** Polymer/solvent candidates are necessary evidence, but not enough to claim a biotic transition.
3. **Pockets are physical candidate cells.** Unique cell IDs, module-0-resolved phase, real local environment and shield threshold determine which pockets exist. Requested budget caps the returned set only.
4. **Module 0 remains strict and immutable.** No stub snapshots, injected fallback records or modification of Module 0.
5. **The v3 output schema remains the Module 1 data contract** for downstream Modules 2 and 3A consumers; this does not make the six historical worlds canonical production entities.
6. **Validation status is stratified**: existing Module 1 unit/integration evidence, independent offline integrity checks, Module 2 compatibility, and the outstanding Module 3A adapter blocker are reported separately.

## Reference-world outcomes selected

| World | World status | Surface biomes | Physical pockets | Abiotic-to-biotic gate |
|---|---:|---:|---:|---|
| Earth Prime | STERILE_WORLD | 12 | 36 | Fail: catalytic score 0.0 |
| Boron-Nitrogen | VIABLE_LIFE | 12 | 360 | Pass |
| Cryogenic Silane | VIABLE_LIFE | 12 | 360 | Pass |
| Siloxane Dense | VIABLE_LIFE | 12 | 360 | Pass |
| Sulfur Chain | VIABLE_LIFE | 12 | 360 | Pass |
| Nyx Sterile | STERILE_WORLD | 14 | 0 | Fail: no stable solvent/redox inventory |

Counts shown here use the generated summary's SURFACE layer count and physical pocket rows; world-state biomes also include atmospheric/subsurface overlays.

## Verification boundaries

- The reference six-world artifacts and Module 2 compatibility report are included from the selected CGPT run.
- A new local offline test suite validates the committed reference outcome matrix and high-level gate invariants without a mock Module 0.
- The original strict live Module 0 integration suite remains in `tests/test_v3_engine.py`; it must run in the complete GenosX repository with `PYTHONPATH=../0_registry/code` and `MODULE0_DATA_DIR=../0_registry/data`.
- The earlier candidate packages did not pass a fresh independent re-run in this working container because their required Module 0 package was absent from the extracted upload. Their own reported test results are cited as reported, not newly certified.

## Current project interpretation

The six-world data in this review is retained only as optional reference/test material. It may be used to check that the new generator handles diverse solvent, chemistry, atmospheric, surface and subsurface cases, and to identify old inconsistencies. It must not define a required production world list, host-system map or reproduction target.

The current independent-generation requirements and the two requested world-design biases are specified in [INDEPENDENT_WORLD_GENERATION_SPEC.md](INDEPENDENT_WORLD_GENERATION_SPEC.md).
