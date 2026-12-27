# Module 1 Independent World Generation and EV Reform

**Status:** revised architecture and implementation requirements
**Applies to:** Module 1, EV-02, EV-03, Module 1 → Module 3A environment handoff
**Working branch:** `feat/module1-independent-world-generation`
**Historical reference policy:** the six prior worlds are optional test/reference data only

## 1. Product objective

Module 1 is a general-purpose, seed-reproducible planetary-world generator. It must generate complete worlds from stellar-system formation outputs and scientific configuration without requiring, mapping to, or reproducing any of the six historical worlds.

The six historical worlds are retained only as optional reference datasets for regression, comparison, edge-case testing and scientific-model review. They are not canonical production targets, required fixtures for ordinary generation, or prerequisites for EV-02.

The generated world data must progressively support:
- physically coherent stellar and planetary formation provenance;
- planetary interiors, crust, mantle, geological structure and time-dependent evolution;
- spatially indexed topography, elevation, bathymetry, hydrology, atmosphere and climate;
- mineral inventories, deposits, mineable zones, caves, subsurface environments and resource locations;
- chemical inventories, solvent phases, energy gradients and prebiotic niches;
- time-indexed abiotic environmental states that downstream biology can consume;
- eventual high-resolution 3D reconstruction of the planet, its layers, resources, terrain and history.

Do not claim a capability merely because a field or proxy exists. Every output field must declare whether it is modeled, derived, assumed, a proxy, a placeholder or unavailable, with units, uncertainty/limitations and provenance.

## 2. World-generation biases requested by the product

These are controlled generation/design biases. They must not collapse all worlds into Earth-like worlds or override physical constraints and Module 0 chemistry.

### 2.1 One Earth-familiar, life-enabled world

A generation batch configured with this bias must attempt to produce at least one world whose physical and environmental conditions are recognizably close to Earth, while allowing additional and more evolved life to be created downstream.

The bias applies to a generated planetary system and world, not to a historical Earth Prime scenario. It must not load or copy a six-world fixture.

The target profile should consider, at minimum:
- a long-lived, approximately solar-type host star and temperate stellar irradiation;
- a rocky planet with near-Earth mass, radius and surface gravity;
- an orbit consistent with the host-star luminosity and the configured temperate-insolation envelope;
- a stable surface liquid-water opportunity where the live Module 0 catalog supports it;
- an atmosphere, pressure, thermal range, day length and axial tilt that can plausibly support familiar Earth-like environments;
- geological, hydrological and climatic diversity sufficient to support oceans, coasts, rivers, forests/vegetated analogues, grasslands, mountains and varied habitats where physically supported.

The generator must select/condition the target using generated star/disk/planet properties and record the selection score, target ranges, achieved values and deviations. The current reduced-order implementation uses a conditional solid-inventory prior, a provenance-recorded temperate-orbit migration-trap prior and deterministic conditional resampling of the target system up to a configured attempt limit. This is not a coupled gas-disk torque or N-body migration solution. It must not silently alter the generated orbital solution or invent water, elements, catalysts or chemical inventories. If the configured batch cannot satisfy the target, report the profile as unmet with reasons; never label a failed target as Earth-like or life-enabled.

“Life-enabled” at the Module 1 boundary means abiotic environmental eligibility only. Module 1 must continue to serialize `life_presence: NOT_ASSERTED`. It does not generate organisms or prove abiogenesis.

The Earth-familiar biosphere brief is a downstream Module 3A design constraint, not a Module 1 organism list. It should request high biodiversity comparable to or exceeding Earth's ecological breadth, familiar ecological roles (including large terrestrial apex predators and marine megafauna/cetacean analogues such as lion-like and orca-like forms), and additional novel evolutionary lineages. It must not simply copy Earth's species or assert that Earth species literally evolved on the generated planet.

### 2.2 Beautiful and terrifying present-day regions on every life-enabled world

Every world that passes Module 1's environmental-eligibility gate and is promoted as life-enabled for downstream processing must have both:
- at least one clearly identified beautiful/scenic region; and
- at least one clearly identified dangerous, intimidating or terrifying region.

This requirement applies to the final generated/current state only. It must not be retroactively imposed on earlier eons, eras or geological epochs. Historical states must be derived from their own modeled evidence and must not inherit present-day beauty/hazard labels.

The generator may deterministically resample world-state seeds, within a bounded configured attempt limit, to find a physically supported final state satisfying both region classes. The selected attempt and rejected alternatives must be recorded in provenance. Resampling never invents a feature or changes the stellar/planetary formation identity. The regions must be spatially grounded in generated data. Their descriptions and classifications must be supported by terrain, elevation, bathymetry, solvent coverage/depth, temperature, pressure, radiation, wind, geothermal/tectonic and other available environmental fields. Do not create a feature label unsupported by a source field.

