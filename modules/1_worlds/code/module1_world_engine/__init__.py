"""Module 1 planetary world engine (legacy v1 API and deterministic v3 API)."""
try:
    from .engine import WorldEngine
except ModuleNotFoundError as exc:
    if exc.name != "module0_registry":
        raise
    # Allows import of schemas and pure v3 helpers before the required sibling
    # Module 0 package is installed. Generation still fails closed without M0.
    WorldEngine = None
from .models import WorldInput, StarInput, PlanetInput, CycleTriggerInput
from .v3_engine import WorldGenerationConfig, generate_world, generate_many, validate_world_output

__all__ = [
    "WorldEngine", "WorldInput", "StarInput", "PlanetInput", "CycleTriggerInput",
    "WorldGenerationConfig", "generate_world", "generate_many", "validate_world_output",
]