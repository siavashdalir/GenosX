# Planetary Evolution Master Plan

## Mission

Build a physically informed, stochastic, reproducible solar-system and planet evolution engine whose outputs contain enough causal environmental history for later chemistry, abiogenesis, organism, ability, ecology and extinction simulations.

## 15 engineering domains

1. Planetary physics — stellar properties, orbital mechanics, mass/radius/density, gravity, escape, rotation, tides, magnetic evolution.
2. Geography — evolving crust, topography, basins, impact structures, continents/ocean analogues and spatial grids.
3. Climate — radiative balance, atmosphere, greenhouse/anti-greenhouse, circulation proxies, seasons, weather envelopes and climate transitions.
4. Hydrology/volatile cycling — condensation, reservoirs, phase stability, precipitation/transport proxies, ocean/ice/subsurface cycles.
5. Geochemistry — elemental inventories, differentiation, redox, mineral/catalyst availability, weathering and chemical energy gradients.
6. Module 0 integration — strict immutable snapshot, registry-driven chemistry/material rules, empirical prior catalog and provenance.
7. Abiotic-to-biotic gate — explicit evidence/threshold state machine; environmental suitability is not equivalent to life existing.
8. Habitat/pocket generation — cell-backed, spatially unique, temporally persistent niches with chemistry, energy, stability and connectivity.
9. Geological history — causal Eon/Era/Period boundaries derived from planetary events and state transitions, not arbitrary random labels.
10. Perturbations and impacts — stochastic impact populations, atmospheric entry/airburst/surface coupling, volcanism, tectonics, stellar activity, orbital/tidal forcing.
11. Output completeness — time slices, fields, spatial arrays, event ledgers, uncertainty and consumer-ready contracts.
12. Provenance/reproducibility — deterministic random streams, hashes, scientific source metadata, assumptions and run manifests.
13. Testing/calibration — unit, property, integration, ensemble-statistical and observational calibration tests.
14. Architecture/performance — modular solvers, adaptive time stepping, vectorized grids, optional fidelity tiers and stable APIs.
15. Downstream compatibility — explicit versioned adapters and integration tests for Modules 2, 3A and later consumers.

## Implemented Module 1 scope

The current branch includes a deterministic reduced-order system-population path:

- Stellar mass, luminosity and age are sampled from configurable priors.
- Disk mass, metallicity, characteristic radius and lifetime are sampled from configurable priors; disk solid inventory depends on disk mass, dust-to-gas ratio and metallicity.
- The disk is discretized into logarithmic radial annuli. Annuli are numerical resolution elements, not preselected planets.
- Local solid surface density and disk lifetime determine reduced-order embryo growth. Embryos below a configured numerical threshold are not retained.
- Seeded migration perturbations and mutual-Hill merger screening produce the surviving planetary population. Zero-planet systems are allowed; there is no fixed 3–8 planet count.
- Population-mode planet configs are built independently; no Earth Prime or other scenario file is copied into generated worlds.
- Unsolved spin, atmosphere, albedo and interior properties carry explicit assumption/provenance labels.
- Module 0 cosmic-abundance values currently supply only a relative elemental/volatile inventory proxy, not a calibrated stellar composition or condensation model.
- Each surviving planet is passed through the existing strict Module 1 world generator and receives a thermal/impact planetary-history sidecar.

