# GenosX JSON Pipeline and Module Execution Contract

## Purpose

GenosX has one top-level execution function. It accepts a JSON settings document, bootstraps the immutable Module 0 registry, resolves the requested module sequence, passes a shared execution context between modules, validates each result, and writes a top-level manifest.

The public Python entry point is `genosx.run_pipeline(settings, config_path=...)`. The command-line entry point is:

```bash
genosx generate --config fixtures/generation/default.json
```

The settings file is the run's declarative input. It selects the seed, number of generated systems, output root, Module 1 world template, requested modules, and registered module adapters. Paths in the example config are resolved relative to the repository root when the config lives under `fixtures/generation/`.

## Execution order and responsibility

1. **Module 0 (mandatory bootstrap):** load 0A–0F from live data, validate schemas and cross-references, and expose one immutable `Module0Snapshot`. Any fallback, quarantine, missing data or cross-reference warning is a hard failure in production mode.
2. **Module 1 (planetary systems):** generate the requested number of stellar systems from the master seed and formation settings; produce star/disk/planet populations; pass every generated planet through the existing strict world-generation engine; and write a thermal/impact planetary-history sidecar.
3. **Module 2 and later:** execute registered adapters in numeric module order, including suffixed IDs such as 3a and 3b. An adapter receives the shared context and returns a JSON-serializable result. A requested module without an adapter fails explicitly; it is never silently skipped.

Module 0 is bootstrapped once at the top level. Module 1 currently validates/loads its own snapshot for its public standalone API; the top-level context also retains the same immutable snapshot for downstream adapters.

## JSON settings

The default example is `fixtures/generation/default.json`. Its principal fields are:

| Field | Meaning |
|---|---|
| `seed` | Master seed for deterministic substream derivation. |
| `systems` | Number of stellar systems to synthesize. |
| `world_template` | Existing validated Module 1 planet configuration; chemistry inventory and world-level settings are inherited from it. |
| `module0_data_dir` | Live Module 0 data root. |
| `output_dir` | Root for generated outputs. |
| `modules` | Module IDs to execute after Module 0, in dependency order. |
| `formation` | Stellar, disk, planet-population and generation-limit priors. |
| `module_executors` | Map from later module ID to Python callable path, written as `package.module:function`. |

The formation settings include stellar mass and age ranges, disk-to-star mass ratio, solid fraction, metallicity distribution, planet-count bounds, orbital bounds and a migration dispersion. Values are configuration priors, not measured facts unless separately sourced in Module 0 and the scientific-prior documentation.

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

Randomness is derived from the master seed and stable system/planet/subsystem identifiers. Generation order must not change a system's random stream. Manifests must include the configuration hash, Module 0 schema versions, model identifiers, and relevant source-prior provenance. Output bundles should include checksums and validation results before being treated as downstream inputs.

## Current scientific fidelity and limitations

The current Module 1 system generator is a **reduced-order statistical formation model**. It samples stellar and disk properties, distributes a disk-limited solid mass among embryos, applies stochastic orbital migration, and screens adjacent embryos for mergers using mutual-Hill spacing. It is not a direct N-body simulation, hydrodynamic disk solver, or calibrated planet-formation code.

The planetary-history sidecar integrates a lumped thermal heat budget and samples atmosphere-coupled impacts using the Earth-normalized Module 0 impact priors and a configured population multiplier. Geological boundaries are heuristic candidates derived from modeled state/event evidence. The current climate, hydrology, tectonics, volatile cycling and geochemistry fields in the world bundle are not yet fully coupled as time-dependent solvers across the entire planetary age. Therefore, a 5-billion-year history currently means a reduced-order thermal/impact chronology, not a complete coupled simulation of every planetary process for five billion years.

The existing world generator still builds its present-day spatial environment and legacy geologic hierarchy. The new history sidecar is an integrated additional output, not yet a replacement for every legacy timescale consumer. The next Module 1 engineering gate is to couple thermal, impacts, volatile/atmosphere, tectonic, climate, hydrology and geochemical state through one event-aware adaptive integration loop, then derive the canonical geological hierarchy from that coupled history.

## Failure behavior

The orchestrator fails closed for invalid JSON, missing Module 0 data, non-live registry snapshots, invalid system/planet settings, missing module adapters, adapter exceptions, non-JSON results and invalid module outputs. A failed stage must not be reported as a completed pipeline. The final pipeline manifest is written only after all selected modules return successfully.
