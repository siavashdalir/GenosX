# Module 1 remediation and follow-on engineering work

**Status:** integrated into main for independent sandbox review; production batch not authorized
**Integration commit:** `9d60d889f548ddbf70add69c8eb9ba42b187f376` (two-parent merge; feature head `41182f4ba5262a3ce392f141128a6002fb6db936`)
**Review basis:** the prior review of `db814edaec61620cd90c7c822ce5d6dfd35e671a` returned **NOT APPROVED** with B1–B6 plus C2/H1/H3 follow-ups. The independent review of candidate `d9947d76e8bd349c21a31fec5499b5d50670e4ef` also returned **NOT APPROVED** on 2026-12-31.
**Original implementation base:** `feat/module1-ensemble-validation` at `124e50ea5ec95893ab82ebfdc9638d131ffce2eb`
**Historical working branch:** `feat/module1-ev03-remediation`
**Current review candidate:** `main` at integration commit `9d60d889f548ddbf70add69c8eb9ba42b187f376`; subsequent documentation-only commits may advance main. Review the exact main SHA recorded in the sandbox handout. The latest inspected code candidate contains targeted remediations for the 2026-12-31 review findings; it has not yet been independently reviewed.
**Validation:** the earlier historical sandbox review assessed EV-01 and EV-02 only, using archived source snapshots for `feat/module1-ensemble-validation` at `124e50ea5ec95893ab82ebfdc9638d131ffce2eb`; it was not a checkout of this working branch. A later exact-commit sandbox report inspected selected documents and source for this branch at `1df9224262bad4eeafd02d8fbb69e81ddec8751e`, and gave a **Review blocked / incomplete** verdict because it could not clone the repository (sandbox DNS failure); it ran no tests or runtime checks. The master plan defines both 15 engineering domains and an explicit EV-01 through EV-07 workstream. Those seven workstreams are the authoritative EV sequence for this project. The exact-commit report gave only preliminary source-informed classifications; it did not verify runtime behavior or certify any EV complete. EV-03 through EV-07 remain unverified until each receives its own implementation evidence and independent review. Historical review coverage must never be confused with current-branch verification. The integrated main tree includes the subsequent source changes from the development branch; their new/updated tests have not been executed in a local sandbox in this work session. Actual renderer integration, official Lupus/Kepler data acquisition, empirical calibration and physical formation convergence remain unverified; no scientific or production readiness is claimed.

## 1. Scope and non-goals

This work tracks the complete EV-01 through EV-07 sequence defined in the master plan, while preserving the exact review provenance for each workstream. The 15 engineering domains are cross-cutting architecture requirements, not replacements for the seven EV workstreams. An EV is not complete merely because source code, schemas or tests exist; completion requires execution evidence and the scientific or integration acceptance evidence specified for that EV.

Allowed:
- inspect and change Module 1 and EV extension source, tests, schemas, fixtures, validation runners and canonical documentation;
- add and run unit, integration and regression tests in the explicitly configured local review environment;
- run any bounded generation needed for testing, debugging, reproduction or validation across Module 1 and EV-01–EV-07, including synthetic ensembles, seed sweeps, observation-operator realizations, mesh/time-step sensitivity batches and regenerated diagnostic artifacts;
- acquire public source data selectively where required by EV-04/05, preserving immutable files and provenance outside the Git checkout;
- prefer deterministic seeds, explicit size/time/resource ceilings, versioned settings, output manifests and hashes. Inspect generated outputs rather than treating command completion as proof of correctness.

Not allowed in this work:
- run the full EV-02 production generation batch;
- regenerate the six historical Module 0/v0 reference worlds;
- overwrite or reinterpret those six reference worlds as Module 1 outputs;
- claim observational calibration without EV-04/EV-05 data and bias treatment;
- treat integration into `main` as production approval, release certification or permission to run the full EV-02 production batch.

The six historical Module 0/v0 worlds are optional reference datasets. Their existence is not a failed Module 1 regeneration, and they are not production targets, canonical identities or required scenarios. Their data may be used explicitly in isolated tests and scientific comparisons; ordinary generation never imports or reconstructs them.

## Current remediation changes and bounded outputs

