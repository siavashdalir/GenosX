"""Module 3A: Co-Evolution, 5-Way Feeding/Endosymbiosis, Biome Migration & Realm Economy Engine."""

from __future__ import annotations

from module3_evolution_engine.constants import (
    DEFAULT_MAX_GENERATIONS,
    MAX_EMERGENT_BYTES,
    MAX_EMERGENT_DEPTH,
    MAX_ORGAN_NODES,
    MaturityThresholds,
)
from module3_evolution_engine.engine import EvolutionConfig, run_all_worlds, run_world_evolution
from module3_evolution_engine.guards import (
    EmergentParamsError,
    freeze_emergent_params,
    validate_emergent_params,
)
from module3_evolution_engine.models import WorldEvolutionResult

__all__ = [
    "DEFAULT_MAX_GENERATIONS",
    "EmergentParamsError",
    "EvolutionConfig",
    "MAX_EMERGENT_BYTES",
    "MAX_EMERGENT_DEPTH",
    "MAX_ORGAN_NODES",
    "MaturityThresholds",
    "WorldEvolutionResult",
    "freeze_emergent_params",
    "run_all_worlds",
    "run_world_evolution",
    "validate_emergent_params",
]