Examples of scenic classifications include dramatic mountain ranges, coastlines/archipelagos, large river systems/deltas, unusual but physically supported ice/solvent landscapes, canyons and atmospheric/cloud phenomena. Examples of dangerous classifications include active volcanic/geothermal regions, extreme thermal zones, deep trenches, severe storms/wind corridors, high-radiation regions, unstable terrain and extreme pressure environments. These are examples, not guaranteed features on every planet.

The output must include a present-day spatial feature inventory with region/biome/cell references, classification, supporting metrics, severity/confidence and provenance. Region references resolve through `world_geography_grid.npz`, `biome_index_legend.json` and `grid_manifest.json`. The generated-world environmental-eligibility handoff must reject an otherwise eligible world whose required present-day region gate is unmet. A descriptive adjective alone is insufficient.

If the physical simulation cannot produce both classes for an environmentally eligible world, the run must record a failed/unmet design-bias gate rather than fabricate features or silently mark the world fully compliant. Disabling this bias for a diagnostic run does not waive the product requirement: an environmentally eligible world without a `met` region gate cannot enter the generated-world life-eligible handoff.

### 2.3 Bias isolation and reproducibility

- Bias settings are explicit, versioned and included in the configuration hash and provenance.
- Each bias has an independently derived random stream so enabling a visual/world-design bias does not perturb unrelated formation random streams. The surface-design retries change `world_design_seed` only; the planet's base seed, physical identity and unrelated random streams remain fixed.
- Record both the unbiased baseline priors and the conditioned/biased priors.
- EV-03 must distinguish the intentionally biased Earth-familiar target from the unconditioned synthetic population. Do not pool biased samples into general occurrence summaries without explicit stratification/weighting.
- Same seed, generator version, configuration and execution environment should reproduce identical outputs. Cross-version similarity is a comparison result, not an exact-reproducibility promise.

## 3. Module ownership and life boundary

Module 1 owns stellar/planetary formation inputs, abiotic planetary state, environmental eligibility, geological/physical history and spatial world artifacts.

Module 1 must not:
- generate or claim realized organisms, species, ecosystems or evolution;
- convert environmental eligibility into proof of life;
- create chemistry or catalysts absent from the live Module 0 inventory;
- require a named historical world ID or canonical host-system mapping for ordinary generation.

Module 3A owns abiogenesis decisions, organism generation, biodiversity, ecological interactions, lineage evolution, adaptation and extinction. It should consume Module 1's spatial/temporal environment and the optional Earth-familiar biosphere brief. The brief is a preference/constraint for ecological design, not permission to ignore environmental incompatibility.

## 4. Spatial and temporal data requirements

The long-term 3D objective requires more than prose summaries. World artifacts should progressively expose:
- stable planet-centered coordinate reference and grid/mesh conventions;
- spatial coordinates and cell/mesh identifiers;
- elevation and bathymetry, slope, landform and hydrological networks;
- crust/mantle/core and stratigraphic layer geometry, depth, thickness, composition, age and boundary provenance;
- mineral/resource deposit geometry, volume/grade/composition and formation history;
- cave, fracture, basin, vent and subsurface geometry when modeled;
- atmospheric/climate fields with altitude/vertical coordinates;
- temporal snapshots and events with a common age convention and explicit interpolation/coverage limits;
- artifact schemas, units, checksums, data quality and model limitations.

Do not imply that the current 96×192 surface grid or reduced-order thermal chronology already provides full 3D geology, coupled climate history, mineral resource models or physical reconstruction. These are staged capabilities with explicit EV acceptance gates.

## 5. EV reform

### EV-02 — production generation and complete world-output validation

EV-02 is the controlled production execution of the independent Module 1 pipeline. It is not a six-world reconstruction experiment and must not require canonical mappings. EV-02 is split into two acceptance gates so that successful population generation is not confused with complete, spatially reconstructable worlds.

**EV-02A — independent generation and world-design behavior**

Before EV-02A passes, bounded end-to-end acceptance tests must prove:
1. generation succeeds with no historical world fixtures or canonical mappings supplied;
2. stellar/disk/planet populations are emergent from physical parameters, configured priors and seed;
3. one configured Earth-familiar target either reaches a verified bulk-environment match (stellar/planetary envelope, spin/tilt, bulk atmosphere and stable surface water) or is explicitly reported unmet; its completeness metadata must clearly distinguish this partial match from a fully Earth-like atmosphere, climate, biome distribution or biosphere;
4. every environmentally eligible world has present-day scenic and dangerous region inventories, or a failed design-bias gate;
5. previous eons/epochs are not backfilled with present-day-only feature labels;
6. Module 1 never asserts organism presence;
7. world, history, spatial and handoff artifacts have deterministic IDs, schemas, hashes and safe relative references;
8. incomplete generation is reflected in per-system, per-planet and root manifests.

