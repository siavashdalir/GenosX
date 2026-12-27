# Module 1 remediation and EV-03 specification

**Status:** implementation specification; no production batch authorized
**Review basis:** Claude's independent static review, 2026-12-27
**Implementation base:** `feat/module1-ensemble-validation` at `124e50ea5ec95893ab82ebfdc9638d131ffce2eb`
**Working branch:** `feat/module1-ev03-remediation`

## 1. Scope and non-goals

This work converts the independent review into reproducible defects, acceptance criteria, implementation changes and tests, then implements EV-03 as a reproducible population-statistics layer.

Allowed:
- inspect and change Module 1 and EV extension source, tests, schemas, fixtures used only by tests, and canonical documentation;
- run unit, integration, regression and CI tests;
- run deterministic, bounded test fixtures and smoke tests that do not produce the full EV-02 production dataset.

Not allowed in this work:
- run the full EV-02 production generation batch;
- regenerate the six historical Module 0/v0 reference worlds;
- overwrite or reinterpret those six reference worlds as Module 1 outputs;
- claim observational calibration without EV-04/EV-05 data and bias treatment;
- merge into `main` or the active v3.1.0 release without separate authorization.

The six prior worlds are optional historical reference/test data only. They are not canonical production targets, required inputs, host-system mapping obligations or prerequisites for EV-02. Their data may inform scientific review and regression tests, but the new engine is not required to reproduce them.

## 2. Finding register and acceptance criteria

Severity meanings: **Critical** blocks scientific/environmental correctness or downstream contracts; **High** blocks production or calibration claims; **Medium** is a correctness/robustness issue; **Low** is cleanup.

