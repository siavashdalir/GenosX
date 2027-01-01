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

The ported implementation was reconciled against the corresponding files on feat/module1-ev03-remediation; the Lupus downloader test received a missing pathlib.Path import correction during that reconciliation. The planetary-evolution test module retains the nine tests that exercise the standalone impact/thermal/geological/history components; its final test, which requires the feature branch's not-yet-ported planet_config_builder integration, was deliberately excluded. The existing v3.1.0 generation engine and its reference outputs were not replaced or modified by this port.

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