The current remediation distinguishes the present-day abiotic envelope from the legacy bounded-timescale representation. When `timescale_summary.legacy_structural_timeline_role` identifies the present-day envelope, the output validator requires exactly one Eon, one Era and one Period; validates the parent chain, exact age-to-present coverage, current-node flags and non-biotic markers; and does not apply the legacy 80–700 Myr Era / 20–300 Myr Period bounds to that envelope. Legacy timelines retain their existing duration and parent-sum checks.

The EV-02 audit schema includes `unverified` in its status vocabulary because the schema's own unverified branch explicitly defines that state. SFMR recognizes `recalculate_observables` as a declared propagation action. EV-07 physical-mesh diagnostics preserve `unverified` separately from `failed`, with a distinct aggregate count and schema value. Regression tests cover these semantics.

The earlier bounded diagnostic package definition covered EV-01 lightweight sky entries, an EV-02 unverified audit sample, EV-03 synthetic statistics, selective EV-04 source acquisition and EV-07 formation-mesh sensitivity. Those outputs are diagnostic-only, write outside the checkout, hash their files and must record `production_generation=false` and `scientific_convergence_certified=false`. The current work does not rely on GitHub Actions artifacts as acceptance evidence. The 138-entry EV-01 catalogue, final world generation and EV-02 production batch are not run by this remediation.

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
| H8 | Historical reference fixtures were incorrectly elevated into production dependencies | Treat the six historical worlds only as optional reference/test data; independent population generation must require no canonical IDs or host-system map | A clean population run succeeds without historical-world files or mappings; reference tests remain isolated and optional |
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

### 3.2 Independent population generation is the primary Module 1 mode

Module 1 must generate arbitrary new planetary worlds from generated stars, disks, planets, initial conditions and reproducible seeds. It must not require any of the six historical Module 0/v0 worlds, canonical identifiers, scenario files or host-system mappings. Planet count remains an emergent result of the stellar/disk/formation model, not a fixed planets-per-system range.

The six historical worlds are optional reference and test data. Their useful environmental, chemical, geological and viability information may inform regression cases and scientific model evaluation, but they are not production templates, required inputs, canonical targets or regeneration obligations. Historical outputs must remain untouched by ordinary population-mode generation.

The existing explicit canonical-map validation may remain as an opt-in compatibility utility for a separately requested historical-reference experiment. It must never gate the ordinary population generation path. The default generation profile therefore sets `canonical_mode: false`.

### 3.3 World-generation design biases

Two world-generation biases are product requirements and must be visible in configuration, output provenance and tests.

**Earth-like familiarity target**

- The configured generation batch targets at least one physically compatible Earth-analogue candidate.
- Candidate selection uses generated host-star mass/luminosity, incident stellar flux at the actual orbit, planet mass, radius and surface pressure.
- The selector must not rewrite formation-derived stellar mass, luminosity, orbit, planet mass, radius or pressure to make a candidate pass.
- Only after a candidate passes the configured physical limits may the deterministic Earth-analogue profile narrow uncertain spin/climate priors (axial tilt, rotation, albedo and atmospheric bulk heat-capacity/molar-mass proxies).
- After world generation, the selected target must pass environmental eligibility, contain at least one surface biome with stable H2O solvent inventory, have hydrologic coverage 0.45–0.85 and area-weighted mean surface temperature 250–315 K. If not, that planet is failed and cannot be reported as the Earth analogue.
- If no candidate exists in the initial population, the runner may perform bounded deterministic conditional resampling of the configured target system; the default profile allows 128 attempts. Attempt count and derived formation seed are recorded. A required target still absent after those attempts fails closed before planetary-world generation. The runner must not silently choose or relabel an unsuitable planet.
- This is an Earth-like environmental/familiarity target, not an Earth clone. Module 1 must not insert oxygen as a biosignature or create animals. A downstream biological module owns organisms and may create recognizable terrestrial and marine animal analogues (including large terrestrial predators and marine apex predators analogous in ecological role to lions and orcas), together with additional novel and more evolved organisms.

**Latest-iteration beauty and danger balance**

