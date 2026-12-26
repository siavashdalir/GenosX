"""CLI test-runner executing Module 3A across Module 2's 6 worlds and summarizing outputs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from module3_evolution_engine.engine import (
    EvolutionConfig,
    allocate_unique_targets,
    resolve_bias_for_world,
    run_world_evolution,
)
from module3_evolution_engine.m0_adapter import Module0Adapter


def parse_bias_overrides(items: list[str]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for item in items:
        if "=" not in item:
            raise ValueError(f"Invalid --bias-override {item!r}; expected world_id=BIAS_MODE")
        wid, bias = item.split("=", 1)
        mapping[wid.strip()] = bias.strip()
    return mapping


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Module 3A across Module 2 worlds.")
    parser.add_argument("--data-dir", default="data", help="Module 0 data directory")
    parser.add_argument("--module1-root", default="outputs/module1", help="Module 1 outputs root")
    parser.add_argument("--module2-root", default="outputs/module2", help="Module 2 outputs root")
    parser.add_argument("--output-root", default="outputs/module3", help="Module 3 outputs root")
    parser.add_argument("--max-generations", type=int, default=96, help="Dynamic maturity safety generation cap")
    parser.add_argument("--world-creature-min", type=int, default=350)
    parser.add_argument("--world-creature-max", type=int, default=500)
    parser.add_argument("--apex-creature-min", type=int, default=15)
    parser.add_argument("--apex-creature-max", type=int, default=20)
    parser.add_argument("--realm-non-unique-per-pair", type=int, default=50)
    parser.add_argument("--realm-unique-total", type=int, default=2000, help="Server-wide target allocated across supplied world/realm pairs")
    parser.add_argument(
        "--worlds",
        nargs="*",
        default=None,
        help="Optional explicit world_id list (defaults to discovering all directories under --module2-root)",
    )
    parser.add_argument(
        "--bias-override",
        action="append",
        default=[],
        help="Optional per-world bias override, e.g. --bias-override cryogenic_silane=UNBIASED_ALIEN",
    )
    parser.add_argument(
        "--strict-m0",
        action="store_true",
        help="Require live module0_registry package without standalone contract fallback",
    )
    args = parser.parse_args()

    overrides = parse_bias_overrides(args.bias_override)
    m2_root = Path(args.module2_root)
    world_ids = args.worlds or sorted(p.name for p in m2_root.iterdir() if p.is_dir())

    cfg = EvolutionConfig(
        data_dir=args.data_dir,
        module1_root=args.module1_root,
        module2_root=args.module2_root,
        output_root=args.output_root,
        max_generations=args.max_generations,
        serialize_outputs=True,
        allow_m0_standalone_fallback=not args.strict_m0,
        world_creature_min=args.world_creature_min,
        world_creature_max=args.world_creature_max,
        apex_creature_min=args.apex_creature_min,
        apex_creature_max=args.apex_creature_max,
        realm_non_unique_per_pair=args.realm_non_unique_per_pair,
        realm_unique_total_target=args.realm_unique_total,
    )
    m0 = Module0Adapter(
        data_dir=args.data_dir,
        allow_standalone_contract_fallback=not args.strict_m0,
    )

    unique_targets = allocate_unique_targets(world_ids, args.realm_unique_total)
    summary = []
    for wid in world_ids:
        bias = resolve_bias_for_world(wid, overrides)
        res = run_world_evolution(
            world_id=wid,
            bias_mode=bias,
            config=cfg,
            m0_adapter=m0,
            unique_count=unique_targets[wid],
        )
        summary.append(
            {
                "world_id": res.world_id,
                "bias_mode": res.bias_mode,
                "generations_run": res.generations_run,
                "species_count": len(res.species_genes),
                "active_species_count": sum(1 for s in res.species_genes if not s.extinct),
                "non_unique_realm_count": len(res.non_unique_realm_entities),
                "unique_realm_count": len(res.unique_realm_entities),
                "world_lower_level_creature_count": sum(1 for c in res.world_creatures if c["creature_category"] == "WORLD_LOWER_LEVEL"),
                "world_apex_creature_count": sum(1 for c in res.world_creatures if c["creature_category"] == "WORLD_APEX"),
                "adoptable_world_creature_count": sum(1 for c in res.world_creatures if c["adoptable"]),
                "realm_non_unique_creature_count": len(res.realm_non_unique_creatures),
                "endosymbiosis_profile_count": len(res.endosymbiosis_profiles),
                "trophic_edge_count": len(res.trophic_lineage_edges),
                "maturity_status": res.maturity_status,
            }
        )

    print(json.dumps({
        "worlds_processed": len(summary),
        "server_wide_realm_unique_target": args.realm_unique_total,
        "allocated_realm_unique_total": sum(x["unique_realm_count"] for x in summary),
        "realm_non_unique_total": sum(x["realm_non_unique_creature_count"] for x in summary),
        "world_creature_total": sum(x["world_lower_level_creature_count"] + x["world_apex_creature_count"] for x in summary),
        "summary": summary,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