**EV-02B — spatial, geological and temporal world completeness**

Before a large production batch is described as complete or 3D-ready, every generated world must provide versioned, spatially resolvable and temporally traceable data for:
1. a stable planet-centered coordinate reference, grid/mesh identity and resolution metadata;
2. topography, elevation, slope, bathymetry and hydrological networks;
3. interior and crustal/stratigraphic layers with depth, thickness, composition, age and boundary geometry;
4. geological structures and processes, including tectonic/volcanic features where modeled;
5. mineral/resource deposits and mineable zones with location, 3D geometry, composition, quantity/grade, depth/accessibility and formation provenance; simulated excavation/mining geometry and its chronology must be stored separately from natural geology;
6. caves, fractures, basins, vents and subsurface structures where modeled;
7. atmospheric gas-species composition, partial pressures, vertical chemical profiles, cloud/aerosol state and climate fields with altitude/vertical coordinates and time coverage;
8. historical snapshots/events with a consistent time convention, uncertainty and explicit interpolation limits;
9. stable spatial references that allow the 3D renderer to reconstruct the same features from saved artifacts rather than prose descriptions.

A feature that is not modeled must be explicitly marked unavailable/not modeled; it must not be filled with fabricated geometry. In particular, the current Earth-familiar profile is only a partial bulk-environment prior: it does not yet model N2/O2/Ar/CO2/H2O atmospheric speciation, Earth-calibrated weather/climate cycles, or Earth-comparable continent/ocean/biome distribution. It must not be presented as a complete Earth analogue until those EV-02B requirements are implemented and validated. Actual lions/orcas or novel organisms are not Module 1 outputs; their analogues and ecosystem targets are passed to Module 3A. Existing 2D grids, reduced-order geological summaries or placeholder time series do not by themselves pass EV-02B.

**Production authorization:** the full EV-02 production batch remains a separate, explicitly authorized operation. Bounded acceptance fixtures and CI tests are not the production batch. Do not launch it until the applicable EV-02A and EV-02B gates have passed and the user has authorized production execution.

### EV-03 — synthetic population diagnostics

EV-03 remains a descriptive statistical layer over generated stellar/planetary populations. Preserve its existing reliability contract: explicit audit states, Pearson/Spearman correlation, sample accounting, deterministic bootstrap metadata, requested/generated/failed counts and independent artifact verification.

Extend EV-03 provenance and summaries to identify:
- unconditioned population records;
- Earth-familiar target/conditioned records;
- other explicitly biased samples;
- target achievement/failure and selection rules.

Report biased and unconditioned strata separately. EV-03 is not observational calibration and must not claim agreement with exoplanet occurrence rates. EV-04/EV-05 retain observational data ingestion and detection-bias-aware comparison responsibilities.

## 6. Canonical mapping retirement

The six-world `canonical_system_map` is not part of ordinary production generation. The default generation profile must not set `canonical_mode: true`, require six mappings, or stop before generation because a mapping is absent.

Historical six-world data may remain in isolated reference fixtures and regression tests. Remove language describing those worlds as canonical production targets or a required assembly milestone. If a legacy mapping validator remains for old artifact compatibility, it must be clearly marked optional/deprecated and must not gate the independent generator or EV-02.

## 7. Acceptance and validation

Required test groups:
- independent generation with no historical scenario inputs;
- deterministic replay of the same seed/configuration;
- emergent planet count and physical formation invariants;
- Earth-familiar target selection, target envelope, provenance and unmet-target behavior;
- Module 0 inventory immutability and no invented solvent/catalyst behavior;
- environmental eligibility versus life-presence separation;
- present-day scenic and dangerous feature classification with spatial evidence;
- no propagation of present-day features into earlier eons/epochs;
- schema validation, hashes, path safety and partial-failure status propagation;
- EV-03 stratification of biased/unbiased populations and preserved sample accounting.

Passing software tests establishes implementation behavior, not scientific calibration. Reduced-order formation, climate, geology and history limitations must remain visible in manifests and reports.

## 8. Immediate implementation sequence

1. Remove the six-world canonical mapping requirement from the default production configuration and docs.
2. Introduce explicit, versioned generation-bias settings and deterministic target selection/conditioning.
3. Add present-day scenic/hazard region evidence without asserting those features in prior epochs.
4. Extend Module 1 → Module 3A handoff with the optional biosphere-design brief while keeping life unasserted.
5. Extend EV-02 bounded acceptance coverage and EV-03 bias stratification/provenance.
6. Update schemas, module contract, root/module documentation and tests.
7. Run focused tests and CI. Do not run the full EV-02 production batch without explicit authorization.
