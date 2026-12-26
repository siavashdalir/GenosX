from __future__ import annotations

import argparse
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .adapters_m0 import Module0Adapter
from .adapters_m1 import Module1BundleAdapter
from .backbone_solver import MigrationChemistryDeltaSolver, PhysicalBackboneAndBiomechanicsSolver
from .config import Module2Config
from .guardrails import sanitize_and_freeze_emergent_params
from .models import BiomeChemistryProfile, Module1WorldBundle, WorldRealmPair
from .realm_solver import StratifiedCoupledRealmSolver
from .serializers import serialize_module2_outputs
from .unique_solvent_combinator import UniqueExoticSolventCombinator


class Module2Pipeline:
    """
    Orchestrates Module 2 execution following the validated Turn 1 state machine:
      uninitialized -> inputs_validated -> (sterile_passthrough_active | solving_biome_backbones
      -> solving_migration_deltas) -> solving_stratified_realms -> synthesizing_unique_solvents
      -> serializing_outputs -> completed
    """

    def __init__(
        self,
        m0_adapter: Module0Adapter,
        config: Module2Config | None = None,
    ) -> None:
        self.cfg = config or Module2Config()
        self.m0 = m0_adapter
        self.m1_adapter = Module1BundleAdapter(
            max_depth=self.cfg.emergent_max_depth,
            max_bytes=self.cfg.emergent_max_bytes,
        )
        self.backbone_solver = PhysicalBackboneAndBiomechanicsSolver(self.m0, self.cfg)
        self.migration_solver = MigrationChemistryDeltaSolver(self.cfg)
        self.realm_solver = StratifiedCoupledRealmSolver(self.m0, self.cfg)
        self.unique_combinator = UniqueExoticSolventCombinator(self.m0, self.cfg)

    def solve_bundle(self, bundle: Module1WorldBundle) -> WorldRealmPair:
        if bundle.world_viability == "STERILE_WORLD":
            biome_chemistries = tuple(
                BiomeChemistryProfile(
                    biome_id=b.biome_id,
                    viable_backbones=(),
                    emergent_params=sanitize_and_freeze_emergent_params(
                        {**dict(b.emergent_params), "sterile_gate_active": True},
                        mandatory_keys=("sterile_gate_active",),
                        max_depth=self.cfg.emergent_max_depth,
                        max_bytes=self.cfg.emergent_max_bytes,
                    ),
                )
                for b in bundle.biomes
            )
            migration_deltas = ()
        else:
            biome_chemistries = self.backbone_solver.solve_all_biomes(bundle)
            migration_deltas = self.migration_solver.compute_deltas(bundle, biome_chemistries)

        realm_layers = self.realm_solver.solve_realm_layers(bundle)
        unique_solvents = self.unique_combinator.synthesize_unique_solvents(bundle, realm_layers)

        total_viable = sum(len(prof.viable_backbones) for prof in biome_chemistries)
        unique_polymers = sorted(
            {entry.polymer_id for prof in biome_chemistries for entry in prof.viable_backbones}
        )
        unique_solvents_used = sorted(
            {entry.solvent_id for prof in biome_chemistries for entry in prof.viable_backbones}
        )

        world_emergent = sanitize_and_freeze_emergent_params(
            {
                **dict(bundle.emergent_params),
                "module0_fallback_active": bool(self.m0.any_fallback or bundle.module0_fallback_active),
                "sterile_world_passthrough": bundle.world_viability == "STERILE_WORLD",
                "total_viable_backbone_pairs": total_viable,
                "distinct_polymers": unique_polymers,
                "distinct_solvents": unique_solvents_used,
                "unique_pocket_recipe_count": len(unique_solvents),
            },
            mandatory_keys=(
                "sterile_world_passthrough",
                "total_viable_backbone_pairs",
                "unique_pocket_recipe_count",
            ),
            max_depth=self.cfg.emergent_max_depth,
            max_bytes=self.cfg.emergent_max_bytes,
        )

        return WorldRealmPair(
            schema_version=self.cfg.schema_version,
            world_id=bundle.world_id,
            seed=bundle.seed,
            world_viability=bundle.world_viability,
            biome_chemistries=biome_chemistries,
            migration_chemistry_deltas=migration_deltas,
            realm_layers=realm_layers,
            unique_solvents=unique_solvents,
            emergent_params=world_emergent,
        )

    def run(
        self,
        module1_world_dir: str | Path,
        output_world_dir: str | Path,
    ) -> tuple[WorldRealmPair, dict[str, Path]]:
        bundle = self.m1_adapter.load_bundle(module1_world_dir)
        pair = self.solve_bundle(bundle)
        written_files = serialize_module2_outputs(pair, output_world_dir)
        return pair, written_files


def run_module2_for_world(
    world_id: str,
    *,
    data_dir: str = "data",
    module1_root: str | Path = "outputs/module1",
    module2_root: str | Path = "outputs/module2",
    snapshot: Any | None = None,
    evaluators: Mapping[str, Any] | None = None,
    config: Module2Config | None = None,
) -> tuple[WorldRealmPair, dict[str, Path]]:
    m0 = Module0Adapter(snapshot=snapshot, data_dir=data_dir, strict=False, evaluators=evaluators)
    pipeline = Module2Pipeline(m0, config=config)
    return pipeline.run(
        Path(module1_root) / world_id,
        Path(module2_root) / world_id,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="module2_chemistry_realm",
        description="Module 2: Chemical Backbone Solver & Coupled Realm/Unique Solvent Pairer",
    )
    parser.add_argument("--world-id", required=True, help="World ID directory inside outputs/module1/")
    parser.add_argument("--data-dir", default="data", help="Module 0 data directory")
    parser.add_argument("--module1-root", default="outputs/module1", help="Input Module 1 root directory")
    parser.add_argument("--module2-root", default="outputs/module2", help="Output Module 2 root directory")
    args = parser.parse_args(argv)

    pair, files = run_module2_for_world(
        args.world_id,
        data_dir=args.data_dir,
        module1_root=args.module1_root,
        module2_root=args.module2_root,
    )
    print(
        f"[Module2] world={pair.world_id} viability={pair.world_viability} "
        f"biomes={len(pair.biome_chemistries)} unique_solvents={len(pair.unique_solvents)} "
        f"outputs={list(files.keys())}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
