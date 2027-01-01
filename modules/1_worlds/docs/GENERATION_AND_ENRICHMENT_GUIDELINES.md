# Module 1 Generation and Enrichment Guidelines

## Status

**Status:** Module-specific application of the GenosX generation-module guidelines.  
**Runtime compliance:** Not yet implemented; this document defines the required target behavior.

Module 1 is the authoritative owner of generated stellar-system and abiotic planetary-world physics within its declared scope. It must register the provenance and scientific dependencies of the data it generates. It must not claim ownership of downstream biological outcomes.

Read this document together with:

- [GenosX Generation Module Guidelines](../../../docs/GENERATION_MODULE_GUIDELINES.md)
- [Scientific Dependency, Formula Registry and Progressive Enrichment Architecture](../../../docs/SCIENTIFIC_DEPENDENCY_AND_ENRICHMENT_ARCHITECTURE.md)
- [Module 1 assumptions, equations and limitations](ASSUMPTIONS.md)
- [Module 1 schema and API](MODULE1_V3_SCHEMA_AND_API.md)
- [JSON Pipeline and Module Execution Contract](../../../docs/JSON_PIPELINE_AND_MODULE_CONTRACT.md)

## 1. Module 1 scientific ownership

Module 1 owns the generation and authoritative representation of:

- stellar-system and planetary formation outputs within its implemented fidelity;
- planet mass, radius, orbit, rotation and derived gravity/escape/density quantities;
- interior, crust, surface, topography and tectonic descriptors within implemented model scope;
- atmosphere and climate properties within implemented model scope;
- hydrology, solvent inventories and spatial environmental fields;
- geochemical inventories and chemical/mineral properties only to the extent supported by registered inputs and models;
- geological events, chronology and environmental-history artifacts;
- Module 1 environmental handoffs and their provenance.

Module 1 does not own or assert abiogenesis, organism presence, animal species, ecosystems, biological evolution or civilization. Downstream modules may request environmental capabilities, but Module 1 remains authoritative for the underlying abiotic world properties it produces.

A downstream request for a property not currently generated is a capability request, not permission for the consumer to invent the property.

## 2. Existing calculations that must be brought under the SFMR

The current assumptions guide already records equations and approximations, including:

- surface gravity: g = G M / R²;
- escape velocity: v_escape = sqrt(2 G M / R);
- mean density;
- radiative-equilibrium temperature proxy;
- grey-greenhouse calibration proxy;
- atmospheric scale height and barometric pressure proxy;
- hydrostatic pressure in solvent columns;
- plate kinematics, relief, erosion and climate proxies;
- solvent phase filtering and local abundance enrichment.

These entries are existing documented science/implementation knowledge. They are **not yet evidence of an implemented SFMR**. As SFMR is built, each calculation must receive a stable registry ID/version, executable implementation reference, units, validity domain, assumptions, source/evidence status, uncertainty behavior, validation cases and dependency declarations.

Do not upgrade the scientific status of a proxy merely by registering it. Preserve the limitations already stated in ASSUMPTIONS.md and the scientific-source documentation.

## 3. Required Module 1 dependency relationships

The following are initial relationship declarations to formalize and validate. They are not a complete graph and do not imply every dependent field is currently coupled in the runtime.

| Source or input | Affected outputs/processes | Required propagation interpretation |
|---|---|---|
| Planet mass and radius | Surface gravity, escape velocity, mean density | Direct recalculation |
| Surface gravity | Atmospheric scale height and hydrostatic profiles | Recalculate under declared atmosphere assumptions |
| Surface gravity | Atmospheric escape/retention and long-term atmospheric inventory | Reevaluate or rerun the appropriate time-dependent model; not a simple multiplier |
| Surface gravity | Solvent-column pressure and pressure-dependent phase stability | Recalculate pressure and reevaluate phase constraints |
| Surface gravity | Interior pressure/loading, tectonic/geophysical processes | Model-specific reevaluation or simulation; do not assume a universal algebraic mapping |
| Stellar luminosity and orbital distance | Irradiation and radiative-equilibrium temperature | Direct calculation within the declared radiative model |
| Albedo, atmospheric composition and pressure | Climate/radiative state | Recompute using the registered climate model and its validity limits |
| Elemental inventory and mineral/lithology model | Mineral phases, spatial concentrations and chemical availability | Geochemical model; missing elements must not be invented |
| Topography and gravity | Hydrologic flow, basin geometry and fluid pressure | Recompute affected spatial fields and constraints |
| Climate, hydrology and geochemistry | Weathering, transport and chemical gradients | Potential coupled/time-dependent model; solver required when feedback is active |

