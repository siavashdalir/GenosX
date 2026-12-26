#!/usr/bin/env python3
"""Verify Module 3A world/realm creature catalogue counts and cross-file joins."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def verify(output_root: Path, expected_unique_total: int, expected_realm_non_unique_per_pair: int,
           lower_min: int, lower_max: int, apex_min: int, apex_max: int) -> dict[str, Any]:
    world_dirs = sorted(p for p in output_root.iterdir() if p.is_dir())
    if not world_dirs:
        raise AssertionError(f"No world output folders found under {output_root}")

    server_unique_ids: list[str] = []
    server_unique_signatures: list[str] = []
    server_non_unique_ids: list[str] = []
    server_world_ids: list[str] = []
    summary: list[dict[str, Any]] = []
    total_world_lower = total_world_apex = total_adoptable = 0
    total_profiles = 0

    for world_dir in world_dirs:
        world_id = world_dir.name
        world_rows = read_csv(world_dir / "world_creatures_registry.csv")
        unique_rows = read_csv(world_dir / "unique_entities_registry.csv")
        realm_non_unique_rows = read_csv(world_dir / "realm_non_unique_creatures_registry.csv")
        snapshot = json.loads((world_dir / "ecosystem_snapshot.json").read_text(encoding="utf-8"))
        endo = json.loads((world_dir / "companion_endosymbiosis_profiles.json").read_text(encoding="utf-8"))

        lower = [r for r in world_rows if r["creature_category"] == "WORLD_LOWER_LEVEL"]
        apex = [r for r in world_rows if r["creature_category"] == "WORLD_APEX"]
        adoptable = [r for r in lower if r["adoptable"].strip().lower() == "true"]
        sterile = snapshot["maturity_status"].get("reason") == "STERILE_PASSTHROUGH_GATE"

        if sterile:
            assert not world_rows and not snapshot["species_genes"], f"{world_id}: sterile world contains physical life"
        else:
            assert lower_min <= len(lower) <= lower_max, f"{world_id}: lower-level count {len(lower)} outside target"
            assert apex_min <= len(apex) <= apex_max, f"{world_id}: apex count {len(apex)} outside target"
            assert all(r["adoptable"].strip().lower() == "false" for r in apex), f"{world_id}: apex creature marked adoptable"

        assert len({r["creature_id"] for r in world_rows}) == len(world_rows), f"{world_id}: duplicate world creature IDs"
        assert len(realm_non_unique_rows) == expected_realm_non_unique_per_pair, f"{world_id}: wrong realm non-unique count"
        assert all(r["repeatable"].strip().lower() == "true" for r in realm_non_unique_rows)
        assert all(r["one_of_one"].strip().lower() == "false" for r in realm_non_unique_rows)
        assert len({r["realm_creature_id"] for r in realm_non_unique_rows}) == len(realm_non_unique_rows)
        assert all(r["single_owner_lock"].strip().lower() == "true" for r in unique_rows)
        assert all(r["rarity_tier"] == "MYTHIC" for r in unique_rows)
        assert all(float(r["power_score"]) >= 0.72 for r in unique_rows)
        assert len({r["unique_id"] for r in unique_rows}) == len(unique_rows)
        assert len({r["ability_signature"] for r in unique_rows}) == len(unique_rows)

        profiles = endo["profiles"]
        assert endo["player_species_category"] == "PHYSICAL_WORLD_SPECIES"
        assert endo["realm_player_species"] is False
        profile_ids = {p["creature_id"] for p in profiles}
        expected_profile_ids = (
            {r["creature_id"] for r in adoptable}
            | {r["realm_creature_id"] for r in realm_non_unique_rows}
            | {r["unique_id"] for r in unique_rows}
        )
        assert profile_ids == expected_profile_ids, f"{world_id}: Endosymbiosis profile joins do not match eligible companions"
        assert len(profiles) == len(expected_profile_ids)
        assert all(p["realm_player_species"] is False for p in profiles)
        assert all(p["player_species_category"] == "PHYSICAL_WORLD_SPECIES" for p in profiles)
        assert all(p.get("autonomous_companion_expression", {}).get("enabled") for p in profiles)
        assert all("active_player_expression" in p and "passive_player_expression" in p for p in profiles)

        # All physical-world creature designs must expose the morphology data needed by the next blueprint stage.
        snap_world_creatures = snapshot["world_creatures"]
        assert len(snap_world_creatures) == len(world_rows)
        assert all(c.get("morphology_blueprint") for c in snap_world_creatures)
        assert all(c["morphology_blueprint"].get("joint_count_estimate") is not None for c in snap_world_creatures)
        assert all(c.get("physical_constraints", {}).get("gravity_g") is not None for c in snap_world_creatures)

        # Repeatable types must be distributed across the realm layers, not concentrated in one layer.
        assert len({r["realm_layer"] for r in realm_non_unique_rows}) >= 5

        server_unique_ids.extend(r["unique_id"] for r in unique_rows)
        server_unique_signatures.extend(r["ability_signature"] for r in unique_rows)
        server_non_unique_ids.extend(r["realm_creature_id"] for r in realm_non_unique_rows)
        server_world_ids.extend(r["creature_id"] for r in world_rows)
        total_world_lower += len(lower)
        total_world_apex += len(apex)
        total_adoptable += len(adoptable)
        total_profiles += len(profiles)

        summary.append({
            "world_id": world_id,
            "world_lower_level_count": len(lower),
            "world_apex_count": len(apex),
            "adoptable_world_creatures": len(adoptable),
            "realm_non_unique_count": len(realm_non_unique_rows),
            "realm_unique_count": len(unique_rows),
            "endosymbiosis_profile_count": len(profiles),
            "realm_non_unique_layer_counts": {
                layer: sum(1 for r in realm_non_unique_rows if r["realm_layer"] == layer)
                for layer in sorted({r["realm_layer"] for r in realm_non_unique_rows})
            },
            "maturity_reason": snapshot["maturity_status"].get("reason"),
            "generations_run": snapshot["generations_run"],
        })

    assert len(server_unique_ids) == expected_unique_total, f"Expected {expected_unique_total} realm uniques, got {len(server_unique_ids)}"
    assert len(set(server_unique_ids)) == len(server_unique_ids), "Duplicate unique IDs across world/realm pairs"
    assert len(set(server_unique_signatures)) == len(server_unique_signatures), "Duplicate realm unique ability signatures"
    assert len(set(server_non_unique_ids)) == len(server_non_unique_ids), "Duplicate realm non-unique IDs across world/realm pairs"
    assert len(set(server_world_ids)) == len(server_world_ids), "Duplicate physical-world creature IDs across pairs"

    return {
        "status": "PASS",
        "world_realm_pairs": len(world_dirs),
        "realm_unique_target": expected_unique_total,
        "realm_unique_actual": len(server_unique_ids),
        "realm_non_unique_per_pair": expected_realm_non_unique_per_pair,
        "realm_non_unique_total": len(server_non_unique_ids),
        "world_lower_level_total": total_world_lower,
        "world_apex_total": total_world_apex,
        "world_creature_total": total_world_lower + total_world_apex,
        "adoptable_world_creatures_total": total_adoptable,
        "endosymbiosis_profiles_total": total_profiles,
        "summary": summary,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path, default=Path("outputs/module3_revised"))
    parser.add_argument("--expected-unique-total", type=int, default=2000)
    parser.add_argument("--realm-non-unique-per-pair", type=int, default=50)
    parser.add_argument("--world-creature-min", type=int, default=350)
    parser.add_argument("--world-creature-max", type=int, default=500)
    parser.add_argument("--apex-min", type=int, default=15)
    parser.add_argument("--apex-max", type=int, default=20)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    result = verify(
        args.output_root,
        args.expected_unique_total,
        args.realm_non_unique_per_pair,
        args.world_creature_min,
        args.world_creature_max,
        args.apex_min,
        args.apex_max,
    )
    rendered = json.dumps(result, indent=2)
    print(rendered)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
