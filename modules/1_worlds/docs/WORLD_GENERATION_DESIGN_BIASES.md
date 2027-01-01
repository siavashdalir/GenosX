# World-generation design biases and downstream ecological requirements

**Status:** adopted design requirements; implementation is partial and must be validated by CI and controlled generation experiments.

## Product-owner review — 2026-12-27

The following requirements were supplied directly by the product owner and are retained here as the source review:

> I just need this two biases in the world generation:
>
> 1. one of them must resemble closely the earth so that the players feel they belong here and feel similar.
> 2. all the life enabled worlds should have both beautiful sights and terrifying places in their last iteration (and not in their previous Eons and ...).
>
> I even want one the worlds to have many life forms like earth and additional ones to it as well. I want it to have lions, orcas and ... and resemble earth and have some more evolved creatures.
>
> now go on and reform module 1 and the EV and the docs based on this review.

### Accepted product interpretation

- The two world-generation biases are the only mandatory presentation/design biases requested here. Other formation and environmental behavior remains governed by the scientific model, not additional aesthetic quotas.
- One generated planet is the Earth-familiarity target. It should feel recognizably familiar to players while remaining a separately generated world, not an Earth copy.
- Every world that passes Module 1's environmental life-eligibility gate and is therefore eligible for downstream life generation must contain both scenic/beautiful and hazardous/terrifying places in its **latest generated iteration only**. Earlier eons, eras and periods retain their own independently simulated conditions and are never retroactively decorated to satisfy this requirement.
- The Earth-like world's eventual biosphere should be rich and ecologically varied, with familiar ecological roles analogous to lions, orcas and other recognizable Earth fauna, plus additional organisms and evolutionary innovations beyond Earth's known life.
- “Lion” and “orca” are player-facing ecological analogies, not a requirement to copy Earth species or taxonomy. Module 3A must derive actual organism morphology, physiology, metabolism, habitat and behavior from the generated world's environmental and chemical constraints.
- Module 1 remains abiotic. It establishes planetary conditions and exports the environmental evidence; it does not claim that life emerged or generate organisms. The rich biosphere requirement is a downstream Module 3A acceptance target, not a completed Module 1 feature.

## 1. Purpose

GenosX should generate diverse, independently formed planetary worlds. The design requirements below shape the experience of generated worlds without replacing physical formation rules or making the six historical reference worlds production dependencies.

Two controlled biases are required:

1. At least one generated world should be strongly Earth-like in its broad physical and environmental familiarity.
2. Every environmentally eligible world intended for life generation should offer both beautiful/scenic and terrifying/hazardous places in its latest iteration.

The biases are not permission to falsify stellar, orbital, planetary or geological data.

## 2. Earth-like familiarity target

### 2.1 Physical candidate selection

The target is selected from the actual generated population. Candidate eligibility is evaluated using:

- host-star mass;
- luminosity and incident stellar flux at the planet's generated orbit;
- planet mass and radius;
- surface pressure.

The default candidate limits are in `fixtures/generation/default.json`. They are configurable and must be versioned with the generation settings.

The selection is conditional on the generated population. It must never edit the candidate's host-star mass, luminosity, orbital distance, planet mass, radius or pressure to manufacture a match. If a required candidate is absent from the initial population, the runner performs bounded deterministic conditional resampling of one configured target system (128 attempts in the default profile). The derived formation seed and attempt count are recorded. If the target remains absent, generation fails before world generation with an actionable message; do not silently relax limits or relabel an unsuitable planet.

### 2.2 Targeted climate and spin profile

Once a physically compatible candidate has been selected, Module 1 narrows uncertain priors for:

- axial tilt around an Earth-like value;
- rotation period around an Earth-like day;
- albedo around an Earth-like range;
- atmospheric bulk molar-mass and heat-capacity proxies.

The selected world must also pass the Module 1 environmental-eligibility gate, contain at least one surface biome with stable H2O solvent inventory, have hydrologic coverage between 0.45 and 0.85, and have an area-weighted mean surface temperature between 250 K and 315 K. These broad limits make the target recognizably temperate and water-rich without prescribing Earth's exact continents. A candidate that lacks this evidence is not accepted as the Earth analogue. These are model priors, not an Earth atmosphere reconstruction. The profile does not insert molecular oxygen, a biosphere, continents in Earth's exact arrangement, or Earth species. All profile values are deterministic for the selected planet's seed and are recorded in provenance.

A world may resemble Earth in broad physical/environmental terms while having different continents, oceans, climates, geological histories, chemistry and ecosystems.

### 2.3 Familiar biosphere is downstream

Module 1 is abiotic and must keep `life_presence: NOT_ASSERTED`. Environmental eligibility means that the current model's abiotic criteria passed; it is not evidence that life actually emerged.

The downstream biological engine (planned Module 3A) should interpret the Earth-analogue target as a request for a familiar, rich biosphere. Its eventual acceptance tests should include:

- recognizable terrestrial animal ecological roles, including large predators with a lion-like ecological analogue;
- recognizable marine animal ecological roles, including large oceanic apex predators with an orca-like analogue;
- varied herbivores, omnivores, small fauna, birds or functional equivalents, marine organisms and decomposers where environmental conditions support them;
- additional organisms and evolutionary innovations that do not exist on Earth;
- organism morphology, physiology, metabolism, reproduction, habitat and behavior derived from the generated world's actual environmental and chemical constraints.

The biological engine must not copy Earth's species list or assume that Earth taxonomy applies unchanged. The examples “lion” and “orca” describe familiar ecological roles and player-facing analogues, not literal imported organisms.

## 3. Latest-iteration beauty and danger balance

### 3.1 Scope

The requirement applies to the latest generated world state, not every historical eon, era or period.