| ID | Finding | Required correction | Acceptance evidence |
|---|---|---|---|
| C1 | Solvent phase mask is returned as actual solvent coverage | Actual coverage must require both a valid liquid-phase cell and positive solvent depth/inventory; expose phase-stability separately if needed | Tests prove dry land and zero-inventory cells are not covered; coverage fraction agrees with mask sum |
| C2 | Module 1 records realized biology | Module 1 emits abiotic environmental potential/eligibility only; Module 3A owns organism presence and realized biosphere | Serialized Module 1 outputs contain no positive realized-life assertion; downstream contract states life is not asserted |
| C3 | EV CLI repository root resolution is wrong | Resolve project root by walking ancestors to a repository marker; allow explicit root override; fail with actionable error | Real default config CLI path test resolves repository root independent of CWD |
| C4 | Thermal model's cooling law produces implausible long-term heating | Replace the underpowered cooling law and unbounded energy transfer with a stable, documented reduced-order heat-budget model; validate finite, monotonic, physically plausible Earth-like trajectories | Earth-like regression envelope, step-size convergence, energy accounting and finite-value tests |
| C5 | Impact crater diameter is misused as duration; multiplicity omitted from totals | Keep crater size, event duration and event multiplicity as separate quantities; aggregate energy using multiplicity exactly once | Unit tests with multiplicity >1 and independent duration assertions |
| C6 | Geological boundary detection misses persistent cumulative change | Detect persistent regime changes using normalized, cumulative and/or smoothed deltas; avoid classifying every sample as an epoch boundary | Synthetic known-regime history yields multiple ordered boundaries; constant history yields none |
| C7 | Young systems can abort a batch and leave incomplete outputs | History accepts the generated planet's age, not an arbitrary stellar-age minimum; runner records per-planet failures and writes a final manifest with explicit status | Young-age tests; failure injection; manifest records all successes/failures and never says completed after partial failure |
| H1 | Slot-based chronology is not causal or age-dependent | Use one authoritative age-based chronology built from simulated state/event evidence; remove forced registry perturbation placement | Age coverage, event causality, ordering and no fabricated mandatory eons |
| H2 | Stellar radiation semantics and orbital scaling are ambiguous | Define source stellar activity vs at-planet flux; compute inverse-square dilution once and validate stellar/planet consistency | Distance-scaling and input consistency tests |
| H3 | Population chemistry/volatile inventory is not differentiated correctly | Classify Module 0 catalog entries by explicit chemical class/role flags; apply a documented coarse condensation/retention model by species; label proxies and units | Tests for refractory/volatile contrast inside/outside snow line, no empty/negative inventory, provenance for every field |
| H4 | Output validator does not verify hashes | Recompute and verify declared artifact and array hashes; reject missing, mismatched or path-escaping artifacts | Tampering tests for JSON, arrays, missing files and safe relative paths |
| H5 | Existing tests can exercise archived v0 rather than current contracts | Freeze versioned Module 1 → Module 2 and Module 1 → Module 3A environment schemas; validate current EV handoffs against them | Schema validation and contract tests run against current package outputs |
| H6 | Mass residual is zero by construction | Persist every annulus including below-threshold, skipped and unresolved material; independently sum source inventory and destinations | Per-annulus ledger independently reconciles disk solids; deliberate ledger corruption fails |
| H7 | Resolution changes population; audit is not enforced by runner | Run audit inside system generation; fail closed on unresolved resolution cap for production; add resolution sensitivity/convergence experiment | Runner cannot mark a failed audit completed; convergence report quantifies sensitivity |
| H8 | Historical six-world references were coupled to production generation and life-enabled selection | Retire six-world mapping as a production prerequisite; retain the data only as optional reference tests; provide a generated-world eligibility handoff keyed by generated system/planet IDs | Independent generation succeeds without historical IDs or mappings; generated environmentally eligible worlds can be handed downstream without canonical registry membership |
| H9 | Sky catalogue lacks renderable spatial/photometric data and can collide with full-system IDs | Add deterministic 3D positions, distance, apparent-magnitude/color proxies and a distinct catalogue ID namespace | Same seed reproduces catalogue; no ID collision with physical systems; values finite and documented |
| M1 | Subsurface biome solvent depth is not local | Derive depth ratio from that biome's own solvent identity and depth | No solvent ID means zero solvent depth ratio |
| M2 | Output promotion can lose the prior output on a second rename failure | Make promotion transactional with backup restoration and staging cleanup | Fault-injection tests preserve prior output and remove temporary artifacts |
| M3 | Geothermal vent input is unused | Either integrate it into the documented current model or remove it from the current schema; do not leave a misleading active parameter | Tests and schema agree on supported behavior |
| M4 | Duplicate helpers and legacy facade invite drift | Consolidate duplicate active helper definitions; keep legacy compatibility isolated and documented | One active definition per helper and import/API regression |
| M5 | Snapshot tests do not assert behavioral invariants | Add invariant tests for current behavior independent of golden JSON | Behavior tests fail on deliberately invalid solvent/pressure/chemistry cases |
| M6 | Absolute EV handoff paths are non-portable | Store artifact references relative to the generation root, with safe path validation | Copying output root preserves references; traversal is rejected |
| L1 | Latitude wrapping across poles is physically incorrect | Replace north/south `np.roll` adjacency with pole-safe boundary treatment | Pole-edge tests prove no north-south wrap |
| L2 | Docs claim subsystem packages not present; basin label typo | Align architecture docs with flat modules and correct vocabulary | Documentation validation and source grep pass |

## 3. Architecture decisions

### 3.1 One authoritative environmental history

Module 1 owns abiotic planetary state and environmental history only. It may calculate:
- thermal state proxies with explicit energy terms and uncertainty/limitations;
- impact events and their physical attributes;
- atmosphere, surface solvent, climate, redox/catalytic potential and tectonic/magnetic proxies where supported;
- environmental regime intervals derived from persistent state changes.

Module 1 must not assert that life exists, that an ecosystem emerged, or that evolution occurred. It exports `life_presence: "not_asserted"` and environmental windows/potentials. Module 3A owns abiogenesis, organism emergence, ecological succession and evolutionary history.