- Every environmentally eligible world must be assessed for both beautiful/scenic and terrifying/hazardous surface places in its latest generated state.
- The assessment uses traceable physical evidence: relief, solvent presence/depth, cloud/moisture proxies, temperature, geothermal flux, radiation and wind shear.
- The result is written to the latest `world_state.json` as a final-iteration assessment. It must not rewrite or retroactively annotate earlier eons, eras or periods.
- If either category is absent, perform bounded deterministic world-seed resampling (eight attempts by default) while holding formation-derived star/planet properties fixed. Record attempts and selected seed. If either category remains absent, report `needs_generation_review`; the system runner must mark that planet as failed and withhold a successful downstream history/environment handoff. Do not invent a feature or claim that the requirement passed. The Module 1 → Module 3A environment handoff schema 1.1 carries the latest `world_state.json` artifact reference and the assessment itself.
- Aesthetic labels are presentation descriptors, not scientific measurements. A hazardous landscape is not automatically uninhabitable.

Module 1 remains abiotic. Environmental eligibility is not proof of abiogenesis or life. Module 3A (or its eventual successor) owns life emergence, organism identity, ecosystem structure, ecological succession and evolutionary history. The biological handoff must consume the generated world's actual spatial and temporal environmental data rather than a prewritten Earth-like organism list.

### 3.4 EV-02 production remains gated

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
- EV-03 population statistics must describe the unselected formation population. Earth-analogue target selection is a conditional design bias and must be reported separately; do not mix the selected candidate into unbiased occurrence or multiplicity statistics as though it were randomly selected.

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
6. Run focused Module 1 tests and then the configured Module 0 + Module 1 suite in the local review environment.
7. Run compileall and documentation/schema validation.
8. Record exact branch, commit, commands, pass/fail/skip counts and local execution environment.
9. Do not claim scientific calibration based on passing software tests.

## 6. Completion gates

- **R1 — Core remediation:** C1–C3, H2/H3/H4/H5 and the abiotic-life boundary have code changes and regression coverage. H1 is only partially resolved: fabricated slot chronology and random perturbation dates have been removed, but the causal archive still lacks coupled time-evolving climate, pressure, hydrology, redox, tectonics and volatile state.
- **R2 — EV-02 trustworthiness:** merger spacing, output isolation, direct-entry gates, source/runtime verification and deterministic replay have been implemented in the branch. **B6 remains open:** physical formation outcomes do not converge across the currently tested formation mesh. Production remains blocked until the numerical model is addressed, local validation passes on the exact candidate, a fresh independent review approves, and the deployment trust root/runtime is provisioned.
- **R3 — Independent world-generation and reference-data separation:** H8 is implemented; the six historical worlds remain optional references, while default population generation does not require historical IDs or host mappings. Earth-analogue selection and the latest-state landscape gate remain separately recorded.
- **R3a — Sky and artifact contracts:** H9/M6 implementation and tests exist. A standalone FOV/limiting-magnitude query and finite-sample angular density report have now been added to EV-01; actual game-renderer integration and visual-density acceptance remain open.
- **R4 — EV-03 implementation:** reproducible synthetic population summarization, schemas, audit diagnostics and bounded entry points exist. It remains synthetic-only and depends on the replay audit.
- **R5 — Validation:** **not complete** until focused and adversarial tests pass in the local review environment and a fresh independent review approves the exact candidate. The code is integrated into `main` for sandbox review only; no production generation or release approval is implied.

## 7. Explicit remaining scientific limitations

The current formation model remains reduced order. Mutual-Hill merger screening is not N-body integration. Gas giant formation, hydrodynamic disk evolution, pebble accretion, atmospheric escape, satellite formation, long-term orbital stability, calibrated condensation chemistry and stellar atmosphere spectra remain outside the current model unless separately implemented and validated. EV-03 distributions cannot establish agreement with nature without EV-04/EV-05 reference data and selection-function treatment.

The fresh EV-02 review's B6 experiment remains decisive evidence against physical convergence at the current formation mesh. For 100 systems at root seed 7, the reported runs produced 1,295 / 1,429 / 1,218 / 798 planets and total surviving masses of 247.1 / 226.8 / 196.7 / 156.3 Earth masses at formation resolutions 0.28 / 0.14 / 0.07 / 0.035 respectively. The 0.14 default is therefore not a converged physical result. The bounded EV-07 sensitivity capability is a diagnostic, not a convergence certificate; the production model must remain blocked until the growth/formation discretization is redesigned or scientifically bounded against an independent benchmark.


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


### Optional canonical-reference compatibility guard

The system runner still validates a canonical map if one is explicitly supplied,
and `canonical_mode: true` remains an opt-in compatibility mode. This path is
not used by the default population configuration and must not become a
precondition for ordinary world generation. The six historical worlds are
reference/test fixtures only; no host-system mapping is required for production
population generation.