Module 1 writes a `final_iteration_landscape_assessment` in the current `world_state.json`. The assessment is derived from surface-biome physical data and explicitly records:

- scope: `latest_generated_world_state_only`;
- `applies_to_previous_eons: false`;
- beautiful/scenic biome candidates;
- terrifying/hazardous biome candidates;
- physical evidence and transparent scores;
- whether an environmentally eligible world contains both categories.

Earlier geological history remains governed by its own simulated environmental states. It must not be retroactively made scenic or terrifying to satisfy a current-state presentation requirement.

### 3.2 Evidence, not arbitrary labels

Scenic evidence may include topographic relief, mountains, coastlines, stable surface solvents, cloud/moisture patterns and other actual generated landscape features.

Terrifying/hazardous evidence may include deep trenches, extreme relief, extreme temperatures, geothermal activity, radiation exposure, strong winds, deep solvent columns and other generated hazards.

The scoring system is a procedural content descriptor, not an objective measure of beauty or fear. A hazardous biome is not automatically sterile; a beautiful biome is not automatically safe.

If an environmentally eligible world lacks either class, the runner performs deterministic world-seed resampling up to eight attempts by default, keeping its generated star, orbit, mass, radius and formation history fixed. Each attempt's derived seed, environmental-eligibility result, landscape status and surface-H2O evidence are recorded. If either class remains absent, its final assessment says `needs_generation_review` and the planet is not promoted to a successful downstream handoff. It must not invent a mountain, ocean, geothermal vent or extreme climate after the fact merely to pass a checklist. Future work may add physically modeled geological constraints if generation experiments show that the current terrain model cannot satisfy the requirement naturally.

### 3.3 Biological and visual continuity

The biological engine should place organisms in the actual latest-state habitats and use earlier time slices only when reconstructing historical ecology. A present-day terrifying region may have been benign in an earlier eon, and a beautiful current coastline may have formed after a very different geological history. Those changes should be explainable by the world history rather than copied backward.

## 4. Historical six-world data

The six historical Module 0/v0 worlds are optional reference/test material. They can help test chemical diversity, alternative solvents, environmental edge cases, viability logic, geological chronology and serialization. They are not production templates, canonical world identities, required host-system mappings or regeneration targets.

The engine's independent-generation tests must pass with all six-world scenario files absent from the generation inputs. Reference regression tests may use their data explicitly and must be labelled as such.

## 5. EV and validation implications

### EV-01 — Independent world-generation foundation

Verify that a new world can be generated from a generated star/disk/planet and a reproducible seed without a historical-world ID or scenario template. Verify deterministic regeneration under the same code version, configuration and seed. Verify that changed generator versions record their version/provenance and do not claim bitwise equivalence unless demonstrated.

### EV-02 — Production world generation

Before production approval, verify:
- population formation audits pass or are explicitly reported as failed/incomplete;
- the required Earth-analogue candidate is selected only from physically eligible generated planets;
- the targeted profile modifies only declared uncertain spin/climate priors;
- every output has complete per-world provenance and status;
- environmentally eligible worlds have both latest-state landscape categories, or explicitly report a generation-review failure;
- previous eons are not rewritten by latest-state landscape tags;
- Module 1 continues to assert no realized life.

A full EV-02 production batch remains a separately authorized operation. Tests and small bounded experiments do not imply production approval.

### EV-03 — Unbiased population statistics

EV-03 summarizes the raw synthetic formation population. It must not mix the selected Earth-analogue candidate into unbiased occurrence statistics as if it were a random sample. Report the conditional target selection separately, with its criteria and selection count. EV-03 remains a synthetic model diagnostic, not observational calibration.

### Downstream EV — Biological generation

The future biological EV must verify that organisms derive from generated environmental and chemical conditions, that recognizable Earth-like ecological roles can occur on the Earth-analogue world, that novel organisms can coexist with them, and that no organism is assigned to a habitat incompatible with its physiology. It must also verify temporal consistency between planetary history and biological emergence/evolution.

### 3D reconstruction EV

A future 3D validation milestone must require spatially referenced and time-indexed data for topography, crustal and subsurface layers, mineral/resource deposits, caves, hydrology, atmospheric structure and biological distribution. A biome summary or descriptive paragraph is not a substitute for geometry, coordinates, units, uncertainty and temporal provenance.

## 6. Current implementation boundary

The current branch adds:
- a separate `realization_status` so a selected physical candidate cannot be mistaken for a successfully generated Earth-like world;
- deterministic selection of a physically compatible Earth-analogue candidate, with up to 128 conditional formation attempts when the initial population has no candidate;
- a bounded Earth-analogue climate/spin prior for that candidate, followed by environmental-eligibility and stable surface-H2O acceptance checks;
- provenance identifying the targeted profile;
- a latest-state landscape assessment with scenic/hazard candidates and up to eight deterministic world-seed attempts to satisfy both categories;
- a Module 1 → Module 3A environment handoff (schema 1.1) carrying relative references to the latest `world_state.json`, grid and grid metadata, biome catalogue/time series, chemical-pocket inventory/history, tectonic/hydrology tables, perturbation records and geological timescale, Earth-analogue environmental acceptance evidence and the latest-state landscape assessment;
- tests for selection, profile bounds and temporal scope;
- a default configuration that no longer requires canonical six-world mappings.

This is not yet proof that the default seed/population actually produces a suitable Earth-analogue candidate or that every eligible world naturally has both landscape classes. Those are runtime acceptance results and must be demonstrated by CI plus controlled, non-production generation experiments.

The current branch does not implement organism generation, lions/orcas or their analogues, full evolutionary simulation, complete 3D terrain meshes, detailed crust/mantle/core meshes, mineable deposit geometry or cave-network reconstruction. Those remain downstream capabilities and explicit future validation work.
