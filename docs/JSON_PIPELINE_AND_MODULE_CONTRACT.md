# GenosX JSON Pipeline and Module Execution Contract

## Purpose

GenosX has one top-level execution function. It accepts a JSON settings document, bootstraps the immutable Module 0 registry, resolves the requested module sequence, passes a shared execution context between modules, validates each result, and writes a top-level manifest.

The public Python entry point is `genosx.run_pipeline(settings, config_path=...)`. The command-line entry point is:

```bash
genosx generate --config fixtures/generation/default.json
```

The settings file is the run's declarative input. It selects the seed, number of stellar systems, output root, Module 1 formation priors, requested modules, and registered module adapters. Population generation does not accept a world template. Named scenario fixtures are run explicitly through the standalone Module 1 world-generation API and are not used as defaults for generated planets. Paths in the example config are resolved relative to the repository root when the config lives under `fixtures/generation/`.

## Execution order and responsibility

1. **Module 0 (mandatory bootstrap):** load 0A–0F from live data, validate schemas and cross-references, and expose one immutable `Module0Snapshot`. Any fallback, quarantine, missing data or cross-reference warning is a hard failure in production mode.
2. **Module 1 (planetary systems):** generate the requested number of stellar systems from the master seed and formation settings; generate each star's disk initial conditions; evolve disk-limited embryo growth; apply reduced-order migration and mutual-Hill merger screening; build a fresh planet configuration without inheriting a scenario; run the existing world generator; and write a thermal/impact planetary-history sidecar.
3. **Module 2 and later:** execute registered adapters in numeric module order, including suffixed IDs such as 3a and 3b. An adapter receives the shared context and returns a JSON-serializable result. A requested module without an adapter fails explicitly; it is never silently skipped.

Module 0 is bootstrapped once at the top level. Module 1 currently validates/loads its own snapshot for its public standalone API; the top-level context also retains the same immutable snapshot for downstream adapters.

## JSON settings

The default example is `fixtures/generation/default.json`.

| Field | Meaning |
|---|---|
| `seed` | Master seed for deterministic substream derivation. |
| `systems` | Number of stellar systems to synthesize. |
| `module0_data_dir` | Live Module 0 data root. |
| `output_dir` | Root for generated outputs. |
| `modules` | Module IDs to execute after Module 0, in dependency order. |
| `formation.star` | Stellar mass and age priors plus the main-sequence mass-luminosity exponent. |
| `formation.disk` | Disk-to-star mass ratio, dust-to-gas ratio, metallicity, characteristic radius, disk lifetime, inner edge and surface-density profile. |
| `formation.disk.radial_resolution_log` | Numerical annulus resolution. It controls discretization, not the number of planets. |
| `formation.disk.minimum_embryo_mass_earth` | Numerical embryo-retention threshold, not a final planet-count target. |
| `formation.disk.max_embryos` | Safety cap on numerical embryos; reaching it is recorded as a resolution limitation, not a physical population bound. |
| `formation.population.migration_log_sigma` | Dispersion of the reduced-order orbital migration draw. |
| `module_executors` | Map from later module ID to Python callable path, written as `package.module:function`. |

The former `population.planets_min` and `population.planets_max` settings are rejected. They imposed a count before formation and are not scientifically defensible as general population controls.

## Planet population formation contract

The population model identifier is `reduced_order_disk_growth_v2`. Its dependency chain is:

1. Sample stellar mass, age and metallicity using seeded, documented population priors.
2. Derive a main-sequence luminosity proxy from stellar mass.
3. Sample disk-to-star mass ratio, disk characteristic radius and disk lifetime. The disk lifetime prior is weakly mass-dependent; the disk radius prior scales with stellar mass.
4. Derive the disk solid inventory from disk mass, the configured dust-to-gas ratio and stellar metallicity.
5. Derive an irradiation/snow-line proxy from stellar luminosity.
6. Discretize the disk's surface-density profile into logarithmic annuli. Annuli are numerical resolution elements, not predeclared planets.
7. Estimate local solid surface density and a reduced-order growth timescale. An annulus contributes an embryo only when its locally available and grown solid mass exceeds the configured numerical threshold.
8. Apply seeded migration perturbations and adjacent mutual-Hill merger screening. The number of surviving bodies is the result, including a possible zero-planet system.