Use planet age as the time-domain bound. Star age may inform stellar activity, but it must not be used as a minimum planet age or cause a young planet to abort history generation. Use one time convention at every interface: age before present in Myr, descending from formation age to zero; elapsed time since formation is a separately named derived field.

### 3.2 Historical reference data and procedural systems remain distinct

The six historical Module 0/v0 worlds are optional reference/test datasets. Population mode must never inherit a scenario template, and ordinary production generation must not require a canonical-system manifest or mapping. A generated-world environmental-eligibility handoff selects completed generated planets by their actual Module 1 eligibility result and provenance; it does not require historical IDs. The handoff is a selection contract, not a claim that Module 1 created life. Module 1 always leaves organism presence unasserted.

### 3.3 EV-02 production remains gated

EV-02 implementation and its tests may be repaired and run. The full six-system production batch, full 138-system catalogue, and production planetary-history/handoff outputs are not to be generated in this phase. EV-02 production begins only after the owner explicitly authorizes it after reviewing this work.

## 4. EV-03 definition: reproducible population statistics

EV-03 is a code-and-test milestone, not a production data run and not an observational calibration exercise.

### Inputs
- A deterministic root seed and a versioned formation-settings document.
- A requested number of systems, with an explicit maximum and validation.
- The existing reduced-order population generator.
- Optional replicate seeds or a seed schedule, all recorded in provenance.

### Required per-system measures
- system ID, seed, stellar mass, stellar age, metallicity;
- disk mass, solid inventory, disk lifetime, characteristic radius;
- zero-planet indicator and surviving planet count;
- planet masses, radii, semimajor axes and Keplerian periods;
- adjacent period ratios and mutual-Hill separation proxies;
- explicit formation-model limitations and audit status.

### Required ensemble summaries
- zero-planet fraction and uncertainty interval;
- planet-count frequency/probability distribution including zero;
- planet mass, radius, orbital distance and period quantiles/histograms;
- system multiplicity distribution;
- adjacent period-ratio and mutual-Hill spacing distributions;
- correlations/stratified summaries against stellar mass, metallicity, disk mass and disk lifetime;
- per-system audit failures, incomplete/resolution-capped systems and excluded records;
- reproducibility metadata, configuration hash, generator version, root seed and derived system seeds.

### Statistical rules
- Preserve zero-planet systems in denominators.
- Distinguish system-weighted from planet-weighted distributions.
- Report sample size and missing/excluded counts for every statistic.
- Use deterministic quantile definitions and histogram edges recorded in the result.
- Use bootstrap confidence intervals with a recorded bootstrap seed and replicate count where appropriate; small samples must be labelled exploratory.
- Do not silently clip outliers or discard failed systems. Report failures and state whether a statistic is conditional on successful systems.
- Do not compare with observed exoplanet occurrence rates in EV-03. EV-04 owns observational data ingestion/provenance; EV-05 owns detection-bias-aware comparisons. EV-03 outputs are synthetic model diagnostics, not calibrated predictions.

### Required artifacts from a future explicitly authorized EV-03 run
- `ensemble_manifest.json`: inputs, versions, seeds, hashes, status and counts;
- `systems.jsonl` or equivalent compact per-system table;
- `ensemble_summary.json`: all distribution summaries, quantiles, intervals and correlation outputs;
- `ensemble_diagnostics.json`: audit/failure/resolution and sensitivity findings;
- a human-readable report with plots/tables if requested.

This implementation phase may run tiny deterministic unit fixtures and tests only. It must not produce the full production ensemble.

### Implemented EV-03 entry point and bounded smoke run

From the repository root, run the three-system smoke fixture (the fixture explicitly caps the generator at five systems):

```bash
PYTHONPATH=modules/1_worlds/code python -m module1_world_engine.ensemble_statistics \
  --count 3 \
  --seed 222 \
  --bootstrap-seed 9 \
  --bootstrap-replicates 20 \
  --formation-json fixtures/ensemble/ev03_smoke_formation.json \
  --output /tmp/genosx-ev03-smoke
```

