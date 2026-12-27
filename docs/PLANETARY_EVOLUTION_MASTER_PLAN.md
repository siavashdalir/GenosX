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

## Acceptance gates
- A single command generates N systems from Module 0 and seed.
- Outputs outside modules; no six-world-only fixture assumptions.
- Same inputs produce byte-stable deterministic results where formats allow.
- Ensemble outputs reproduce calibration ranges within uncertainty.
- Impact rates depend on star/system age, architecture, population, target cross-section and atmosphere.
- Geological boundaries are traceable to event/state evidence.
- Environmental time series expose resources, energy gradients, stressors, refugia and connectivity to Module 2.
- No unsupported claims of scientific accuracy or unverified downstream compatibility.