Stellar gravity enters through the stellar mass in orbital dynamics, mutual-Hill spacing, orbital/growth timescales and the stellar-mass-dependent disk priors. It is not converted into a direct linear planet-count formula. Disk mass, solid inventory, metallicity, radial structure and lifetime are major controls, with stochastic outcomes from the seed.

The model does **not** currently solve hydrodynamic disk evolution, pebble drift, runaway gas accretion, direct N-body scattering/ejection, satellite formation, atmospheric escape or long-term stability. Its mass-radius, atmosphere and interior values remain provisional proxies. The output records these limitations. Population-level results must be calibrated against observed exoplanet distributions before being interpreted as predictive occurrence rates.

## Generated planet configuration and chemistry provenance

Population mode uses `planet_config_builder.py`; its generated configuration contract is defined in `modules/1_worlds/schemas/generated_planet_config.schema.json`. It does not read or copy `earth_prime.json` or any other scenario file. Stellar and orbital fields come from the generated system. Spin, albedo, atmosphere parameters and other unsolved fields are drawn from explicit assumptions or broad priors and recorded in each planet's `provenance.properties`.

Module 0A's `cosmic_abundance` field is a normalized catalog reference, not a calibrated stellar abundance table or a protoplanetary condensation model. The current builder uses it only to construct a relative elemental/volatile inventory proxy, modulated by metallicity and an irradiation/snow-line retention proxy. This is explicitly labelled as an assumption in the output. It must not be interpreted as measured bulk composition, stoichiometric condensation chemistry or a chemically self-consistent atmosphere. A future chemistry/condensation model must replace this proxy before scientific composition claims are made.

The six files under `fixtures/scenarios/six_worlds/` remain explicit named scenarios and regression fixtures. They are not population templates. Run them directly as scenario configs; do not pass them to population generation.

## Module adapter contract

A later module is exposed to the orchestrator through a callable configured in `module_executors`. The callable signature is:

```python
def run(context: dict) -> dict:
    ...
```

The shared context contains:

- `settings`: validated top-level settings;
- `config_path`, `repository_root`, `output_root`;
- `module0`: immutable Module 0 snapshot;
- `module0_data_dir`;
- `root_seed`;
- `module_results`: results from all earlier executed modules.

Each adapter must declare and document its input contract, output schema/version, required upstream modules, deterministic seed derivation, output location, validation function and provenance fields. It must not mutate Module 0 snapshots or overwrite upstream artifacts. Module outputs should be stored under `outputs/<run>/<module-id>/`, with stable IDs and machine-readable manifests. The adapter result returned to the orchestrator must be JSON serializable.

A module's adapter should validate its upstream inputs before computation and validate its own output before returning. Missing required dependencies, invalid schema versions, failed checksums or unsupported data versions must stop the pipeline.

## Output layout

```text
outputs/
  module1/
    generation_manifest.json
    system_0001/
      system.json
      system_0001_planet_01/
        world_state.json
        module1_manifest.json
        planetary_evolution.json
        ...
  pipeline_manifest.json
```

Each planet directory contains the existing Module 1 world bundle plus `planetary_evolution.json`, which contains the reduced-order thermal states, sampled impact events and candidate geological boundaries. In this sidecar, serialized `age_myr` values are lookback ages in Myr before present: larger values are older, and time-series/event collections are ordered oldest-to-youngest (descending). The thermal solver integrates forward from formation internally; its elapsed coordinate is preserved as `elapsed_myr_since_formation`, while `age_myr` is converted at serialization using `planet_age_myr - elapsed_myr_since_formation`. The root `planet_age_myr` is the planet's total modeled age, not an event timestamp. The system file records the stellar/disk/planet population and formation-screen events. The top-level manifest records the master seed, settings hash, Module 0 schema versions and executed modules.