The command writes `ensemble_manifest.json`, `systems.jsonl`, `ensemble_summary.json` and `ensemble_diagnostics.json`. The summary and manifest are validated by the versioned schemas in `modules/1_worlds/schemas/`. Each distribution and correlation reports its sample accounting; the summary preserves all generated systems, marks audit failures/incomplete systems, and explicitly states that statistics are not conditioned on audit success. Rank-based stratified summaries cover stellar mass, metallicity, disk mass, disk solid inventory and disk lifetime. The recorded quantile, histogram, confidence-interval, bootstrap and correlation methods make the calculations reproducible.

This smoke command is a bounded software-validation example only. It is not the EV-02 production run, not a full ensemble experiment, and not an observational calibration.

## 5. Test and validation strategy

1. Add regression tests that reproduce each confirmed defect before fixing it.
2. Add unit tests for corrected physical and statistical invariants.
3. Add property-style tests over deterministic parameter grids; no network dependency.
4. Add runner/CLI integration tests using temporary directories and small system counts.
5. Add failure injection for promotion and per-planet generation failures.
6. Run Module 1 focused tests, then the full configured Module 0 + Module 1 CI suite.
7. Run compileall and documentation/schema validation.
8. Record exact branch, commit, commands, pass/fail/skip counts and workflow run URL.
9. Do not claim scientific calibration based on passing software tests.

## 6. Completion gates

- **R1 — Core remediation:** C1/C2/C3/H1/H2/H3/H4/H5 and M1/M2/M5 corrected with tests.
- **R2 — EV-02 trustworthiness:** C4/C5/C6/C7/H6/H7 corrected; tests pass; production generation remains unrun.
- **R3 — System and sky contracts:** H8/H9/M6 corrected and tested; independent generated-world handoffs and present-day world-character metadata are versioned.
- **R4 — EV-03 implementation:** reproducible ensemble summarizer, schemas, tests, diagnostics and documentation complete.
- **R5 — Validation:** focused tests and configured CI pass; failures and limitations documented. No merge or production generation implied.

## 7. Explicit remaining scientific limitations

The current formation model remains reduced order. Mutual-Hill merger screening is not N-body integration. Gas giant formation, hydrodynamic disk evolution, pebble accretion, atmospheric escape, satellite formation, long-term orbital stability, calibrated condensation chemistry and stellar atmosphere spectra remain outside the current model unless separately implemented and validated. EV-03 distributions cannot establish agreement with nature without EV-04/EV-05 reference data and selection-function treatment.


### EV-03 reliability hardening

The EV-03 implementation distinguishes audit outcomes as `passed`, `failed`,
`incomplete`, `invalid_result` and `not_run`. A caught audit exception remains
a failed audit and cannot be collapsed into the incomplete-ledger category.
All generated systems remain in the descriptive population unless an explicit
future analysis defines a separate exclusion policy.

System-level correlations include Pearson and Spearman coefficients. Spearman
uses average ranks for ties; both measures are descriptive, have explicit sample
counts and do not imply causality. The prior
`system_level_correlations_pearson` key remains as a compatibility alias while
consumers migrate to `system_level_correlations`.

The EV-03 runner validates positive requested counts, configured system limits
and positive bootstrap replicate counts before generation. It rejects a
generator result whose returned system count differs from the requested count.
A population-generator exception is raised with requested-count and seed
context; no successful-looking manifest is written for a population that never
produced system records. This is deliberately not represented as a fabricated
zero-system statistical sample.

The artifact verifier independently checks every manifest-declared artifact's
relative path, containment within the output root, existence, byte size and
SHA-256 digest. EV-03 verifies its artifacts after writing the manifest
metadata. Tampered, missing and path-traversing artifacts are rejected.

The manifest records requested, generated and failed-generation counts. These
counts are distinct from the number of planet records and from the number of
systems with formation-audit failures. Software validation includes injected
generator failures, invalid count/limit inputs, tied-rank correlation behavior,
audit-status distinctions and artifact tampering.