The runner rejects non-integer, boolean, zero and negative system counts. If an
explicit optional canonical map is supplied, each system/planet pair is resolved
against the generated population before world generation. This is referential
integrity for that optional experiment, not a claim of historical identity or
scientific equivalence.

### EV-02 pipeline status, default profile and design-bias reporting

The root pipeline manifest propagates a module's non-completed status as
`completed_with_errors`; a partially failed Module 1 generation cannot be
reported as a fully completed GenosX pipeline. The default six-system profile
sets `canonical_mode: false` and declares the Earth-analogue and
latest-iteration landscape policies. The Earth-analogue target is selected only
from generated planets that pass the configured physical limits. When the
target is required and no eligible candidate exists, the runner stops before
planetary-world generation instead of fabricating a match.

The default profile targets one Earth-analogue candidate in the generated population. If the initial population has no physically eligible candidate, the runner performs up to 128 deterministic conditional formation attempts for the configured target-system slot. It does not fabricate or relabel a planet. Once a candidate is selected, its generated formation properties remain fixed while its deterministic world-seed attempts seek a generated world that passes Module 1 environmental eligibility, stable surface H2O, 0.45–0.85 hydrologic coverage, 250–315 K area-weighted mean surface temperature and the latest-state landscape gate. The generation manifest reports candidate `status` separately from actual `realization_status`.

The selected profile and its criteria are recorded in the generation manifest and planet configuration provenance. It narrows declared uncertain spin/climate priors only; it does not modify formation-derived stellar mass, luminosity, orbit, planet mass, radius or pressure. EV-03 must keep this conditional target selection separate from unbiased population statistics.

Every environmentally eligible world is assessed for both scenic and hazardous surface candidates. If either is missing, the runner performs up to eight deterministic world-seed attempts while keeping the generated star, orbit, mass and radius fixed. Each attempt records its seed, environmental-eligibility result, landscape status and Earth-analogue water/temperature evidence. If the requirement remains unmet, that planet fails and a successful downstream history/environment handoff is withheld. The assessment is strictly latest-state only; it does not annotate prior eons, eras or periods and does not claim that Module 1 generated life.

The Earth-analogue world's requested rich biosphere—including ecological analogues of lions, orcas and other familiar fauna plus novel and more evolved organisms—is a downstream Module 3A requirement. Module 1 remains abiotic and supplies the actual generated spatial, chemical and temporal environmental evidence. Biological realization has not been implemented or demonstrated by the Module 1 work described here.

### Population-only formation preview

Use the root CLI command to inspect deterministic star, disk and emergent
planet records without generating planetary worlds:

```bash
python genosx.py preview-systems \
  --config fixtures/generation/default.json \
  --output outputs/population_preview.json
```

The command invokes only the reduced-order system-population generator. It does
not bootstrap Module 0, create planetary worlds, apply world-level climate
profiles, write planetary histories or create environmental handoffs. It is a
formation diagnostic, not a canonical mapping exercise, not the EV-02
production batch and not observational calibration.

## 8. EV-03 through EV-07 progression notes (authoritative scope; completion remains evidence-gated)

The EV workstream is an evidence sequence, not seven interchangeable test labels. Completion of a software milestone does not imply empirical calibration, production-world success or scientific validation.

### EV-01 — catalogue sizing and lightweight sky output

**Scope:** size the product's canonical full-world population separately from background/lightweight sky entries, and generate the latter without creating full planetary-world artifacts.

**Required evidence:**
- Strict integer validation and bounded, documented catalogue settings.
- Stable IDs and deterministic star/disk/planet records from the configured seed.
- Finite 3D position, distance, parallax, V-band magnitude and color proxies, with units and model limitations.
- Default sizing is six requested full-world systems plus 138 lightweight entries (144 total) under the current presentation assumption of 24 visible entries per sky field.
- A lightweight catalogue run records `full_world_generation_count: 0` and cannot create world grids, chemistry, climate, histories or life handoffs.

**Exit condition:** sizing tests and a deterministic 138-entry lightweight-catalogue integration run pass; a real renderer test confirms the camera/FOV/limiting-magnitude density target. The 144 count is a product planning target, not a prediction of real stellar or planetary occurrence.

