# GenosX Module 1 — Independent Planetary World Generation

Module 1 is the general-purpose, abiotic planetary-world engine. It must generate new worlds from generated stellar/planetary systems and reproducible initial conditions without requiring the six historical Module 0/v0 reference worlds.

Module 1 generates physical and environmental conditions. It does **not** assert that organisms exist or generate animal species. Abiogenesis, organisms, ecosystems and biological evolution belong to downstream biological modules (planned Module 3A). Module 1 supplies the detailed environmental and historical conditions those modules must depend on.

## Strict dependencies

Module 0 is a required sibling module. It is not copied, mocked, or patched by Module 1. In the GenosX repository, install with the repository paths:

```bash
python -m pip install -e ".[test]"
PYTHONPATH=../0_registry/code:code MODULE0_DATA_DIR=../0_registry/data pytest -q
```

The runtime requires `Module0Registry.require_live_snapshot()` to report `ready_immutable`, `any_fallback == False`, and no cross-reference warnings. Missing elements remain zero; world nudging never fabricates a starter chemistry inventory.

## Independent population-to-world generation

From the repository root:

```bash
python genosx.py generate --config fixtures/generation/default.json
```

This runs the procedural stellar/disk/planet population generator and generates Module 1 worlds for the resulting planets. Planet counts are emergent from stellar mass, disk mass and structure, formation timescales, migration and merger screening; they are not selected from a fixed planets-per-system range.

**Production gate:** the command is intentionally fail-closed unless the settings JSON contains a valid Ed25519 `production_approval` attestation for the exact running revision and an `expected_commit_sha` matching that revision. Approval files/public keys are provisioned outside the checkout. A normal unapproved developer checkout cannot run full-world generation. The approval must come from a fresh independent review of the exact candidate; owner authorization for the production batch is a separate step. Outputs and SAR records are stored outside the source checkout by default.

The default profile is independent of historical-world mappings. It includes an explicit Earth-analogue target bias:

- Select the best physically compatible generated planet within documented stellar-mass, incident-flux, planet-mass, radius and pressure limits.
- Apply a reproducible Earth-analogue climate/spin prior to that selected world only.
- Never overwrite its generated host star, mass, radius, orbit or pressure to force a match.
- If the configured target is required and no eligible candidate exists in the initial population, the runner performs bounded, deterministic conditional resampling of the configured target system (128 attempts in the default profile). If no candidate is found, it fails before planetary-world generation rather than silently relabeling an unsuitable planet. Every attempt's seed, environmental-eligibility result, landscape status and surface-water count are recorded in provenance.

The selected Earth-analogue world must also pass Module 1 environmental eligibility, contain stable surface H2O, have a hydrologic coverage fraction of 0.45–0.85, and have an area-weighted mean surface temperature of 250–315 K. Otherwise the target planet is marked failed rather than called Earth-like. The generation manifest distinguishes candidate selection from successful realization: `status` records physical candidate selection, while `realization_status` passes only after the generated world satisfies the environmental, water, temperature and landscape gates.

This is a familiarity bias, not a claim of an exact Earth clone. In particular, Module 1 does not add atmospheric oxygen as evidence of life or generate lions, orcas, or other organisms. A downstream biological module may use the Earth-analogue profile as an ecological design target and generate recognizable terrestrial and marine animal analogues alongside novel, more evolved organisms.

## World-history semantics

The version-3 `world_geologic_timescale.csv` and `biome_period_timeseries.csv` are currently a **single present-day abiotic envelope**, not a fabricated geological chronology. The compatibility timeline has one EON, one ERA and one PERIOD covering the configured planetary age; all nodes carry `life_presence: NOT_ASSERTED` and no causal boundary event is invented. The `perturbation_events.csv` and `perturbation_biome_effects.csv` files are empty for this envelope.

The age-before-present thermal/impact sequence and evidence-derived geological boundary candidates are stored separately in `planetary_evolution.json`. That archive is the current causal history product, but it remains a reduced-order sidecar: climate, pressure, hydrology, volatile cycling, tectonics and geochemistry are not yet coupled as time-dependent states across the full planetary age. Do not treat the compatibility envelope as a historical climate simulation or the archive as a complete abiogenesis/evolution environment.