## Reproducibility

Randomness is derived from the master seed and stable system/planet/subsystem identifiers. Generation order must not change a system's random stream. Manifests include the configuration hash, Module 0 schema versions, model identifiers, and relevant source-prior provenance. Output bundles should include checksums and validation results before being treated as downstream inputs.

## Current scientific fidelity and limitations

The current Module 1 system generator is a **reduced-order statistical formation model**. It samples stellar and disk properties, distributes disk-limited solids across radial annuli, estimates embryo growth using local solid surface density and disk lifetime, applies stochastic orbital migration, and screens adjacent embryos for mergers using mutual-Hill spacing. Planet count emerges from those steps; it is not sampled from a fixed integer range. This is not a direct N-body simulation, hydrodynamic disk solver, or calibrated planet-formation code.

The planetary-history sidecar integrates a lumped thermal heat budget and samples atmosphere-coupled impacts using the Earth-normalized Module 0 impact priors and a configured population multiplier. Geological boundaries are heuristic candidates derived from modeled state/event evidence. The current climate, hydrology, tectonics, volatile cycling and geochemistry fields in the world bundle are not yet fully coupled as time-dependent solvers across the entire planetary age. Therefore, a 5-billion-year history currently means a reduced-order thermal/impact chronology, not a complete coupled simulation of every planetary process for five billion years.

The existing world generator still builds its present-day spatial environment and legacy geologic hierarchy. The new history sidecar is an integrated additional output, not yet a replacement for every legacy timescale consumer. The next Module 1 engineering gate is to couple thermal, impacts, volatile/atmosphere, tectonic, climate, hydrology and geochemical state through one event-aware adaptive integration loop, then derive the canonical geological hierarchy from that coupled history.

## Failure behavior

The orchestrator fails closed for invalid JSON, missing Module 0 data, non-live registry snapshots, invalid system/planet settings, missing module adapters, adapter exceptions, non-JSON results and invalid module outputs. Population generation also rejects the legacy fixed planet-count bounds and any `world_template` setting. A failed stage must not be reported as a completed pipeline. The final pipeline manifest is written only after all selected modules return successfully.


## Initial game-world budget and progressive discovery

For the first game phase, the six designated life-enabled systems are the only systems that require full planetary-world generation. The initial universe may additionally contain a lightweight sky catalogue. The current provisional sizing target is 24 visible systems per canonical world's sky field, giving 144 catalogue entries for six canonical systems (six full plus 138 lightweight). The calculator exposes this as a configurable presentation target, not a scientific occurrence estimate.

Unrelated sky catalogue stars do not contribute to an individual planet's impact flux. Each canonical world's impact history is derived from its host-system architecture and dynamical impactor reservoirs. Additional local companions or shared reservoirs must be represented as explicit physical components, not as arbitrary background stars.

A newly observed system is generated progressively: first its star and compact system summary, then orbital/planet properties, and only when required the full planetary environment. If evidence and game rules promote a discovered planet to life-enabled status, it is generated from scratch with its own seed, provenance and complete Module 1 artifacts.

For downstream modules, pass a separate compact canonical-life-world handoff containing identifiers, viability information, schema/provenance and artifact references. Do not duplicate large spatial grids, climate arrays or planetary-history payloads into that handoff; keep them in canonical storage and provide resolvable references.

The EV-02 formation audit writes per-annulus embryo growth and unaccreted-solid records, explicit unresolved material when a numerical embryo cap truncates annulus processing, and a system-level solid/merger mass budget. A resolution-capped system must be marked incomplete and must not be represented as fully conserved/resolved.


## Module 1 history archive versus downstream handoff

Every full canonical planet generation writes two distinct artifacts:

- `planetary_evolution.json`: complete, chronological history and research archive. Retain all available state samples, impact events, geological transition evidence, event IDs, assumptions, uncertainties and provenance. Later in-world intelligent civilizations/NPCs may query this archive to reconstruct and investigate their world's history.
- `module1_environment_handoff.json`: compact Module 1 consumer contract for the next life/chemistry/evolution module. It includes ordered geological epochs, environment-regime summaries, relevant transition drivers, impact summaries/references, planet fundamentals and provenance. It references the archive and does not embed the full state/event arrays.