The reliability contract is serialized as EV-03 schema version `1.1` for both
the ensemble summary and artifact manifest. Version 1.1 makes the expanded
audit categories, combined Pearson/Spearman correlation output, requested versus
generated population counts, and post-write artifact verification explicit
contract fields. Consumers validating the earlier 1.0 schema should migrate
their schema reference rather than silently treating the expanded contract as
the old version.


### Independent production generation and optional legacy mappings

The default configuration does not set `canonical_mode` and does not require
`canonical_system_map`. Ordinary generation is independent of the six
historical worlds. A legacy mapping, if supplied explicitly by an old
reference-only workflow, remains subject to referential-integrity validation;
it must never gate independent generation or EV-02.

The runner rejects non-integer, boolean, zero and negative system counts before
population generation. The root pipeline manifest propagates module-level
partial/failure states as `completed_with_errors`.

### EV-02 default generation profile and design biases

The default profile requests an Earth-familiar target through a conditional
stellar/disk/planet formation prior and separately requests present-day scenic
and dangerous region inventories for environmentally eligible worlds. The
Earth-familiar target is scored against explicit stellar mass, planet mass,
radius and insolation envelopes. A profile is achieved only when a surviving
planet satisfies the envelope and the generated world passes the environmental
eligibility gate with a live supported water-solvent phase. The generator must
report an unmet target rather than silently claiming success.

The Earth-familiar biosphere brief is passed to Module 3A; Module 1 never
creates organisms or asserts life. The scenic/dangerous inventory is derived
from current-state biome evidence only. Earlier eons and epochs must not be
backfilled with present-day features. An environmentally eligible world that
cannot provide both feature classes reports an unmet design-bias gate.

EV-02 is gated in two stages. EV-02A validates independent formation, Earth-familiar
target assessment, environmental eligibility and current-state scenic/dangerous
region evidence. EV-02B validates the spatial/temporal completeness required for
eventual 3D reconstruction: coordinate/grid conventions, topography, bathymetry,
stratigraphic geometry, mineral/resource deposits, subsurface structures,
time-indexed geology and atmospheric/climate fields. Existing reduced-order
summaries and 2D grids do not automatically satisfy EV-02B. The full EV-02
production batch must wait until the applicable gates pass and requires explicit
authorization.

### Population-only preview

Use the root CLI command to inspect deterministic stellar, disk and emergent
planet records and the Earth-familiar target assessment without generating
planetary worlds:

```bash
python genosx.py preview-systems \
  --config fixtures/generation/default.json \
  --output outputs/system_population_preview.json
```

The preview uses the same formation conditioning as production but does not
bootstrap Module 0, create planetary worlds, write planetary histories or
create downstream handoffs. It is not the EV-02 production batch and is not
observational calibration.


### Independent-world generation and design-bias requirements

The authoritative product requirements are now maintained in
[INDEPENDENT_WORLD_GENERATION_SPEC.md](INDEPENDENT_WORLD_GENERATION_SPEC.md).
The six historical worlds are optional reference/test data, not targets for
reconstruction. EV-02 must validate independent generation, conditional
Earth-familiar target scoring, environmental eligibility, current-state scenic
and dangerous region evidence, and no historical-world dependency. EV-03 must
identify biased/conditioned records and report them separately from the
unconditioned synthetic population.

The Earth-familiar biosphere brief (lion-like terrestrial apex predators,
orca-like marine megafauna, broad familiar ecological roles and novel
evolutionary lineages) belongs to Module 3A. Module 1 passes the intent and
environmental evidence downstream but always keeps `life_presence` as
`NOT_ASSERTED`.

The scenic/dangerous region inventory applies to the current/final state only.
It must not be projected into earlier eons or epochs. Region labels must be
supported by spatial environmental evidence; unsupported features are not
invented to satisfy a design target.