**Current state:** the sizing calculator and deterministic lightweight sky-catalogue generator exist. The catalogue now also exposes `query_sky_field`, which filters systems by a normalized viewing direction, circular angular radius and apparent-V limiting magnitude; it reports the exact spherical-cap solid angle/area, visible count and finite-sample systems-per-square-degree density. Results explicitly label their photometry and density as uncalibrated presentation proxies and retain the source catalogue fingerprint. Regression tests cover angular inclusion/exclusion, limiting magnitude, density arithmetic, invalid geometry and duplicate IDs. These tests have been authored but not executed in a sandbox. The actual renderer/camera integration, occlusion/crowding behavior, renderer frame-time budget and product-specific visual-density target remain open; this catalogue query is not a substitute for those checks.

### EV-02 — formation conservation, ancestry audit and execution gate

**Scope:** independently audit the reduced-order stellar-disk formation result and make every full-world production route fail closed without exact, independent approval.

**Required evidence:**
- Independently reconstructed disk inventory and annulus geometry.
- Complete embryo, migration, merger-parent and final-planet ancestry; every embryo consumed exactly once.
- Recomputed mass-weighted merger outputs, radial bounds, strict orbital ordering and post-screening spacing.
- Strict event/ledger typing, resolution-cap accounting and explicit `incomplete`/`failed` status; capped systems cannot be certified as complete.
- Runner and public full-world APIs verify an Ed25519 approval for the exact clean checkout. Approval provenance identifies the source revision and runtime; the trusted public key is provisioned outside the checkout and private-key custody is independent.
- No pipeline, direct generator, adapter or CLI shortcut may promote an incomplete/failed system to a successful full-world result.

**Exit condition:** all targeted regression and adversarial gate tests pass on the exact candidate SHA in the local review environment; a fresh independent review returns APPROVED for that SHA; deployment trust material/runtime is provisioned and verified. The full production batch still requires the owner's separate explicit authorization.

**Current state:** the remediation branch repeats adjacent mutual-Hill screening after every mass-weighted merger until the surviving prefix satisfies the spacing rule; the regression exercises the three previously reported seed/count batches (738 systems total). Output and SAR paths are externalized; runtime-configured Python module executors are rejected; public full-world APIs, runner, root pipeline, CLI and registered direct adapters require signed approval; preview/statistics/sky routes are bounded and explicitly non-production. The production verifier checks tracked Python source bytes against Git blobs, detects hidden/untracked Python import sources and requires an isolated, read-only runtime with protected import roots and interpreter identity. The audit separately regenerates each system from caller-held root seed, system index and formation settings; an internally consistent record without replay is explicitly `unverified`, not `passed`. The v3 world timeline is a non-causal present-day abiotic envelope; `planetary_evolution.json` remains the separate age-before-present thermal/impact archive. The current source includes the previously reviewed syntax/import/schema remediations. This work has added EV-07 diagnostics that expose effective formation resolution and prevent capped meshes from passing the diagnostic gate; these changes have not been run in a local sandbox. EV-02 software hardening is not equivalent to physical convergence or production approval.

**Important unresolved evidence:** B6 physical formation-mesh non-convergence remains open and blocks EV-02 production. The earlier 100-system seed-7 experiment produced 1,295 / 1,429 / 1,218 / 798 planets and total surviving masses of 247.1 / 226.8 / 196.7 / 156.3 Earth masses at formation resolutions 0.28 / 0.14 / 0.07 / 0.035. The new diagnostic improvements do not change those physical results or certify convergence. A fresh independent reviewer has not approved the integrated exact SHA, and the external trusted public key/immutable deployment runtime have not been provisioned. Do not run full production generation.

### EV-03 — reproducible synthetic population diagnostics

**Scope:** describe the unselected synthetic formation population; do not fit it to observations or call it calibrated.

**Required evidence:**
- Per-system seeds, stellar/disk variables, zero-planet outcomes, planet properties and formation audit states.
- System-weighted and planet-weighted summaries; sample accounting; multiplicity including zero; quantiles/histograms; adjacent-period and spacing diagnostics; stratified correlations.
- Deterministic bootstrap seed/replicates, quantile/histogram method, versioned schema, artifact hashes and explicit failure/cap diagnostics.
- Bounded software/diagnostic entry points cannot silently become production ensemble runs; current diagnostic maximum is 50 systems.
- Conditional Earth-analogue resampling is reported separately from unbiased formation-population statistics.