The next module must consume the compact environment handoff by default and selectively query the full history archive when it needs detailed evidence. Large spatial grids, climate fields and raw history arrays remain in canonical storage and are passed by validated reference; they are not recopied into a general prompt or one giant JSON handoff.

The downstream handoff must not contain invented life, abiogenesis, organism, lineage, ability or passive-ability outcomes. It supplies environmental history and temporal constraints. Downstream modules determine whether abiogenesis occurs, when life emerges, how organisms adapt and how abilities evolve across successive epochs.

The current implementation is only a starter contract. Thermal/impact chronology exists, but climate, hydrology, volatile cycling, atmosphere evolution, tectonics and geochemistry are not yet coupled across the full timeline. Several current environmental state fields are constant proxies/placeholders. These fields must carry explicit status/quality labels; the contract must not be interpreted as a validated life-evolution simulation input until those coupled environmental solvers are completed and tested.


## Scientific dependency tracking and progressive enrichment boundary

The current JSON pipeline provides ordered module execution, shared context, explicit adapter contracts, schema validation, deterministic seed handling and output provenance. These mechanisms do **not** constitute the target Scientific Data Dependency Graph (SDDG), Scientific Formula and Model Registry (SFMR), Scientific Artifact Registry (SAR), Scientific Change Propagation Engine (SCPE), coupled solver framework or Progressive Enrichment Engine (PEE).

The target cross-module architecture is specified in [Scientific Dependency, Formula Registry and Progressive Enrichment Architecture](SCIENTIFIC_DEPENDENCY_AND_ENRICHMENT_ARCHITECTURE.md), and its required module practices are defined in [Generation Module Guidelines](GENERATION_MODULE_GUIDELINES.md).

Until implementation is demonstrated by code, machine-readable contracts, runtime artifact lineage, impact-analysis tests and enrichment tests, modules must not claim automatic scientific dependency propagation or progressive enrichment. Existing module adapters continue to use the contracts documented above; this architecture specification does not silently change current runtime behavior.

## Registered capability adapter contract

The shared registry is the canonical discovery and dispatch path for capabilities declared in module-owned contracts. Every registered implementation uses the common adapter signature:

```python
def execute(*, inputs: dict, context: dict) -> dict:
    ...
```

The adapter receives its declared input-port object plus orchestrator context and returns an object keyed by declared output-port names. The shared executor resolves the exact registered version, validates required and unknown ports and JSON-Schema-backed payloads, imports the implementation only at explicit execution time, invokes it, enforces JSON-safe schema-backed outputs and validates the output contract. Domain-contract ports are validated by the owning module and are not coerced into generic JSON.

Module 0 live-snapshot bootstrap and Module 1 production generation now use this dispatch path. The existing module_executors context-callable hook remains a compatibility bridge for modules not yet migrated; new capabilities must be registered and use the common adapter signature. The executor does not discover arbitrary Python functions or import unregistered code.

EV-02 is registered and has an adapter, but execution remains gated on an independent Claude production-readiness review. Do not run EV-02 until that review explicitly confirms readiness.


## PEE orchestration and artifact receipts

The Module 1 registered generation capability is invoked through the initial Progressive Enrichment Engine. PEE resolves the capability version, validates the declared inputs, checks that required dependency results are supplied, invokes the registered adapter, validates its declared output and returns a provenance receipt. The root pipeline manifest records the receipt and content hash.

The current registrar is in-memory and is explicitly marked `in_memory_adapter_not_production_sar`. It is a temporary adapter boundary; it does not provide persistent artifact lookup, immutable revisions, lineage queries or cross-run deduplication. Those belong to SAR.

EV-02 is guarded by an explicit Claude production-readiness approval tied to the exact reviewed commit SHA. Planning can show that the capability is blocked; neither PEE nor the low-level executor can execute it without a valid matching approval.