The top-level API is \`module1_world_engine.generate_systems(settings, output_root, module0_data_dir=...)\`. The repository-wide JSON entry point is \`genosx.run_pipeline(settings, config_path=...)\`, with CLI \`genosx generate --config fixtures/generation/default.json\`. The full-world path is fail-closed: the settings must include a signed production_approval for the exact commit and a matching expected_commit_sha; the trusted public key is provisioned outside the checkout. The ordinary example config has no such approval and therefore cannot run production generation. Outputs and SAR state resolve outside the source checkout by default.

This is a reduced-order population model, not a complete planetary formation simulator. It does not yet solve hydrodynamic disk evolution, pebble drift, runaway gas accretion, direct N-body scattering/ejection, satellite formation or atmospheric escape. The current spatial world bundle is still generated from present-day configuration, and the history sidecar does not yet drive every climate, hydrology, tectonic, atmosphere, volatile and geochemical field through time. These limits must be preserved in user-facing scientific claims.

## Planetary/system timeline

The engine must model stages rather than assign a generic age:

- stellar core formation and disk evolution;
- dust/pebble/planetesimal growth;
- embryo growth and giant impacts;
- disk gas dispersal and migration;
- final orbital clearing/stability;
- magma ocean, differentiation, core/mantle/crust formation;
- volatile delivery, outgassing, atmospheric escape and condensation;
- interior cooling, radiogenic/tidal heating, tectonic regime evolution;
- impact flux decay and later stochastic impacts;
- long-term climate, surface and chemical evolution;
- possible abiogenesis windows and later biosphere feedback only when enabled by downstream evidence.

## Geological hierarchy

Eons, eras and periods must be derived from sustained, significant changes in a time-ordered causal state/event record, not from a fixed Earth-like count template or randomly assigned perturbation labels. Candidate boundary evidence includes crust formation/recycling regime, atmosphere/ocean transitions, redox/oxygenation transitions, major glaciations/greenhouse states, supercontinent assembly/breakup, large igneous provinces, impact crises, magnetic-field transitions and volatile loss/delivery. Boundary rank should depend on magnitude, duration, spatial reach, persistence and cross-system coupling. Module 1 must never imply that organisms or a biosphere were realized; Module 3A owns biology.

**Current output distinction:** the v3 world_geologic_timescale.csv and biome_period_timeseries.csv are a single present-day abiotic EON/ERA/PERIOD envelope, explicitly marked non-causal. Their perturbation-event/effect tables are empty; the former mandatory slot chronology and random assignment of Module 0 perturbations to boundaries have been removed. The separate planetary_evolution.json archive carries the current age-before-present thermal/impact state sequence and evidence-derived geological boundary candidates. It does not yet provide fully coupled time-dependent climate, pressure, hydrology, volatile, tectonic or geochemical state, so it is not yet a complete geological/environmental chronology for life evolution. Do not treat the compatibility envelope as historical simulation.

## Impact model

Use a size-frequency distribution and a time-varying impactor flux, conditioned on system architecture and dynamical depletion. For each sampled event calculate mass, velocity, angle, composition, strength/porosity, impact location and atmospheric entry. Atmosphere affects ablation, deceleration, fragmentation and airburst probability; surface effects depend on residual energy, target geology and ocean/land context. Generate ejecta, melt, crater, seismic, thermal, atmospheric dust/aerosol/volatile injection, tsunami (if applicable), climate forcing and local/global ecological pressure proxies. All event-rate priors are distributions with source population and uncertainty, never a universal recurrence timer.

## Fidelity strategy

- Tier 0: fast statistically grounded generation for many systems.
- Tier 1: coupled time-evolving planetary histories with adaptive event/time steps.
- Tier 2: selected high-value planets receive higher-resolution grids and detailed regional history.

Use the same physical contracts across tiers; record the fidelity tier and approximations.

## Remaining integration gates

- Replace the current simplified annulus growth prescription with a calibrated planetesimal/pebble accretion model and propagate uncertainties.
- Couple star/disk evolution, accretion, migration and collision dynamics to explicit conservation and orbital stability checks.
- Replace mutual-Hill merger screening with validated dynamical integration for the higher fidelity tier.
- Add runaway gas accretion, satellite formation, atmospheric escape and composition-dependent condensation/chemistry models.
- Couple thermal state, atmosphere/volatile inventory, magnetic field, tectonics, climate, hydrology, surface evolution and geochemistry through an event-aware adaptive solver.
- Extend planetary_evolution.json from its present thermal/impact evidence into coupled, time-dependent climate, pressure, hydrology, volatile cycling, tectonics, magnetic, surface and geochemical states. Derive canonical environmental epochs and spatial history from that validated causal state/event record; the present-day v3 envelope is only a compatibility snapshot.
- Calibrate system population, impacts, thermal evolution and geological transition detection against observational ensembles with uncertainty propagation.
- Connect registered Module 2+ adapters to the JSON pipeline and verify each module's input/output contract end-to-end.

## Acceptance gates

- A single command generates N systems from Module 0 and seed.
- Planet counts emerge from stellar/disk initial conditions and formation processes; fixed planet-count ranges are not accepted in population mode.
- Same inputs produce byte-stable deterministic results where formats allow.
- Ensemble outputs reproduce calibration ranges within uncertainty.
- Planet configurations contain no implicit scenario-template inheritance and expose property-level provenance.
- Impact rates depend on star/system age, architecture, population, target cross-section and atmosphere.
- Geological boundaries are traceable to event/state evidence.
- Environmental time series expose resources, energy gradients, stressors, refugia and connectivity to Module 2.
- No unsupported claims of scientific accuracy or unverified downstream compatibility.


## Bounded canonical worlds and progressive universe generation

The initial game does not run full world generation for a galaxy-scale ensemble. The six designated life-enabled systems are canonical and receive full Module 1 world generation. A separate lightweight sky catalogue represents additional observable systems using stellar properties, compact planetary summaries and deterministic identifiers. These records do not contain spatial grids, climate histories, geochemistry or biosphere artifacts.

The sizing utility `module1_world_engine.ensemble_sizing` distinguishes canonical life-enabled systems, target-system impact context and sky-presentation population. Its default planning target for six canonical systems is 144 total catalogue entries: six canonical systems plus 138 lightweight sky entries, using a configurable target of 24 visible systems per independent sky field. The calculator does not add unrelated systems to satisfy impact modelling; impactor reservoirs and dynamical components are local to each canonical system and are covered in that system's own physical model. This is a provisional game-presentation default, not a scientific requirement or estimate of galactic abundance. The impact-context input is a coverage/validation flag for the canonical systems, not a multiplicative count of additional catalog entries. Impact histories are conditioned on each target system's own leftover planetesimals, comets, companion bodies and dynamical history, not unrelated background stars.

The lightweight catalogue (`sky_catalogue`) does not call the full world generator. Full world generation is deferred until an NPC or player observation, survey, landing or other game event requests additional detail. Newly discovered life-enabled worlds are promoted to canonical full-world generation through a versioned request and provenance record.

The downstream life-enabled handoff (`life_enabled_handoff`) is a compact index containing only selected canonical systems, planet identifiers, viability metadata and paths/references to their full world and planetary-history artifacts. Large spatial and climate artifacts remain in their canonical storage location and are referenced, not duplicated into the handoff.

## Ensemble validation work packages

The authoritative EV-01 through EV-07 scope, inputs, acceptance evidence, exit conditions and verified implementation status are maintained in [Module 1 EV remediation and EV-03 specification](../modules/1_worlds/docs/EV_REMEDIATION_AND_EV03_SPEC.md). The sequence is:

1. **EV-01 — Catalogue sizing and lightweight sky output.** Keep the six requested full-world candidates separate from the 138 lightweight sky entries under the current 24-per-field presentation assumption. Lightweight entries do not create full planetary worlds. A renderer/FOV/limiting-magnitude density test remains required; 144 is a product planning target, not an astrophysical occurrence estimate.
2. **EV-02 — Formation conservation, ancestry audit and execution gate.** Independently reconcile disk inventory, embryos, migration, merger ancestry, surviving planets and unresolved/capped material. Full-world production remains blocked pending fresh exact-SHA independent approval, external trust-root/runtime provisioning and the owner's separate authorization.
3. **EV-03 — Synthetic population diagnostics.** Reproducibly summarize the unselected synthetic population, including zero-planet systems, multiplicity, planet properties, audit states, stratified diagnostics and hashed artifacts. The current diagnostics ceiling is 50 systems; these outputs are not observational calibration.
4. **EV-04 — Observational source acquisition and provenance.** Acquire and hash-preserve original survey sources, with explicit sample denominators, missing targets, signed fluxes, limits, uncertainties and units. The first ingestion target is CDS/VizieR J/ApJ/828/46 (Ansdell et al. 2016).
5. **EV-05 — Observation operators and selection functions.** Forward-model survey measurements, sensitivities, target selection, nondetections and upper limits. ALMA disk-survey selection and Kepler transit completeness/reliability are distinct observation operators.
6. **EV-06 — Scientific parameter calibration and uncertainty.** Fit versioned likelihoods to compatible multi-survey data, quantify identifiability/systematics and preserve independent survey/region holdouts.
7. **EV-07 — Blind validation and release certification.** Test blind predictions, physical formation-mesh convergence, N-body/hydrodynamic benchmarks, model sensitivity and independent release approval.

The EV workstream must not be cleared by software tests alone. The current 50-system ledger-grid comparison demonstrates independence from the reporting/accounting annulus width for a fixed embryo-formation mesh. It does **not** demonstrate convergence of the formation mesh, growth law, migration, merger dynamics or agreement with observed planetary populations.

For Kepler comparisons, use NASA Exoplanet Archive DR25 completeness and reliability products, including target-level detection efficiency and false-positive reliability. Intrinsic simulated populations must be passed through transit geometry and detection selection before comparison with detected candidates. These products are not a substitute for ALMA disk-survey selection functions. References: https://exoplanet.ipac.caltech.edu/docs/Kepler_Data_Products_Overview.html and https://exoplanetarchive.ipac.caltech.edu/docs/Kepler_completeness_reliability.html.


## Two-output planetary history architecture

Module 1 must persist two separate products for every fully generated canonical planet:

1. **Complete planetary history archive** — `planetary_evolution.json`. This is the chronological research record: thermal states, impact events, formation/perturbation history, state transitions, geological boundary candidates, model assumptions, uncertainty and source provenance. It is retained for later in-world scientific research, discovery and evidence reconstruction. It is not the default payload handed to the next module.
2. **Compact environmental evolution handoff** — `module1_environment_handoff.json`. This is the versioned consumer contract for the life/chemistry/evolution modules. It contains planet fundamentals, ordered geological epochs, environment-regime summaries, transition drivers, impact-summary references, uncertainty/provenance and a pointer to the full archive. It must not duplicate the complete thermal-state time series or impact-event archive.

The handoff is intended to give downstream modules enough temporal structure to evaluate abiogenesis windows, initialize ecosystems where justified, and evolve lineages through changing Eons/Eras/Periods toward the playable present. Module 1 does not assert that life exists or prescribe species, abilities, passive abilities or evolutionary outcomes. Those are downstream responsibilities, derived from environmental history and evidence.

**Critical current-fidelity limitation:** the present history sidecar is a reduced-order thermal/impact chronology. Surface temperature and pressure are currently held as configured proxies in the state series; solvent coverage and redox score are placeholders; climate, hydrology, atmospheric escape, tectonics, volatile cycling and geochemistry are not yet integrated as coupled time-dependent solvers over the full planet age. The compact handoff therefore preserves these as explicitly labelled proxies/placeholders. It is an architectural contract, not yet a scientifically complete abiogenesis/evolution input. Do not claim it is sufficient for credible life evolution until the missing environment solvers and validation gates are implemented.


## Cross-module scientific dependency and enrichment architecture

All generation and simulation modules are expected to adopt the shared target architecture defined in [Scientific Dependency, Formula Registry and Progressive Enrichment Architecture](SCIENTIFIC_DEPENDENCY_AND_ENRICHMENT_ARCHITECTURE.md) and the [Generation Module Guidelines](GENERATION_MODULE_GUIDELINES.md).

The target design introduces generation-time scientific dependency recording (SDDG), a versioned formula/model registry (SFMR), an artifact registry (SAR), change-impact and propagation planning (SCPE), coupled solver orchestration, and PEE for progressive artifact enrichment. Module 1's initial domain-specific requirements are documented in [Module 1 Generation and Enrichment Guidelines](../modules/1_worlds/docs/GENERATION_AND_ENRICHMENT_GUIDELINES.md).

**Implementation boundary:** the first machine-readable module-contract and capability-registry foundation is now implemented in `contracts/registry.json` and `core/genosx_core/registry.py`, with Module 0, Module 1 and EV-01/EV-02/EV-03 registrations. This is only the contract/discovery/port-validation foundation. The SDDG runtime graph, complete SFMR model registry, SAR artifact persistence, SCPE change propagation, scientific solver framework and PEE execution lifecycle remain unimplemented. The next engineering proof must exercise generic registered capabilities and then integrate PEE without scenario-specific branches. No single illustrative calculator or analyzer is a required product feature.

## Future roadmap: AI companions and intelligent life with persistent memory

**Status: Future capability — planned for a later implementation phase/version; not part of the current Module 0 or Module 1 implementation scope.**

GenosX should eventually support AI-enabled companions and other intelligent life forms that can remember relevant interactions with the player over time and adapt their behavior accordingly. The goal is persistent, coherent, character-specific behavior: companions should not behave as if every encounter is their first, and their responses should be influenced by what they have actually experienced with the player.

The underlying capability must be general and reusable across companion characters and intelligent life forms, rather than a bespoke script for one companion or one example interaction.

### Intended capability

- **Episodic memory:** retain meaningful, time-ordered experiences and interactions, including relevant player actions and their context.
- **Semantic memory:** form and update durable beliefs or summaries about the player's demonstrated preferences, habits, reliability, recurring choices, and relationship history.
- **Contextual retrieval:** retrieve only memories relevant to the current situation, character, relationship, and decision.
- **Behavior adaptation:** allow an AI-controlled character's dialogue, trust, cooperation, initiative, recommendations, and other permitted behavior to respond to remembered experience.
- **Character individuality:** memories and interpretations belong to the observing character (or explicitly shared social/group memory); different characters may witness the same event and remember or interpret it differently.
- **Temporal evolution:** memories may be reinforced, revised, contextualized, or become less influential over time. Important events should not disappear merely because they are old.
- **Evidence and uncertainty:** distinguish directly witnessed events from hearsay, inference, mistaken belief, and uncertain recollection. A character must not treat an inferred habit as a proven fact.
- **Continuity across sessions:** persist the appropriate memory state so that returning to the game does not reset a character's lived history.
- **Player agency and world consistency:** memory may influence decisions, but must not silently override the game's rules, character capabilities, authored narrative constraints, or player agency.

### Architectural direction

When this capability is scheduled for implementation, design it as a shared **character memory and cognition framework** that AI companions and other intelligent life forms can use through common contracts and registries.

The design should consider:

1. A structured event/experience record with actor, observer, time, context, action, outcome, location or situation reference, and provenance.
2. Character-scoped memory stores and explicit rules for any shared group, faction, or cultural memory.
3. Memory formation, salience assessment, consolidation, summarization, retrieval, revision, and retention policies.
4. A distinction between observed facts, character interpretations, learned preferences/habits, and uncertain beliefs.
5. A decision interface that supplies relevant memories and confidence to the character's AI without embedding memory storage inside one specific AI model.
6. Versioned memory schemas, migration, deterministic audit/replay where appropriate, and safeguards against contradictory or fabricated recollections.
7. Performance and storage controls suitable for many intelligent entities, including tiered detail and selective persistence.

Memory should be an input to character decision-making, not a replacement for the character's goals, personality, knowledge limits, or decision policy. The same memory framework should remain usable if the underlying AI model or behavior engine changes.

### Dependencies and sequencing

- Preserve meaningful player-action and world-event provenance in the simulation/event architecture so later memory systems have reliable source events.
- Define the generic event and entity contracts before introducing character memory as a consumer.
- Implement the memory framework as a later capability with its own contracts, registries, persistence, retrieval, and validation.
- Integrate AI companions and other intelligent life forms incrementally, validating memory continuity, character-specific perspective, and behavior consistency.
- Keep this roadmap item separate from current planetary generation and scientific solver work; do not imply that Module 0, Module 1, PEE, or the current EV work already implements it.

This is a capability direction, not a request to implement any particular companion, relationship mechanic, or example scenario now. Specific gameplay behaviors should be selected and specified when that implementation phase is planned.
