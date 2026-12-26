"""Main Module 1 orchestrator implementing the deterministic world generation state machine."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from module1_world_engine.cycle_engine import compute_cycle_driver
from module1_world_engine.guards import sanitize_emergent_params
from module1_world_engine.m0_adapter import Module0Context, load_module0_context
from module1_world_engine.models import (
    Biome,
    WorldInput,
    WorldOutputBundle,
    WorldState,
)
from module1_world_engine.niche_allocator import (
    allocate_common_exotic_pools,
    allocate_unique_pockets,
)
from module1_world_engine.planetary_solver import solve_planetary_globals
from module1_world_engine.pool_resolver import resolve_biome_pools_and_terrain
from module1_world_engine.serializer import serialize_world_bundle
from module1_world_engine.topography_engine import (
    build_biome_adjacency,
    generate_biome_topography,
)
from module1_world_engine.viability_gate import (
    MAX_NUDGE_ITERATIONS,
    evaluate_biome_viability,
    nudge_world_input,
)


class WorldEngine:
    """Deterministic Planetary, Topography & Cycle Engine."""

    def __init__(
        self,
        data_root: str | Path | None = None,
        snapshot: Any | None = None,
    ) -> None:
        self._ctx: Module0Context = load_module0_context(data_root=data_root, snapshot=snapshot)
        self.state: str = "uninitialized"

    @property
    def module0_fallback_active(self) -> bool:
        return self._ctx.fallback_active

    def generate(
        self,
        world_input: WorldInput,
        output_dir: str | Path | None = None,
    ) -> WorldOutputBundle:
        """Run the full Module 1 pipeline and optionally write JSON/CSV outputs."""
        self.state = "uninitialized"
        current_input = world_input.clamped()
        nudge_iterations = 0
        nudged = False
        nudge_cap_reached = False

        while True:
            self.state = "solving_planetary_globals"
            globals_data = solve_planetary_globals(current_input)
            topos = generate_biome_topography(current_input, globals_data)

            self.state = "evaluating_cycles_and_viability"
            pools_list = []
            terrains_list = []
            cycles_list = []
            viability_checks = []
            any_viable = False

            for topo in topos:
                pools, terrain = resolve_biome_pools_and_terrain(
                    self._ctx, current_input, globals_data, topo
                )
                cycle = compute_cycle_driver(current_input, globals_data, topo, pools)
                precheck, biome_viable = evaluate_biome_viability(
                    self._ctx, current_input, topo, cycle
                )
                if biome_viable:
                    any_viable = True
                pools_list.append(pools)
                terrains_list.append(terrain)
                cycles_list.append(cycle)
                viability_checks.append(precheck)

            if any_viable or not current_input.require_life:
                break

            if nudge_iterations >= MAX_NUDGE_ITERATIONS:
                nudge_cap_reached = True
                break

            self.state = "nudging_planetary_constraints"
            nudge_iterations += 1
            nudged = True
            current_input = nudge_world_input(current_input, nudge_iterations)

        self.state = "allocating_niches_and_graph"
        if any_viable:
            world_viability = "NUDGED_VIABLE" if nudged else "VIABLE_LIFE"
        else:
            world_viability = "STERILE_WORLD"

        biomes: list[Biome] = []
        for idx, topo in enumerate(topos):
            exotic_pools = allocate_common_exotic_pools(
                current_input, topo, pools_list[idx], cycles_list[idx]
            )
            biome_emergent = sanitize_emergent_params(
                {
                    "basin_trapping_factor": round(topo.basin_trapping_factor, 4),
                    "pool_count": len(pools_list[idx]),
                }
            )
            biomes.append(
                Biome(
                    biome_id=topo.biome_id,
                    relief_archetype=topo.relief_archetype,
                    coordinates=topo.coordinates,
                    microclimate=topo.microclimate,
                    cycle_driver=cycles_list[idx],
                    terrain_physics=terrains_list[idx],
                    solvent_pools=pools_list[idx],
                    common_exotic_pools=exotic_pools,
                    chemical_viability_precheck=viability_checks[idx],
                    emergent_params=biome_emergent,
                )
            )

        adjacency_edges = build_biome_adjacency(current_input.world_id, topos)
        unique_pockets = allocate_unique_pockets(
            current_input, globals_data, topos, cycles_list, pools_list
        )

        world_emergent = sanitize_emergent_params(
            {
                "nudge_iterations": nudge_iterations,
                "nudge_cap_reached": nudge_cap_reached,
                "biome_count": len(biomes),
            }
        )

        world_state = WorldState(
            schema_version="1.0",
            world_id=current_input.world_id,
            seed=current_input.seed,
            world_viability=world_viability,
            module0_fallback_active=self._ctx.fallback_active,
            planetary_globals=globals_data,
            biomes=tuple(biomes),
            emergent_params=world_emergent,
        )

        bundle = WorldOutputBundle(
            world_state=world_state,
            adjacency_edges=adjacency_edges,
            unique_pockets=unique_pockets,
        )

        if output_dir is not None:
            serialize_world_bundle(bundle, output_dir)

        self.state = "completed_ready"
        return bundle