**Exit condition:** exact-schema and mutation tests pass in the local review environment; deterministic smoke outputs reproduce byte-for-byte; the 50-system ceiling and failure reporting are verified. No observational agreement claim is made.

**Current state:** implementation, versioned schemas, audit-status distinctions, artifact verification and bounded diagnostic entry points exist. The 50-system diagnostic ceiling is separate from the 138-entry EV-01 lightweight catalogue, and EV-03 artifacts resolve outside the source checkout. A new input-hardening change rejects boolean/negative seeds, malformed system limits, non-object settings, non-finite configuration values and invalid bootstrap seeds before invoking the generator; it also hashes canonical finite JSON settings. Regression tests have been added for these cases. These changes have not been executed in a sandbox. EV-03 remains synthetic-only and no smoke result is treated as observational calibration or production evidence.

### EV-04 — observational source acquisition and provenance

**Scope:** ingest published disk-survey measurements without changing or silently reinterpreting source values.

**First dataset:** Ansdell et al. (2016), CDS/VizieR J/ApJ/828/46, DOI `10.3847/0004-637X/828/1/46`.

**Required evidence:**
- Preserve the 93-object parent sample separately from the 89 targets represented in the ALMA continuum/gas tables. The four parent-sample objects missing from those measurement tables remain unobserved, not nondetections.
- Preserve signed continuum fluxes, statistical uncertainties, the separate 10% absolute flux-calibration fraction, limit flags, non-detections, units, source identifiers and table row order.
- Verify source row totals (93/89/89) and reported detections (62 continuum, 36 13CO, 11 C18O) before admitting the catalog to calibration.
- Record the official source URL, DOI/citation, retrieval time, source-file byte counts and SHA-256 hashes. Raw tables stay immutable and outside the Git checkout. Importer output remains a derived view.
- Do not convert measured dust mass directly into total disk mass or infer a gas mass without preserving the paper's opacity, temperature, CO abundance/depletion and censoring assumptions.

**Exit condition:** official raw tables are acquired and hash-verified; the importer passes against the real 93/89/89 catalog and its published detection totals; all missing/limit/uncertainty semantics survive round-trip export.

**Current state:** the fixed-width importer and synthetic-fixture tests exist. A CDS downloader/manifest verifier is registered as `module1.ev04.lupus_catalog.ingest@1.0.0` with request/result schemas and a mocked capability-contract test. The downloader uses the current CDS archive path below `/ftp/cats/`, retrieves the original ReadMe and three raw tables as one archive bundle, verifies SHA-256/byte counts and published row/detection totals, and preserves source files outside the checkout. Its transport checks now reject HTTPS-origin changes (including nonstandard ports and credential-bearing redirects), and the verifier rejects symlinked source files/manifests. The bounded live-data runner writes a top-level `bundle_manifest.json` covering source and result files, byte counts, SHA-256 hashes, exact GenosX revision, working-tree cleanliness and runtime versions; the schema and mutation tests cover the bundle. The raw CDS files have not yet been acquired and inspected in a local runtime in this work session. The official 93/89/89 row totals and 62/36/11 detection totals therefore remain unverified against real files. The exit condition remains open.

### EV-05 — observation operators and selection-function modelling

**Scope:** compare simulated populations to what a survey could actually observe, not directly to an unfiltered intrinsic population.

**Required evidence:**
- For disk surveys, derive synthetic continuum/line observables from latent disk properties with explicit dust temperature, opacity, distance, optical depth, gas chemistry/CO depletion and instrumental noise/sensitivity assumptions. The first implemented continuum kernel uses the optically thin/isothermal relation and explicitly leaves optical-depth, morphology, line-emission and target-selection components open.
- Apply the survey's target selection, angular-resolution limits, censoring, upper limits and detection criteria. Retain unobserved targets and nondetections distinctly.
- For mature-planet comparisons, use the DR25 per-target pipeline-completeness contour built from the target's window-function FITS, one-sigma-depth FITS and the DR25 pipeline detection-efficiency model. That contour is conditional on a transiting signal; apply geometric transit probability separately. Keep candidate-reliability/false-positive information as a separate source-declared weight, not part of detection completeness. Do not use Kepler detection corrections as a substitute for ALMA disk-survey selection.
- Every comparison labels intrinsic vs detected sample, selection denominator, false-positive/reliability treatment, missingness and uncertainty.

