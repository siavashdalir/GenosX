"""Main Module 3A evolutionary simulation state machine and batch world orchestrator."""

from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from module3_evolution_engine.abilities_and_instincts import compile_species_abilities_and_instincts
from module3_evolution_engine.constants import (
    BIAS_MODES,
    DEFAULT_INITIAL_POP_PER_BACKBONE,
    DEFAULT_MAX_GENERATIONS,
    DEFAULT_WORLD_BIAS_MAP,
    SCHEMA_VERSION,
    MaturityThresholds,
)
from module3_evolution_engine.ecology import run_five_way_ecology_tick
from module3_evolution_engine.creature_catalog import (
    build_endosymbiosis_profiles,
    generate_realm_non_unique_creatures,
    generate_world_creatures,
)
from module3_evolution_engine.exporter import serialize_world_result
from module3_evolution_engine.guards import freeze_emergent_params
from module3_evolution_engine.io_loader import load_world_inputs
from module3_evolution_engine.m0_adapter import Module0Adapter
from module3_evolution_engine.models import TrophicLineageEdge, WorldEvolutionResult
from module3_evolution_engine.purity_migration_puzzles import (
    compile_capture_puzzle_chains,
    evaluate_biome_migration,
    evaluate_maturity_stop_condition,
)
from module3_evolution_engine.seeder import seed_world
from module3_evolution_engine.stats_and_traits import apply_stat_compounding_and_selection


@dataclass(frozen=True)
class EvolutionConfig:
    """Configuration controlling Module 3A execution."""

    data_dir: Path | str = Path("data")
    module1_root: Path | str = Path("outputs/module1")
    module2_root: Path | str = Path("outputs/module2")
    output_root: Path | str = Path("outputs/module3")
    max_generations: int = DEFAULT_MAX_GENERATIONS
    initial_pop_per_backbone: int = DEFAULT_INITIAL_POP_PER_BACKBONE
    maturity_thresholds: MaturityThresholds = field(default_factory=MaturityThresholds)
    serialize_outputs: bool = True
    allow_m0_standalone_fallback: bool = True
    world_creature_min: int = 350
    world_creature_max: int = 500
    apex_creature_min: int = 15
    apex_creature_max: int = 20
    realm_non_unique_per_pair: int = 50
    realm_unique_total_target: int = 2000


def _derive_world_rng(world_id: str, seed: int) -> random.Random:
    digest = hashlib.sha256(f"{world_id}:{seed}".encode("utf-8")).hexdigest()
    return random.Random(int(digest[:16], 16))


