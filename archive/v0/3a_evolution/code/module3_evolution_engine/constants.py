"""Systemic constants, enums, and threshold configurations for Module 3A."""

from __future__ import annotations

from dataclasses import dataclass

SCHEMA_VERSION = "1.1"

EPSILON = 1e-9
MAX_ORGAN_NODES = 24
MAX_EMERGENT_DEPTH = 4
MAX_EMERGENT_BYTES = 8192
DEFAULT_MAX_GENERATIONS = 96
DEFAULT_INITIAL_POP_PER_BACKBONE = 4
MIN_REFUGIA_LINEAGES_PER_BIOME = 2

REALM_LAYERS: tuple[str, ...] = (
    "AIR",
    "LIQUID",
    "SOLID",
    "PLASMA",
    "SUPERCRITICAL",
    "COMPOUND",
)

BIAS_MODES: tuple[str, ...] = (
    "EARTH_STRICT",
    "RELATABLE_ALIEN",
    "UNBIASED_ALIEN",
)

INTERACTION_MODES: tuple[str, ...] = (
    "PREDATION",
    "ENDOSYMBIOSIS",
    "MUTUALISM_COEXISTENCE",
    "PARASITISM_LEECHING",
    "TAMING_SOCIAL",
)

PURITY_AXES: tuple[str, ...] = (
    "Predation",
    "Evasion",
    "Environmental",
    "Social_Mutual",
    "Realm",
)

HUMAN_TARGET_VULNERABILITIES: tuple[str, ...] = (
    "Perception",
    "Reaction_Time",
    "Stamina",
    "Strength",
    "Charisma",
)

UNIVERSAL_FUNCTIONAL_NODES: tuple[str, ...] = (
    "CORE_REACTOR",
    "SCAFFOLD_ARMOR",
    "PROPULSOR",
    "HARVESTER",
    "SENSOR_ARRAY",
    "EMITTER_GLAND",
)

INFORMATION_PRECONDITIONS: tuple[str, ...] = (
    "LINE_OF_SIGHT",
    "MAPPED_MEMORY",
    "CONTACT_SCAN",
)

LOCOMOTION_MODES: tuple[str, ...] = (
    "SESSILE_ANCHOR",
    "FLUID_COHESIVE",
    "AEROSTATIC_DRIFTER",
    "AQUATIC_SWIMMER",
    "TERRESTRIAL_ARTICULATED",
    "BURROWING",
    "AMPHIBIOUS",
)

PASSIVE_UTILITY_DOMAINS: tuple[str, ...] = (
    "MINERAL_FORAGER",
    "FIBER_HARVESTER",
    "REALM_SEEKER",
    "THERMAL_STABILIZER",
    "FLUID_FILTERER",
)

TROPHIC_ROLES: dict[int, str] = {
    1: "AUTOTROPH",
    2: "PRIMARY_CONSUMER",
    3: "SECONDARY_CONSUMER",
    4: "APEX_PREDATOR",
}

DEFAULT_TRACKED_STATS: tuple[str, ...] = (
    "locomotion_speed",
    "reaction_time",
    "neuromuscular_coordination",
    "realm_resonance",
    "charisma_social",
    "deception",
    "tech_potential",
    "strength",
    "evasion",
    "stamina",
    "perception",
    "intelligence",
    "membrane_permeability",
    "metabolic_rate",
    "metabolic_surplus",
    "structural_integrity",
    "thermal_tolerance",
    "pressure_tolerance",
    "sensory_acuity",
)

REALM_MINI_BIOME_ARCHETYPES: dict[str, str] = {
    "AIR": "CAMOUFLAGED_AEROSOL_CLOUD",
    "LIQUID": "RESONANT_HYDRO_POCKET",
    "SOLID": "HARMONIC_CRYSTAL_GROVE",
    "PLASMA": "MAGNETIC_CORONA_WELL",
    "SUPERCRITICAL": "SUPERCRITICAL_VENT_VAULT",
    "COMPOUND": "PHASE_LOCKED_RELIC_CHAMBER",
}

DEFAULT_WORLD_BIAS_MAP: dict[str, str] = {
    "earth_prime": "EARTH_STRICT",
    "nyx_sterile": "UNBIASED_ALIEN",
}


@dataclass(frozen=True)
class MaturityThresholds:
    """Dynamic maturity stop-condition parameters (Section 3.6)."""

    min_trophic_depth: int = 4
    min_locomotion_diversity: int = 3
    stat_ceiling_ratio: float = 0.65
    biome_ceiling_coverage: float = 0.60
    extinction_equilibrium_window: int = 4
    min_generations_before_stop: int = 8
    attractor_convergence_min: float = 0.50
    tech_potential_threshold: float = 0.78
