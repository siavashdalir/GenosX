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

The top-level API is \`module1_world_engine.generate_systems(settings, output_root, module0_data_dir=...)\`. The repository-wide JSON entry point is \`genosx.run_pipeline(settings, config_path=...)\`, with CLI \`genosx generate --config fixtures/generation/default.json\`.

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

Eons, eras and periods are not generated from a fixed Earth-like count template. The simulator creates a time-ordered event/state record. Candidate boundaries are detected from sustained, significant changes in one or more planetary systems: crust formation/recycling regime, atmosphere/ocean transitions, redox/oxygenation transitions, major glaciations/greenhouse states, supercontinent assembly/breakup, large igneous provinces, impact crises, magnetic-field transitions, volatile loss/delivery and (in later modules) biosphere transitions. Boundary rank depends on magnitude, duration, spatial reach, persistence and cross-system coupling. The resulting hierarchy is a descriptive partition of the planet's actual history.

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
- Make time-dependent environmental states the source of the canonical geological hierarchy and spatial history, rather than retaining the current legacy timescale as the primary consumer-facing history.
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

EV-01 is bounded to six full canonical systems plus a configurable lightweight sky catalogue. It does not invoke full world generation for the lightweight catalogue. The sizing defaults must be tuned against actual sky rendering requirements (view distance, field of view, limiting magnitude and density), rather than treated as physical occurrence predictions.

EV-02 audits the reduced-order formation engine's independently reconstructed disk solid inventory, fixed-grid embryo growth, unaccreted remainder, unresolved material at the formation-bin cap, embryo-to-planet merger ancestry, orbital ordering, post-merger spacing and bounded planet properties. Stable embryo and merger-cluster IDs allow the audit to replay every parent/child mass transition and require each embryo to reach exactly one final planet. The accounting ledger is independently rebuilt from disk geometry and a fixed fine inventory quadrature; reporting-grid resolution cannot change the formation mesh or embryo identities. Any capped system must report incomplete accounting and cannot pass as fully resolved.

**Production readiness remains NOT APPROVED.** All registered production formation capabilities, the top-level generation pipeline and the direct world runner fail closed unless an Ed25519 approval is signed for the actual clean repository HEAD. The verifier uses one code-pinned public-key path outside the repository (/etc/genosx/ev02-approval.pub), whose file and entire parent-directory chain must be root-owned and non-group/world-writable; no caller request or environment variable can select another trust root. The Git HEAD/worktree check is bound to the checkout containing the executing verifier, with Git repository-redirection variables removed, system/global Git config disabled, and fsmonitor/untracked-cache optimizations disabled. The private signing key remains external to the application. Verified approval metadata is stored in PEE provenance and the direct generation manifest. The bounded formation-only preview is a separate test profile capped at 50 systems; it does not produce planetary worlds. Partial/failed production pipeline results return a non-zero CLI exit code. A fresh independent review must approve the exact new commit before production generation is permitted.

The ledger-grid regression compares 0.28, 0.14, 0.07 and 0.035 log spacing across 50 systems. Planet count must be identical, total planet mass must remain within 1%, and complete planet records plus embryo, migration, merger and cap event fingerprints must match exactly. This certifies independence from the accounting-grid width for a fixed formation mesh; it does not certify physical convergence of the formation mesh, growth law, migration or merger approximation. Those remain scientific validation requirements.

Kepler DR25 completeness and reliability products are a suitable later observational reference because they provide target-level detection-efficiency and reliability information. Simulated intrinsic populations must be forward-modelled through transit geometry and detection selection before comparing their detected sample to Kepler candidates. See the NASA Exoplanet Archive Kepler data-products overview and completeness/reliability documentation: https://exoplanet.ipac.caltech.edu/docs/Kepler_Data_Products_Overview.html and https://exoplanetarchive.ipac.caltech.edu/docs/Kepler_completeness_reliability.html.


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