def run_world_evolution(
    world_id: str,
    bias_mode: str = "RELATABLE_ALIEN",
    config: EvolutionConfig | None = None,
    m0_adapter: Module0Adapter | None = None,
    unique_count: int | None = None,
) -> WorldEvolutionResult:
    """Execute the full Module 3A pipeline deterministically for a single world_id."""
    if bias_mode not in BIAS_MODES:
        raise ValueError(f"Unsupported bias_mode={bias_mode!r}; expected one of {BIAS_MODES}")

    cfg = config or EvolutionConfig()
    m0 = m0_adapter or Module0Adapter(
        data_dir=str(cfg.data_dir),
        allow_standalone_contract_fallback=cfg.allow_m0_standalone_fallback,
    )
    topo_order = m0.validate_stat_dag()
    world_inputs = load_world_inputs(
        world_id=world_id,
        module1_root=cfg.module1_root,
        module2_root=cfg.module2_root,
    )

    rng = _derive_world_rng(world_id, world_inputs.seed)
    seeded = seed_world(
        world_inputs=world_inputs,
        bias_mode=bias_mode,
        m0=m0,
        rng=rng,
        initial_pop_per_backbone=cfg.initial_pop_per_backbone,
        unique_count=unique_count,
    )

    trophic_edges: list[TrophicLineageEdge] = []
    generations_run = 0

    if seeded.is_world_sterile:
        # Sterile / zero-pair world: compile abiotic abilities & unique mini-biome captures cleanly
        compile_species_abilities_and_instincts(
            species_list=seeded.species,
            non_unique_realms=seeded.non_unique_realm_entities,
            unique_realms=seeded.unique_realm_entities,
            world_inputs=world_inputs,
            m0=m0,
            rng=rng,
        )
        compile_capture_puzzle_chains(
            species_list=seeded.species,
            unique_realms=seeded.unique_realm_entities,
            world_inputs=world_inputs,
            m0=m0,
        )
        maturity_status: dict[str, Any] = {
            "converged": True,
            "reason": "STERILE_PASSTHROUGH_GATE",
            "trophic_depth": 0,
            "locomotion_diversity": 0,
            "biome_ceiling_coverage": 0.0,
            "stat_ceilings_met": False,
            "extinction_equilibrium_met": True,
            "attractor_converged": True,
            "capped_by_max_generations": False,
        }
    else:
        extinction_history: list[int] = []
        maturity_status = {}
        for gen in range(1, max(1, cfg.max_generations) + 1):
            generations_run = gen
            ext_count = apply_stat_compounding_and_selection(
                species_list=seeded.species,
                biomes=world_inputs.biomes,
                m0=m0,
                topo_order=topo_order,
                rng=rng,
            )
            extinction_history.append(ext_count)

            tick_edges = run_five_way_ecology_tick(
                species_list=seeded.species,
                non_unique_realms=seeded.non_unique_realm_entities,
                world_inputs=world_inputs,
                bias_mode=bias_mode,
                generation=gen,
                m0=m0,
                rng=rng,
            )
            trophic_edges.extend(tick_edges)

            compile_species_abilities_and_instincts(
                species_list=seeded.species,
                non_unique_realms=seeded.non_unique_realm_entities,
                unique_realms=seeded.unique_realm_entities,
                world_inputs=world_inputs,
                m0=m0,
                rng=rng,
            )
            evaluate_biome_migration(
                species_list=seeded.species,
                world_inputs=world_inputs,
            )

            should_stop, maturity_status = evaluate_maturity_stop_condition(
                species_list=seeded.species,
                world_inputs=world_inputs,
                bias_mode=bias_mode,
                generation=gen,
                max_generations=cfg.max_generations,
                extinction_window_history=extinction_history,
                m0=m0,
                thresholds=cfg.maturity_thresholds,
            )
            if should_stop:
                break

        compile_capture_puzzle_chains(
            species_list=seeded.species,
            unique_realms=seeded.unique_realm_entities,
            world_inputs=world_inputs,
            m0=m0,
        )

    # The evolved lineage simulation is the biological seed pool for the
    # player-facing creature catalogues. Separate RNG streams keep catalogue
    # sizes and identities deterministic without perturbing evolutionary ticks.
    catalog_seed = int(hashlib.sha256(f"{world_id}:{world_inputs.seed}:catalog".encode("utf-8")).hexdigest()[:16], 16)
    catalog_rng = random.Random(catalog_seed)
    world_creatures = generate_world_creatures(
        world_inputs=world_inputs,
        evolved_species=seeded.species,
        m0=m0,
        rng=catalog_rng,
        lower_min=cfg.world_creature_min,
        lower_max=cfg.world_creature_max,
        apex_min=cfg.apex_creature_min,
        apex_max=cfg.apex_creature_max,
    )
    realm_non_unique_creatures = generate_realm_non_unique_creatures(
        world_inputs=world_inputs,
        m0=m0,
        rng=catalog_rng,
        count_per_pair=cfg.realm_non_unique_per_pair,
    )
    endosymbiosis_profiles = build_endosymbiosis_profiles(
        world_id=world_id,
        world_creatures=world_creatures,
        realm_non_unique_creatures=realm_non_unique_creatures,
        unique_realm_entities=seeded.unique_realm_entities,
    )

    root_ep = freeze_emergent_params(
        {
            "world_viability": world_inputs.world_viability,
            "gravity_g": world_inputs.gravity_g,
            "biome_count": len(world_inputs.biomes),
            "viable_biome_count": sum(1 for b in world_inputs.biomes.values() if b.viable_backbones),
            "unique_solvent_count": len(world_inputs.unique_solvents),
            "realm_unique_creature_count": len(seeded.unique_realm_entities),
            "realm_non_unique_creature_count": len(realm_non_unique_creatures),
            "world_creature_count": len(world_creatures),
            "world_apex_creature_count": sum(1 for c in world_creatures if c["creature_category"] == "WORLD_APEX"),
            "world_lower_level_creature_count": sum(1 for c in world_creatures if c["creature_category"] == "WORLD_LOWER_LEVEL"),
            "adoptable_world_creature_count": sum(1 for c in world_creatures if c["adoptable"]),
            "endosymbiosis_profile_count": len(endosymbiosis_profiles),
        }
    )

    result = WorldEvolutionResult(
        schema_version=SCHEMA_VERSION,
        world_id=world_id,
        bias_mode=bias_mode,
        generations_run=generations_run,
        maturity_status=maturity_status,
        species_genes=seeded.species,
        non_unique_realm_entities=seeded.non_unique_realm_entities,
        unique_realm_entities=seeded.unique_realm_entities,
        trophic_lineage_edges=trophic_edges,
        emergent_params=root_ep,
        world_creatures=world_creatures,
        realm_non_unique_creatures=realm_non_unique_creatures,
        endosymbiosis_profiles=endosymbiosis_profiles,
    )

    if cfg.serialize_outputs:
        serialize_world_result(result, output_root=cfg.output_root)

    return result