**Exit condition:** a synthetic-recovery test recovers a known input population through each observation operator; censored likelihoods handle upper limits; held-out data are not used to tune the operator.

**Current state:** four versioned EV-05 capabilities are registered: Lupus 890 μm continuum observation, selective Kepler DR25 source-asset acquisition, Kepler DR25 per-target contour generation, and Kepler DR25 observation. The Lupus continuum operator is now version 1.1.0. It maps latent dust mass to noisy integrated flux, preserves not-observed targets and nondetections, applies a shared survey calibration draw, and scales per-target integrated Gaussian noise as per-beam RMS times the square root of an optional effective independent-beam count (default one). Request/result schemas and the scientific-model registry were updated together. Regression tests cover the beam-count input bounds, noise/threshold scaling, schema compatibility and Monte Carlo recovery of the analytically implied Gaussian-threshold detection probability. The Kepler operator verifies the pinned NASA KeplerPORTs source and per-target assets, applies the DR25 circular-orbit geometric transit probability separately from pipeline completeness, and keeps candidate reliability as a distinct weight. A corresponding Monte Carlo regression test verifies that the observed detection fraction approaches the declared probability and is independent of candidate reliability. These recovery tests have been authored but not executed in a sandbox. The software fixtures remain synthetic and do not establish numerical reproduction against official DR25 data. The builder currently supports circular orbits only. The Lupus kernel still excludes beam convolution, spatial filtering, free-free contamination and disk optical-depth structure; both survey operators still need broader target-selection/censoring recovery tests and real-source validation. Actual Lupus CDS tables and DR25 inputs remain outstanding; neither operator constitutes empirical calibration.

### EV-06 — scientific parameter calibration and uncertainty quantification

**Scope:** infer formation-model parameters from multiple compatible datasets after EV-04/05 are complete.

**Required evidence:**
- Versioned likelihood and nuisance-parameter definitions, observational covariance, measurement errors, selection functions and data-provenance fingerprints.
- A hierarchical treatment for survey/region age, stellar mass, metallicity, environment and survey-specific systematics; no pooling of unlike radius/mass definitions.
- Parameter identifiability, prior sensitivity, posterior convergence, parameter covariance and model-discrepancy reporting.
- Predeclared calibration/validation splits by independent survey, region or cohort. Do not randomly split correlated measurements from the same target across train and holdout.
- Posterior predictive checks for disk masses, sizes, lifetimes, stellar-mass trends, multiplicity and surviving planet populations, with explicit scope limits.

**Exit condition:** the calibration pipeline is reproducible from immutable EV-04 data and EV-05 observation operators; independent holdout results fall within declared uncertainty or the model discrepancy is reported and the model remains uncalibrated.

**Current state:** a versioned preregistration schema and registered `module1.ev06.calibration_protocol.validate@1.0.0` capability validate dataset-role coverage, strict freeze-time order, independent calibration/holdout custodians, role-separated source-manifest hashes, group-leakage prevention, fit-only likelihood bindings, observation/selection operator versions, covariance provenance, finite distribution priors and preregistered predictive-check intervals for fit/validation/blind-holdout roles. The capability request schema contains a repository-relative `$ref`; candidate `966cdb4a07dc65b5e7e30dba772c8bc5f9858f99` adds repository-confined local-file reference resolution in the capability registry. The result remains explicitly `protocol_validated_not_calibrated`; no raw survey data are loaded, no likelihood is evaluated, no posterior is sampled and no model parameter is calibrated. The reference-resolution fix is not yet validated by the focused EV-06 executor test. Real EV-04/EV-05 inputs, hierarchical fitting, identifiability, uncertainty propagation and posterior predictive computation remain open.

### EV-07 — blind validation, numerical/scientific convergence and release certification

**Scope:** establish whether a calibrated model predicts independent evidence and meets its declared physical/operational envelope.

**Required evidence:**
- Blind holdout predictions are frozen before unblinding and compared with predeclared metrics/uncertainties.
- Numerical convergence is tested for the physical formation mesh, not only the reporting/accounting ledger mesh. Compare relevant outputs under mesh refinement and time-step changes.
- Reduced-order migration/merger results are compared against direct N-body benchmarks; disk growth/transport assumptions against hydrodynamic or validated population-synthesis benchmarks; thermal/impact components against independent reference datasets and energy/invariant checks.
- Sensitivity, uncertainty propagation, failure modes and out-of-domain behavior are documented. No single Earth analogue or six reference worlds serve as the sole calibration target.
- Independent scientific and software reviews are recorded against an immutable exact revision. Any material source change restarts the applicable review/holdout gate.

