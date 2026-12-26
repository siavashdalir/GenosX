"""Module 0: Foundational Reference Databases & Immutable Python Registry (0A-0G)."""

from .evaluators_0a import (
    determine_matter_state,
    discover_viable_chemical_backbones,
    effective_phase_temps,
    evaluate_polymer_biomechanics,
)
from .evaluators_0b import (
    compute_mobility_and_buoyancy,
    get_pool_visual_baseline,
    resolve_element_state_primitive,
)
from .evaluators_0c import evaluate_exotic_activation, evaluate_physical_primitive
from .evaluators_0d import (
    CircularStatDependencyError,
    evaluate_ecological_interaction,
    evaluate_tier_compounding,
    generate_capture_minigame_params,
    validate_stat_dag_topological,
)
from .evaluators_0e import evaluate_morphology_attractors
from .evaluators_0f import evaluate_tailored_garment
from .loader_0a import Module0Registry0A
from .loader_0b import Module0Registry0B
from .loader_0c import Module0Registry0C
from .loader_0d import Module0Registry0D
from .loader_0e import Module0Registry0E
from .loader_0f import Module0Registry0F
from .models_0a import (
    BiomechanicsMetrics,
    ChemicalViabilityResult,
    ElementPrimitive,
    PolymerChain,
    QuarantineEntry,
    RegistrySnapshot0A,
)
from .models_0b import (
    MobilityBuoyancyResult,
    PoolVisualBaseline,
    RegistrySnapshot0B,
    StateOfMatterPrimitive,
)
from .models_0c import (
    ExoticActivationResult,
    ExoticPrimitive,
    PhysicalActivationResult,
    PhysicalPrimitive,
    RegistrySnapshot0C,
)
from .models_0d import (
    CaptureMinigameTemplate,
    CompoundingEvaluationResult,
    EcologicalInteractionRule,
    EcologicalOutcomeResult,
    MacroTraitRule,
    RegistrySnapshot0D,
    ScaledMinigameParams,
    StatDefinition,
)
from .models_0e import (
    AnatomyBiasProfile,
    HeroArchetypeSpec,
    HumanHostArchetype,
    MorphologyAttractionResult,
    RegistrySnapshot0E,
)
from .models_0f import (
    FurGroomingProfile,
    GarmentLoadoutMetrics,
    RegistrySnapshot0F,
    TailoringComponent,
    TailoringMaterial,
)
from .registry import Module0Registry, Module0Snapshot
from .validators import ThermodynamicDomainError, parse_emergent_params

__all__ = [
    "AnatomyBiasProfile",
    "BiomechanicsMetrics",
    "CaptureMinigameTemplate",
    "ChemicalViabilityResult",
    "CircularStatDependencyError",
    "CompoundingEvaluationResult",
    "EcologicalInteractionRule",
    "EcologicalOutcomeResult",
    "ElementPrimitive",
    "ExoticActivationResult",
    "ExoticPrimitive",
    "FurGroomingProfile",
    "GarmentLoadoutMetrics",
    "HeroArchetypeSpec",
    "HumanHostArchetype",
    "MacroTraitRule",
    "MobilityBuoyancyResult",
    "Module0Registry",
    "Module0Registry0A",
    "Module0Registry0B",
    "Module0Registry0C",
    "Module0Registry0D",
    "Module0Registry0E",
    "Module0Registry0F",
    "Module0Snapshot",
    "MorphologyAttractionResult",
    "PhysicalActivationResult",
    "PhysicalPrimitive",
    "PolymerChain",
    "PoolVisualBaseline",
    "QuarantineEntry",
    "RegistrySnapshot0A",
    "RegistrySnapshot0B",
    "RegistrySnapshot0C",
    "RegistrySnapshot0D",
    "RegistrySnapshot0E",
    "RegistrySnapshot0F",
    "ScaledMinigameParams",
    "StatDefinition",
    "StateOfMatterPrimitive",
    "TailoringComponent",
    "TailoringMaterial",
    "ThermodynamicDomainError",
    "compute_mobility_and_buoyancy",
    "determine_matter_state",
    "discover_viable_chemical_backbones",
    "effective_phase_temps",
    "evaluate_ecological_interaction",
    "evaluate_exotic_activation",
    "evaluate_morphology_attractors",
    "evaluate_physical_primitive",
    "evaluate_polymer_biomechanics",
    "evaluate_tailored_garment",
    "evaluate_tier_compounding",
    "generate_capture_minigame_params",
    "get_pool_visual_baseline",
    "parse_emergent_params",
    "resolve_element_state_primitive",
    "validate_stat_dag_topological",
]