## Latest-state landscape balance

Every generated world receives a `final_iteration_landscape_assessment` in `world_state.json`. It identifies beautiful/scenic and terrifying/hazardous surface-biome candidates using explicit physical evidence such as relief, solvent presence/depth, cloud/moisture proxy, temperature, geothermal flux, radiation and wind shear.

For environmentally eligible worlds, the assessment reports whether both categories are present. A missing category triggers deterministic world-seed resampling (eight attempts in the default profile) while keeping the generated star, orbit, mass, radius and other formation properties fixed. If the categories are still absent, the final assessment remains `needs_generation_review`; the system runner marks that planet generation as failed and does not produce a successful history/biology handoff. Features are never silently fabricated. The Module 1 → Module 3A handoff (schema 1.1) carries references to the latest `world_state.json`, the gridded geography, grid metadata, biome catalogue and time series, chemical-pocket inventory/history, tectonic and hydrology tables, perturbation records, geological timescale, Earth-analogue environmental acceptance evidence and the landscape assessment so downstream biology and future 3D tooling can consume the same spatial evidence. This assessment applies only to the latest generated world state. It does not retroactively label earlier eons or eras as having the same landscapes.

The labels are procedural presentation descriptors, not objective aesthetic measurements. A terrifying place is not automatically biologically uninhabitable.

## Historical six-world data

The six historical worlds are optional reference and testing material only. They can inform regression tests, scientific comparisons and model improvements. They are not production templates, required inputs, canonical targets or host-system mapping obligations. Independent population generation must work when no historical-world identifier or mapping is supplied.

The historical data must not be overwritten or regenerated as part of ordinary Module 1 population generation. Any scenario-specific test must be explicitly invoked and kept separate from population-mode generation.

## Validate an output bundle

```bash
module1-world-engine validate --world-dir <resolved-output-root>/<system_id>/<planet_id>
```

## Layout

- `code/module1_world_engine/`: formation orchestration, world configuration, geophysics, surface grid, climate, hydrology, geochemistry, biomes, geology, history, serialization, validation and world-bias assessment. Its `calibration/` subpackage contains offline observational-catalog importers; it is not called by production generation.
- `code/module1_world_engine/calibration/lupus_2016.py`: fixed-width CDS/VizieR importer for Ansdell et al. (2016), catalog `J/ApJ/828/46`. It preserves the parent sample, observed-target subset, signed continuum fluxes, statistical errors, CO limit flags and reported gas-mass bounds. It does not fit or change priors.
- `tests/`: deterministic population tests, physical invariants, formation-ledger audits, world-bias tests, environmental-history contracts and regression coverage.
- `fixtures/generation/`: independent population-generation settings.
- `fixtures/six_worlds/`: optional historical reference scenarios; not required by population mode.
- `docs/`: scientific assumptions, architecture, EV specifications, schemas and validation evidence.

See [World-generation design biases](docs/WORLD_GENERATION_DESIGN_BIASES.md) for the Earth-analogue and latest-state landscape requirements. See [EV remediation and EV-03 specification](docs/EV_REMEDIATION_AND_EV03_SPEC.md) for the implementation and experiment gates. See [Implementation and project state](docs/IMPLEMENTATION_AND_PROJECT_STATE.md) for the verified branch, completed changes, validation evidence, remaining work and production-generation status. See [Module 1 generation and enrichment guidelines](docs/GENERATION_AND_ENRICHMENT_GUIDELINES.md) for the required future dependency-graph, formula/model registry, change-propagation and PEE integration; the shared runtime architecture is not yet implemented.

## EV-03 bounded software smoke run

A bounded three-system EV-03 smoke run is available from the repository root:

```bash
PYTHONPATH=modules/1_worlds/code python -m module1_world_engine.ensemble_statistics \
  --count 3 --seed 222 --bootstrap-seed 9 --bootstrap-replicates 20 \
  --formation-json fixtures/ensemble/ev03_smoke_formation.json \
  --output /tmp/genosx-ev03-smoke
```

