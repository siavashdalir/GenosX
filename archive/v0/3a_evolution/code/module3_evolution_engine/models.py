"""Core systemic data models for Module 3A (no English lore or 3D geometry)."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any

from module3_evolution_engine.guards import freeze_emergent_params


@dataclass(frozen=True)
class PhysicalChemistryVector:
    """Module 2 per-backbone physical chemistry properties."""

    bond_flexibility: float
    structural_tensile: float
    metabolic_rate: float
    mass_density_g_cm3: float
    conductivity: float
    nerve_signal_velocity_m_s: float
    em_shielding_index: float
    em_sensing_index: float
    metabolic_drag_coeff: float
    joint_rigidity_index: float
    thermal_tolerance_min_K: float
    thermal_tolerance_max_K: float
    cohesion_mode: str


@dataclass(frozen=True)
class ViableBackbone:
    """Ranked viable polymer-solvent backbone per biome."""

    rank: int
    polymer_id: str
    solvent_id: str
    solvent_state_primitive_id: str
    phase_window: str
    viability_score: float
    cycle_modulated_score: float
    physical_chemistry_vector: PhysicalChemistryVector
    emergent_params: MappingProxyType[str, Any] = field(
        default_factory=lambda: freeze_emergent_params({})
    )


@dataclass(frozen=True)
class MigrationChemistryDelta:
    """Directed chemical barrier edge between adjacent biomes."""

    from_biome_id: str
    to_biome_id: str
    shared_solvent: bool
    shared_polymer: bool
    thermal_adaptation_gap_K: float
    pressure_adaptation_ratio: float
    chemical_barrier_difficulty: float


@dataclass(frozen=True)
class RealmLayerSpec:
    """Module 2 abiotic realm layer rules."""

    realm_level: str
    cohesion_mode: str
    coupling_to_physical: float
    cross_level_bleed: float
    energy_leak_budget: float
    available_state_primitives: tuple[str, ...]
    allowed_exotic_primitive_ids: tuple[str, ...]
    common_pools: tuple[str, ...]


@dataclass(frozen=True)
class UniqueSolventRow:
    """Module 2 unique_solvent_registry.csv row scoped to world_id."""

    world_id: str
    solvent_id: str
    pocket_id: str
    biome_id: str
    realm_level: str
    state_primitive_id: str
    base_carrier_element: str
    trace_catalysts: tuple[str, ...]
    harmonic_freq_hz: float
    p_min_atm: float
    p_max_atm: float
    t_min_K: float
    t_max_K: float
    unlocked_exotic_primitives: tuple[str, ...]
    habitat_geometry_hint: str
    isolation_shield_score: float
    recipe_hash: str


@dataclass(frozen=True)
class BiomeContext:
    """Joined Module 1 + Module 2 biome descriptor scoped to (world_id, biome_id)."""

    world_id: str
    biome_id: str
    relief_archetype: str
    temperature_K: float
    pressure_atm: float
    cycle_frequency_hz_norm: float
    energy_ceiling: float
    stability_index: float
    erosion_rate: float
    wind_shear: float
    dominant_surface_fluid_density: float
    viable_backbones: tuple[ViableBackbone, ...]
    emergent_params: MappingProxyType[str, Any] = field(
        default_factory=lambda: freeze_emergent_params({})
    )


@dataclass(frozen=True)
class WorldInputs:
    """Validated read-only Module 1 + Module 2 bundle for one world_id."""

    world_id: str
    seed: int
    world_viability: str
    gravity_g: float
    biomes: dict[str, BiomeContext]
    migration_deltas: tuple[MigrationChemistryDelta, ...]
    realm_layers: dict[str, RealmLayerSpec]
    unique_solvents: tuple[UniqueSolventRow, ...]
    root_emergent_params: MappingProxyType[str, Any]


@dataclass
class ConsolidatedOrganNode:
    """Hierarchical organ node capped at <= 24 per species."""

    organ_id: str
    source_key: str
    functional_category: str
    power_level: float = 1.0
    cluster_count: int = 1
    impact_score: float = 1.0
    is_macro_consolidated: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "organ_id": self.organ_id,
            "source_key": self.source_key,
            "functional_category": self.functional_category,
            "power_level": round(self.power_level, 6),
            "cluster_count": int(self.cluster_count),
            "impact_score": round(self.impact_score, 6),
            "is_macro_consolidated": bool(self.is_macro_consolidated),
        }


@dataclass
class CompositionalAbilityGraph:
    """[Trigger] -> [Primitive + MatterState + Magnitude] -> [Cost + Cooldown + Anchor + Backlash]."""

    ability_id: str
    ability_domain: str  # PHYSICAL | REALM_NON_UNIQUE | REALM_UNIQUE
    trigger: str
    primitive_id: str
    matter_state_target: str
    magnitude: float
    energy_cost: float
    cooldown_ticks: float
    range_meters: float
    anchor_condition: str
    information_precondition: str
    biological_backlash: dict[str, Any]
    local_terraforming_flag: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "ability_id": self.ability_id,
            "ability_domain": self.ability_domain,
            "trigger": self.trigger,
            "primitive_id": self.primitive_id,
            "matter_state_target": self.matter_state_target,
            "magnitude": round(self.magnitude, 6),
            "energy_cost": round(self.energy_cost, 6),
            "cooldown_ticks": round(self.cooldown_ticks, 6),
            "range_meters": round(self.range_meters, 6),
            "anchor_condition": self.anchor_condition,
            "information_precondition": self.information_precondition,
            "biological_backlash": dict(self.biological_backlash),
            "local_terraforming_flag": bool(self.local_terraforming_flag),
        }


@dataclass
class SurvivalInstinctSpec:
    """ON_CRITICAL_DANGER Fight-or-Flight surge coupled with mandatory Post_Surge_Fatigue."""

    trigger: str
    mode: str  # FIGHT_SURGE | FLIGHT_SURGE
    stat_deltas: dict[str, float]
    post_surge_fatigue: dict[str, float]

    def to_dict(self) -> dict[str, Any]:
        return {
            "trigger": self.trigger,
            "mode": self.mode,
            "stat_deltas": {k: round(v, 6) for k, v in self.stat_deltas.items()},
            "post_surge_fatigue": {k: round(v, 6) for k, v in self.post_surge_fatigue.items()},
        }


@dataclass
class CapturePuzzleStep:
    """Single step in a 2-3 step capture minigame chain."""

    step_index: int
    vulnerability_axis: str
    minigame_template_id: str
    scaled_params: dict[str, Any]
    ambient_hazard: str
    signal_medium: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "step_index": self.step_index,
            "vulnerability_axis": self.vulnerability_axis,
            "minigame_template_id": self.minigame_template_id,
            "scaled_params": dict(self.scaled_params),
            "ambient_hazard": self.ambient_hazard,
            "signal_medium": self.signal_medium,
        }


@dataclass
class SpeciesGenes:
    """Evolving species lineage state."""

    species_id: str
    world_id: str
    home_biome_id: str
    backbone_rank: int
    polymer_id: str
    solvent_id: str
    solvent_state_primitive_id: str
    entity_kind: str  # FAUNA | FLORA_AUTOTROPH | MINERAL_RESONANT | SOLVENT_ANOMALY | HUMAN_HOST_ARCHETYPE
    complexity_tier: int
    trophic_level: int
    trophic_role: str
    locomotion_mode: str
    symmetry_hint: str
    mass_kg: float
    population: int
    energy_budget: float
    fitness_score: float
    thermal_tolerance_min_K: float
    thermal_tolerance_max_K: float
    pressure_tolerance_atm: float
    stats: dict[str, float]
    vulnerability_vector: dict[str, float]
    survival_dna_purity: dict[str, float]
    composite_purity: float
    prey_resistance_score: float
    organs: list[ConsolidatedOrganNode] = field(default_factory=list)
    macro_traits: list[str] = field(default_factory=list)
    ability_graphs: list[CompositionalAbilityGraph] = field(default_factory=list)
    survival_instinct: SurvivalInstinctSpec | None = None
    capture_puzzle_chain: list[CapturePuzzleStep] = field(default_factory=list)
    adapted_biome_ids: list[str] = field(default_factory=list)
    passive_utility_domain: list[str] = field(default_factory=list)
    tech_capable_flag: bool = False
    adaptive_tech_counter_hook: dict[str, Any] = field(default_factory=dict)
    reserved_behavior_hooks: dict[str, Any] = field(default_factory=dict)
    reserved_relation_hooks: dict[str, Any] = field(default_factory=dict)
    colonial_swarm_flag: bool = False
    tameable_flag: bool = False
    human_targeted_mechanisms: list[str] = field(default_factory=list)
    realm_bleed_traits: list[str] = field(default_factory=list)
    extinct: bool = False
    emergent_params: MappingProxyType[str, Any] = field(
        default_factory=lambda: freeze_emergent_params({})
    )

    def to_dict(self) -> dict[str, Any]:
        from module3_evolution_engine.guards import thaw_emergent_params

        return {
            "species_id": self.species_id,
            "world_id": self.world_id,
            "home_biome_id": self.home_biome_id,
            "backbone_rank": self.backbone_rank,
            "polymer_id": self.polymer_id,
            "solvent_id": self.solvent_id,
            "solvent_state_primitive_id": self.solvent_state_primitive_id,
            "entity_kind": self.entity_kind,
            "complexity_tier": self.complexity_tier,
            "trophic_level": self.trophic_level,
            "trophic_role": self.trophic_role,
            "locomotion_mode": self.locomotion_mode,
            "symmetry_hint": self.symmetry_hint,
            "mass_kg": round(self.mass_kg, 6),
            "population": int(self.population),
            "energy_budget": round(self.energy_budget, 6),
            "fitness_score": round(self.fitness_score, 6),
            "thermal_tolerance_min_K": round(self.thermal_tolerance_min_K, 4),
            "thermal_tolerance_max_K": round(self.thermal_tolerance_max_K, 4),
            "pressure_tolerance_atm": round(self.pressure_tolerance_atm, 6),
            "stats": {k: round(v, 6) for k, v in self.stats.items()},
            "vulnerability_vector": {k: round(v, 6) for k, v in self.vulnerability_vector.items()},
            "survival_dna_purity": {k: round(v, 6) for k, v in self.survival_dna_purity.items()},
            "composite_purity": round(self.composite_purity, 6),
            "prey_resistance_score": round(self.prey_resistance_score, 6),
            "organs": [org.to_dict() for org in self.organs],
            "macro_traits": list(self.macro_traits),
            "ability_graphs": [ab.to_dict() for ab in self.ability_graphs],
            "survival_instinct": self.survival_instinct.to_dict() if self.survival_instinct else None,
            "capture_puzzle_chain": [step.to_dict() for step in self.capture_puzzle_chain],
            "adapted_biome_ids": list(self.adapted_biome_ids),
            "passive_utility_domain": list(self.passive_utility_domain),
            "tech_capable_flag": bool(self.tech_capable_flag),
            "adaptive_tech_counter_hook": dict(self.adaptive_tech_counter_hook),
            "reserved_behavior_hooks": dict(self.reserved_behavior_hooks),
            "reserved_relation_hooks": dict(self.reserved_relation_hooks),
            "colonial_swarm_flag": bool(self.colonial_swarm_flag),
            "tameable_flag": bool(self.tameable_flag),
            "human_targeted_mechanisms": list(self.human_targeted_mechanisms),
            "realm_bleed_traits": list(self.realm_bleed_traits),
            "extinct": bool(self.extinct),
            "emergent_params": thaw_emergent_params(self.emergent_params),
        }


@dataclass
class NonUniqueRealmEntity:
    """Non-unique realm family entity evolving inside one of the 6 realm layers."""

    entity_id: str
    world_id: str
    family_id: str
    realm_level: str
    purity_score: float
    bleed_affinity: float
    primary_primitive_id: str
    energy: float = 1.0
    complexity_tier: int = 1
    whisper_memory_tags: list[str] = field(default_factory=list)
    ability_graphs: list[CompositionalAbilityGraph] = field(default_factory=list)
    emergent_params: MappingProxyType[str, Any] = field(
        default_factory=lambda: freeze_emergent_params({})
    )

    def to_dict(self) -> dict[str, Any]:
        from module3_evolution_engine.guards import thaw_emergent_params

        return {
            "entity_id": self.entity_id,
            "world_id": self.world_id,
            "family_id": self.family_id,
            "realm_level": self.realm_level,
            "purity_score": round(self.purity_score, 6),
            "bleed_affinity": round(self.bleed_affinity, 6),
            "primary_primitive_id": self.primary_primitive_id,
            "energy": round(self.energy, 6),
            "complexity_tier": int(self.complexity_tier),
            "whisper_memory_tags": list(self.whisper_memory_tags),
            "ability_graphs": [ab.to_dict() for ab in self.ability_graphs],
            "emergent_params": thaw_emergent_params(self.emergent_params),
        }


@dataclass
class UniqueRealmEntity:
    """One-of-one realm creature anchored to a Module 2 unique-solvent template."""

    unique_id: str
    world_id: str
    solvent_id: str
    pocket_id: str
    biome_id: str
    realm_level: str
    recipe_hash: str
    primary_exotic_primitive_id: str
    physical_coupling: float
    mini_biome_spec: dict[str, Any]
    instance_niche_id: str = ""
    power_score: float = 0.9
    rarity_tier: str = "MYTHIC"
    ability_signature: str = ""
    adoption_policy: str = "SINGLE_OWNER_GLOBAL_LOCK"
    single_owner_lock: bool = True
    capture_puzzle_chain: list[CapturePuzzleStep] = field(default_factory=list)
    ability_graphs: list[CompositionalAbilityGraph] = field(default_factory=list)
    emergent_params: MappingProxyType[str, Any] = field(
        default_factory=lambda: freeze_emergent_params({})
    )

    def to_dict(self) -> dict[str, Any]:
        from module3_evolution_engine.guards import thaw_emergent_params

        return {
            "unique_id": self.unique_id,
            "world_id": self.world_id,
            "solvent_id": self.solvent_id,
            "pocket_id": self.pocket_id,
            "biome_id": self.biome_id,
            "realm_level": self.realm_level,
            "recipe_hash": self.recipe_hash,
            "primary_exotic_primitive_id": self.primary_exotic_primitive_id,
            "physical_coupling": 0.0,
            "mini_biome_spec": dict(self.mini_biome_spec),
            "instance_niche_id": self.instance_niche_id,
            "power_score": round(self.power_score, 6),
            "rarity_tier": self.rarity_tier,
            "ability_signature": self.ability_signature,
            "adoption_policy": self.adoption_policy,
            "single_owner_lock": bool(self.single_owner_lock),
            "capture_puzzle_chain": [step.to_dict() for step in self.capture_puzzle_chain],
            "ability_graphs": [ab.to_dict() for ab in self.ability_graphs],
            "emergent_params": thaw_emergent_params(self.emergent_params),
        }


@dataclass(frozen=True)
class TrophicLineageEdge:
    """Provenance edge emitted to trophic_lineage_edges.csv."""

    world_id: str
    generation: int
    interaction_mode: str
    initiator_id: str
    target_id: str
    outcome: str
    inherited_node_or_ability: str
    purity_delta: float


@dataclass
class WorldEvolutionResult:
    """Complete Module 3A ecosystem snapshot & output bundle for one world_id."""

    schema_version: str
    world_id: str
    bias_mode: str
    generations_run: int
    maturity_status: dict[str, Any]
    species_genes: list[SpeciesGenes]
    non_unique_realm_entities: list[NonUniqueRealmEntity]
    unique_realm_entities: list[UniqueRealmEntity]
    trophic_lineage_edges: list[TrophicLineageEdge]
    emergent_params: MappingProxyType[str, Any]
    world_creatures: list[dict[str, Any]] = field(default_factory=list)
    realm_non_unique_creatures: list[dict[str, Any]] = field(default_factory=list)
    endosymbiosis_profiles: list[dict[str, Any]] = field(default_factory=list)