**Exit condition:** blind validation passes its declared metrics (or the model is explicitly limited/rejected), all critical scientific limitations are documented, production security and artifact provenance are verified, and an independent release decision approves the exact revision.

**Current state:** a bounded deterministic `analyze_formation_mesh_sensitivity` diagnostic and registered `module1.ev07.formation_mesh_sensitivity@1.0.0` analyzer vary the physical embryo-formation mesh while holding the reporting/accounting grid fixed. The diagnostic reports zero-planet fraction, system-weighted multiplicity, total surviving planet mass, planet-mass/orbital quantiles, empirical KS distances, per-system audit/replay/cap status and declared diagnostic tolerances. A source-level reliability fix now initializes each system's audit result independently, so an audit exception cannot reuse a prior system's replay status or leave the result unbound. The report now distinguishes requested from effective formation-bin resolution and marks any run that hits the 256-bin cap; capped runs cannot pass the declared diagnostic gate. The schema and regression test were updated to cover audit failure isolation and the resolution ceiling. These changes have not been executed in a sandbox. Separately, `analyze_resolution_sensitivity` varies only the reporting/accounting annulus grid while requiring an identical formation-output fingerprint; this checks ledger-grid independence, not physical formation convergence. The previously reported B6 experiment showed substantial physical mesh sensitivity (including a non-monotonic planet-count response and falling total surviving mass). No physical convergence is established. A physical redesign, independent N-body/hydrodynamic benchmark, external blind holdout, multi-survey calibration and scientific release review remain open; the output remains explicitly `scientific_convergence_certified: false`.

### Global sequencing and stop rules

- EV-01 can proceed as a lightweight product catalogue task and does not authorize full-world production.
- EV-02's full-world production gate remains closed until exact-SHA independent approval, trust-root provisioning and separate owner authorization.
- EV-03 is synthetic-only and bounded to 50 systems; it does not replace EV-04 or EV-05.
- EV-04 must complete before any empirical calibration. EV-05 must complete before comparing intrinsic synthetic populations to observed detections.
- EV-06 must complete before describing model parameters as observationally calibrated.
- EV-07 is the final independent predictive-validation and release gate. A passing software test suite alone never completes EV-07.
- **Bounded generation authorization:** run any bounded synthetic generation, fixture creation, diagnostic ensemble, reduced-size simulation or regeneration needed to test, debug, reproduce or validate Module 1 and EV-01–EV-07. Prefer deterministic seeds, explicit size/time/resource ceilings, external output directories and recorded provenance. This authorization includes generation used to diagnose scientific behavior (including mesh/time-step sensitivity); it does not authorize an unbounded/full production population, does not convert synthetic evidence into empirical validation, and does not waive EV-02's exact-SHA approval gate or the owner's separate production authorization.


## Latest exact-commit sandbox review status

The earlier sandbox review dated 2027-01-01 confirmed that the remote branch and PR #3 both resolved to `1df9224262bad4eeafd02d8fbb69e81ddec8751e`, but that sandbox could not obtain a Git checkout because DNS resolution for `github.com` failed. The later integration merge into main is recorded separately in `modules/1_worlds/docs/LOCAL_VALIDATION.md` and the repository-level sandbox handout. It inspected selected documents and source through read-only GitHub API access. It did not run dependency installation, tests, compilation, schema validation, the EV-03 smoke command, live source acquisition, or runtime security probes. No production generation was run. Its verdict was **Review blocked / incomplete**; this is not a pass or approval of the candidate.

That review assessed the seven EV workstreams at a preliminary documentation/source level and all 15 engineering domains, but it did not verify runtime behavior. It identified critical open blockers in physical formation-mesh convergence, coupled environmental history and active downstream Module 2/3A implementation. The report is an evidence record for what was inspected and what was not run; it must not be upgraded to a successful validation result.

After that review, the Kepler DR25 asset downloader was hardened to reject redirects and final download URLs that change HTTPS origin, use non-default ports or contain URL credentials. Focused regression tests were added for these cases. These changes are source-level work only: they have not yet been executed in a local checkout or independently reviewed. The next review must pin the new branch HEAD and run the relevant focused tests as well as the broader validation sequence.