This is a software-validation fixture only. EV-03 describes the unselected synthetic population and must not mix in the targeted Earth-analogue selection when reporting unbiased formation statistics. Any targeted world-profile selection must be reported separately as a conditional design bias. This command does not run the EV-02 production batch or EV-04/EV-05 observational comparison.

## Population-only preview (no planetary worlds)

```bash
python genosx.py preview-systems \
  --config fixtures/generation/default.json \
  --output outputs/population_preview.json
```

The preview lists generated stars, disks and emergent planets. It does not bootstrap Module 0, generate planetary worlds, apply world-level climate profiles, create histories or write environmental handoffs. It is a diagnostic of the formation population, not a production run and not a canonical mapping exercise. Relative output paths are rooted under `$XDG_STATE_HOME/genosx` (or `~/.local/state/genosx` when unset); the CLI prints the resolved external path. Absolute output paths inside the source checkout are rejected.

## EV-04 observational data acquisition

The Lupus 2016 importer is offline and does not download data. The opt-in acquisition command downloads the official CDS/VizieR ReadMe and fixed-width tables, validates table-row and detection-count invariants, hashes each raw source file, and stores the immutable raw dataset outside this repository:

```bash
python -m module1_world_engine.calibration.fetch_lupus_2016 \
  --output ~/.local/share/genosx/reference-data/lupus_2016
```

The directory must not already contain unmanaged content. Re-running the command against an existing verified dataset checks its recorded hashes and returns the existing manifest; it does not overwrite source files. The downloader is not a calibration fit. The real CDS tables still need to be acquired and inspected before EV-04 can be marked complete.

## EV-05 synthetic Lupus continuum observation operator

A contract-registered synthetic operator is available as `module1.ev05.lupus_continuum_observation@1.0.0`. It uses the optically thin/isothermal 890 μm continuum relation with explicit temperature, opacity and distance; adds a shared absolute-calibration draw and independent per-target statistical noise; and preserves detections, nondetections and parent-sample targets that were not observed separately.

Its result contract is `schemas/lupus_continuum_observation.schema.json`. The model is explicitly a first-order synthetic observation kernel. It does not yet model optical-depth structure, beam convolution/spatial filtering, free-free contributions, detailed line observables, or the actual survey target-selection process. It does not consume the real Lupus catalog or perform calibration.

The second EV-05 observation capability is `module1.ev05.kepler_dr25_transit_observation@1.0.0`. It applies circular-orbit geometric transit probability to a synthetic true planet and a caller-supplied per-target DR25 pipeline-completeness contour. The contour must already have been computed from the target's official window-function FITS, one-sigma-depth FITS and the DR25 pipeline detection-efficiency model; a model identifier and source-manifest SHA-256 are required. Any candidate-reliability probability must be separately sourced and does not affect the detection draw. The official contour construction interpolates the window/one-sigma-depth functions by period and transit-duration bin, estimates MES, evaluates the target-specific detection-efficiency model and multiplies detection efficiency by the window function. The one-sigma-depth FITS can contain nonfinite values in zero-window regions and must be handled explicitly. This capability does not yet download the source files or compute/interpolate the per-target contour.

## Current scientific and 3D limitations

The current formation model is reduced order: mutual-Hill merger screening is not N-body integration, and gas-giant formation, hydrodynamic disk evolution, pebble accretion, atmospheric escape, satellite formation, long-term orbital stability, calibrated chemistry and stellar atmosphere spectra remain incomplete or outside the model unless explicitly implemented and validated.

The current world bundle includes grid-backed surface and environmental fields, biome coordinates, geological chronology and several spatial/physical proxies. It is not yet a complete physically resolved 3D planet with fully modeled crust/mantle/core meshes, mineable deposit geometry, cave networks, high-resolution terrain meshes or organism-level spatial distributions. Those require additional versioned spatial data contracts and dedicated validation before claiming 3D reconstruction readiness.
