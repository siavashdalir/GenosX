"""Compatibility facade for the established Module 1 v3 API and private test hooks."""
from ._shared import *
from .planetary import _physics
from .surface_grid import _grid, _cell_neighbors
from .climate import _climate
from .hydrology import _hydrology
from .geochemistry import _local_abundances, _geochemistry_and_cycles
from .biomes import (_pick_biome_seeds, _connected_partition, _archetype, _day_length, _build_biomes, _biome_adjacency)
from .geology import _duration_for_slot, _split_periods, _timescale, _period_tables
from .pockets import _pockets
from .serialization import _serialize_bundle
from .worldgen import generate_world, generate_many, validate_world_output

__all__ = ["WorldGenerationConfig", "generate_world", "generate_many", "validate_world_output", "_physics"]