def resolve_bias_for_world(
    world_id: str,
    explicit_map: dict[str, str] | None = None,
) -> str:
    """Resolve deterministic bias mode per world (earth_prime -> EARTH_STRICT, etc.)."""
    if explicit_map and world_id in explicit_map:
        return explicit_map[world_id]
    if world_id in DEFAULT_WORLD_BIAS_MAP:
        return DEFAULT_WORLD_BIAS_MAP[world_id]
    # Alternate alien bias modes deterministically across alien worlds unless explicitly overridden
    if "silane" in world_id.lower() or "unbiased" in world_id.lower() or "exotic" in world_id.lower():
        return "UNBIASED_ALIEN"
    return "RELATABLE_ALIEN"


def allocate_unique_targets(world_ids: list[str], total_target: int) -> dict[str, int]:
    """Allocate a server-wide unique target evenly across world/realm pairs."""
    ordered = sorted(world_ids)
    if not ordered:
        return {}
    base, remainder = divmod(max(0, int(total_target)), len(ordered))
    return {world_id: base + (1 if idx < remainder else 0) for idx, world_id in enumerate(ordered)}


def run_all_worlds(
    world_bias_map: dict[str, str] | None = None,
    config: EvolutionConfig | None = None,
    m0_adapter: Module0Adapter | None = None,
) -> dict[str, WorldEvolutionResult]:
    """Discover all world directories under outputs/module2 and execute Module 3A across them."""
    cfg = config or EvolutionConfig()
    m2_root = Path(cfg.module2_root)
    if not m2_root.exists():
        raise FileNotFoundError(f"Module 2 outputs directory not found: {m2_root}")

    m0 = m0_adapter or Module0Adapter(
        data_dir=str(cfg.data_dir),
        allow_standalone_contract_fallback=cfg.allow_m0_standalone_fallback,
    )

    world_dirs = sorted(p.name for p in m2_root.iterdir() if p.is_dir())
    results: dict[str, WorldEvolutionResult] = {}
    unique_targets = allocate_unique_targets(world_dirs, cfg.realm_unique_total_target)
    for wid in world_dirs:
        bias = resolve_bias_for_world(wid, world_bias_map)
        results[wid] = run_world_evolution(
            world_id=wid,
            bias_mode=bias,
            config=cfg,
            m0_adapter=m0,
            unique_count=unique_targets[wid],
        )
    return results
