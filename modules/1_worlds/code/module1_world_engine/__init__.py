"""Module 1 deterministic planetary and reduced-order system generation APIs."""
try:
    from .engine import WorldEngine
except ModuleNotFoundError as exc:
    if exc.name != "module0_registry":
        raise
    WorldEngine = None
from .models import WorldInput, StarInput, PlanetInput, CycleTriggerInput
from .v3_engine import WorldGenerationConfig, generate_world, generate_many, validate_world_output
from .system_generation import generate_planetary_system, generate_system_population
from .planet_config_builder import build_planet_config
from .system_runner import generate_systems

__all__ = [
    "WorldEngine", "WorldInput", "StarInput", "PlanetInput", "CycleTriggerInput",
    "WorldGenerationConfig", "generate_world", "generate_many", "validate_world_output",
    "generate_planetary_system", "generate_system_population", "build_planet_config",
    "generate_systems",
]