This table is a starting scientific dependency inventory. Every relationship must be refined into machine-readable graph declarations with conditions, scope, formula/model ID, propagation action and validation evidence.

## 4. Example: mineral concentration requested after initial generation

If a later module requests a mineral concentration at a location and geological time:

1. Resolve the requested geochemistry capability against the world's artifact registry.
2. Check whether the required elemental inventory, lithology, crustal structure, geological history, spatial support and time coverage exist.
3. If adequate source data and a registered model exist, run the geochemistry enrichment provider.
4. If only a lower-resolution product exists, report the resolution mismatch and do not pretend it meets the request.
5. If necessary inputs are absent, return insufficient_source_data or review_required.
6. Register the new concentration field as a versioned artifact with units, spatial/temporal scope, uncertainty, model version, source artifacts, seed/configuration and checksums.
7. Register graph nodes and edges during the calculation.
8. Return the requested value or field through a stable capability contract.

A concentration value must not be generated from a generic planetary average unless the consumer explicitly accepts that scope and the result is labelled accordingly. A local deposit, trace concentration, dissolved concentration and biologically available concentration are different scientific quantities.

## 5. Gravity-change impact analysis

A gravity change must be represented by a typed change request. The request must identify why gravity changes:

- planet mass/radius scenario change;
- source-data correction;
- formula/model correction;
- hypothetical experiment.

If mass or radius changes, gravity is a derived output and must be recalculated from the changed source inputs. The graph then identifies direct and transitive dependents.

Atmospheric pressure must not be changed by a universal scale factor. For a fixed atmospheric column, hydrostatic pressure responds to gravity; if atmospheric mass is free to evolve, escape, outgassing, condensation and equilibrium models must also be considered. Climate, hydrology, geology and other systems are recalculated or re-simulated only through their registered model relationships.

The impact plan must distinguish direct recalculation, constraint reevaluation, coupled solve, simulation rerun, stale marking and scientific review. The prior world revision remains intact.

## 6. Module 1 generation-time registration requirements

Every materially changed Module 1 generation procedure must be prepared to:

- declare input and output datum/artifact identities;
- identify its scientific formula/model and version;
- declare assumptions, priors and validity domain;
- record units, coordinate/time conventions and resolution;
- declare typed dependency relationships;
- record the actual dependencies used during a particular run;
- attach deterministic seed/substream and code/configuration provenance;
- register output artifact hashes and validation results;
- declare downstream invalidation and propagation behavior.

The target architecture is generation-time graph construction. A later post-hoc scan of world_state.json is not an acceptable substitute for recording actual model execution lineage.

## 7. Artifact enrichment and historical worlds

Module 1 world identity is separate from world revision. A new geochemical layer or higher-resolution spatial field may create a new artifact/world revision without changing the original planet's identity.

Historical six-world outputs must remain immutable references. They may be assessed for:

- original data already present;
- reconstruction from retained original source data;
- derivation from existing data under documented assumptions;
- approximation with explicit quality labels;
- regeneration requiring authorization;
- unavailable properties.

Do not rewrite historical outputs to make them appear as if the current Module 1 code generated them. Do not claim a historical world can be enriched until its required source data and compatibility have been checked.

## 8. Module 1 acceptance tests for this architecture

The first bounded proof should use a newly generated test world and demonstrate:

1. mass and radius are registered as source artifacts;
2. gravity is calculated by a registered model and its lineage is recorded;
3. atmospheric scale height and hydrostatic pressure declare and record their gravity dependencies;
4. a typed mass-change request produces a dry-run impact graph;
5. direct calculations are distinguished from atmospheric/escape/climate simulations;
6. missing dependencies and unsupported relationships fail explicitly;
7. unaffected artifacts are reused without modification;
8. affected artifacts receive new revisions and complete provenance;
9. old artifacts remain accessible and unchanged;
10. repeating the same request produces reproducible results within documented numerical tolerances;
11. formula-version changes trigger their own impact analysis;
12. historical six-world compatibility is assessed without overwriting the reference data.

Do not run a full EV-02 production batch as part of this proof. Use a bounded fixture and the strict live Module 0 snapshot required by Module 1.

## 9. Current implementation boundary

The current repository documents several equations, proxies, subsystem inputs/outputs, schema contracts, manifests and provenance fields. The current generation pipeline has deterministic seeds and validates several cross-file contracts.

However, the shared SDDG, SFMR, SAR, SCPE, solver orchestration described in the architecture specification, and PEE are not yet implemented as a unified runtime system. The existing JSON pipeline's ordered module execution is not a substitute for scientific data-dependency tracking or enrichment.

Until code, schemas, tests and runtime evidence demonstrate otherwise, describe these capabilities as planned architecture, not implemented Module 1 functionality.
