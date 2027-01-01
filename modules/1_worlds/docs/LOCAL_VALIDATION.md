# Module 1 v3.1.0 — Validation Record

## Evidence carried into this release

The selected ChatGPT v3 reference package reported its own strict Module 1 test run as 15 passed, 0 failed, and 0 skipped with the live Module 0 dependency available. Its six-world production batch and separate Earth Prime 96×192 run were generated with the live registry. Its Module 2 compatibility checks succeeded for all six worlds. The Module 3A loader accepted all six world inputs; a complete Module 3A simulation was not certified because a downstream adapter currently fails when it calls `dataclasses.asdict()` on a `mappingproxy` value.

The six-world output manifests carried with the candidate package were independently checked during this merge: all 114 recorded file hashes match. The emitted niche/pocket rows use distinct physical `grid_cell_id` values. The preserved generated outputs are the CGPT reference run, not newly regenerated outputs from the refactored source.

## Validation performed in the isolated merge workspace

The merge workspace did not contain the sibling `modules/0_registry` checkout or its live data directory. The test harness therefore skips the strict live-Module-0 integration suite when that dependency is unavailable; it does not substitute a mock registry or fallback data.

- `python -m compileall -q code`: passed.
- `PYTHONPATH=code python -c 'from module1_world_engine.v3_engine import ...'`: passed; compatibility facade imports expected public functions.
- `python -m pytest -q`: 5 passed, 14 skipped in this isolated environment.

The 14 skips are environment-dependent integration tests, not passing claims. They must be rerun in the full GenosX checkout with `MODULE0_DATA_DIR=modules/0_registry/data` and `PYTHONPATH=modules/0_registry/code:modules/1_worlds/code` before treating CI as release-certified.

## Canonical reference outcomes

| World | Outcome | Biomes | Unique pockets | Rationale |
|---|---:|---:|---:|---|
| boron_nitrogen | VIABLE_LIFE | 16 | 360 | Abiotic-to-biotic gate passed |
| cryogenic_silane | VIABLE_LIFE | 16 | 360 | Abiotic-to-biotic gate passed |
| earth_prime | STERILE_WORLD | 16 | 36 | Catalyst trace inventory absent; no invented catalysts |
| nyx_sterile | STERILE_WORLD | 16 | 0 | No qualifying solvent/redox environment |
| siloxane_dense | VIABLE_LIFE | 16 | 360 | Abiotic-to-biotic gate passed |
| sulfur_chain | VIABLE_LIFE | 16 | 360 | Abiotic-to-biotic gate passed |

Earth Prime's sterile result is intentional under the supplied fixture. A human-habitable label is not inferred from the familiar name; the scenario must provide the chemistry and catalyst inventory needed by the Module 0 contract.

## Observational calibration foundation — port status

The main branch now contains an isolated, opt-in calibration package covering Lupus 2016 source-table ingestion and verification, selective Kepler Q1–Q17 DR25 asset acquisition, Kepler completeness/observation operators, Lupus-like 890 μm continuum forward observations, an Earth-reference long-lived radiogenic-heating benchmark, an independent surface-gravity/hydrostatic-profile utility, and opt-in impact, thermal, geological and planetary-history components. The port includes eight focused test modules, three Module 1 JSON Schemas, the Lupus request contract schema, and a versioned Module 0 planetary-prior dataset. The calibration subpackage is explicitly included in the setuptools package list; jsonschema is a base dependency and the numerical/FITS stack is isolated in the kepler-dr25 extra.

The initial calibration and planetary-history components were reconciled against the corresponding files on feat/module1-ev03-remediation; the Lupus downloader test received a missing pathlib.Path import correction. The subsequent integration merge brought in the system-formation and planet-config builder dependencies, and restored the complete feature-branch planetary-evolution test module. The v3.1.0 generation baseline and canonical reference outputs remain present; selected Module 1 subsystem files were updated to support the new system/history/handoff path.

**Execution status:** the six calibration test modules have not been executed in this environment. No live CDS/VizieR or NASA Exoplanet Archive acquisition was performed, no Kepler completeness product was built from live assets, and no empirical fit/posterior calibration or scientific acceptance review is claimed. Run the focused tests from the repository root with the Module 1 source path enabled, then run the full Module 1 suite with the live Module 0 data configured. Install .[dev] for pytest; install .[kepler-dr25] before exercising the FITS/HDF5-backed Kepler product builder.

Suggested local validation commands (not executed as part of this port):

```bash
python -m pip install -e ".[dev,kepler-dr25]"
export PYTHONPATH="modules/0_registry/code:modules/1_worlds/code${PYTHONPATH:+:$PYTHONPATH}"
export MODULE0_DATA_DIR="modules/0_registry/data"
python -m pytest -q \
  modules/1_worlds/tests/test_gravity.py \
  modules/1_worlds/tests/test_kepler_dr25_assets.py \
  modules/1_worlds/tests/test_kepler_dr25_observation.py \
  modules/1_worlds/tests/test_lupus_2016_downloader.py \
  modules/1_worlds/tests/test_lupus_2016_importer.py \
  modules/1_worlds/tests/test_lupus_observation_operator.py \
  modules/1_worlds/tests/test_planetary_evolution.py \
  modules/1_worlds/tests/test_radiogenic_reference.py
python -m pytest -q modules/1_worlds/tests
```

## Full EV integration merge — sandbox review status

The feature branch was integrated into main with a two-parent merge commit:

- Integration merge commit: `9d60d889f548ddbf70add69c8eb9ba42b187f376`
- Original feature head: `41182f4ba5262a3ce392f141128a6002fb6db936`
- Merge method: manually reconciled Git tree; main retained as first parent and the complete feature branch retained as second parent.
- Integrated tree delta relative to the pre-merge main: 135 paths, 18,205 additions and 223 deletions.
- The review PR #3 was retargeted to main and GitHub reports it closed/merged with the integration commit above.

The merge includes the shared execution/contract framework, module-owned capability adapters, the system-generation and system-runner path, EV-01–EV-07 utilities and schemas, fixtures, tests, scripts and engineering documentation. Existing main versions were retained for the root README, current Module 1 README/validation guide, and Module 1 CI workflow where their branch copies were stale or tied to a self-hosted runner. The module-owned Module 1 subsystem files and Module 0B loader/model were reconciled to the feature implementation where required by the new pipeline.

**Verification status:** no test, compile, schema-validation or runtime command has been executed against the merged commit. An attempted shallow clone of GitHub from the available sandbox failed because the environment could not resolve github.com. The GitHub API confirmed the merge commit, branch head, tree contents and PR merge state; this is repository-state verification only, not runtime verification. A fresh sandbox with GitHub access must run the commands in the review handout.

The merge does not certify EV-01 renderer acceptance, EV-02 physical convergence, EV-04 live source reconciliation, EV-05 empirical survey validation, EV-06 empirical calibration, EV-07 blind validation or production readiness. Full-world generation remains gated by signed exact-commit approval.
