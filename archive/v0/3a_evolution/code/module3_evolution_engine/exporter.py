"""Section C: World-scoped JSON and CSV exporters for Module 3A."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from module3_evolution_engine.guards import thaw_emergent_params, validate_emergent_params
from module3_evolution_engine.models import WorldEvolutionResult

SPECIES_CSV_COLUMNS: tuple[str, ...] = (
    "world_id",
    "species_id",
    "home_biome_id",
    "adapted_biomes_pipe",
    "polymer_id",
    "solvent_id",
    "complexity_tier",
    "trophic_role",
    "locomotion_mode",
    "symmetry_hint",
    "composite_purity",
    "tech_capable_flag",
    "passive_domains_pipe",
)

REALM_CSV_COLUMNS: tuple[str, ...] = (
    "world_id",
    "entity_id",
    "family_id",
    "realm_level",
    "purity_score",
    "bleed_affinity",
    "primary_primitive_id",
)

UNIQUE_CSV_COLUMNS: tuple[str, ...] = (
    "world_id",
    "unique_id",
    "solvent_id",
    "pocket_id",
    "biome_id",
    "realm_level",
    "recipe_hash",
    "primary_exotic_primitive_id",
    "mini_biome_archetype",
    "capture_chain_pipe",
    "instance_niche_id",
    "power_score",
    "rarity_tier",
    "ability_signature",
    "adoption_policy",
    "single_owner_lock",
)

WORLD_CREATURE_CSV_COLUMNS: tuple[str, ...] = (
    "world_id",
    "creature_id",
    "source_lineage_id",
    "home_biome_id",
    "polymer_id",
    "solvent_id",
    "creature_category",
    "creature_tier",
    "trophic_role",
    "rarity",
    "encounter_probability_per_1000",
    "population_estimate",
    "mass_kg",
    "locomotion_mode",
    "adoptable",
    "endosymbiosis_affinity",
)

REALM_NON_UNIQUE_CREATURE_CSV_COLUMNS: tuple[str, ...] = (
    "world_id",
    "realm_creature_id",
    "family_id",
    "realm_layer",
    "power_tier",
    "power_score",
    "rarity",
    "encounter_weight",
    "repeatable",
    "one_of_one",
    "ability_acquisition_policy",
    "adoption_eligible",
    "primary_exotic_primitive_id",
)

TROPHIC_CSV_COLUMNS: tuple[str, ...] = (
    "world_id",
    "generation",
    "interaction_mode",
    "initiator_id",
    "target_id",
    "outcome",
    "inherited_node_or_ability",
    "purity_delta",
)


def serialize_world_result(
    result: WorldEvolutionResult,
    output_root: Path | str = Path("outputs/module3"),
) -> dict[str, Path]:
    """Validate emergent_params and serialize ecosystem_snapshot.json + 4 CSV tables."""
    out_dir = Path(output_root) / result.world_id
    out_dir.mkdir(parents=True, exist_ok=True)

    # Validate frozen emergent_params prior to writing
    validated_root_ep = validate_emergent_params(result.emergent_params)
    for sp in result.species_genes:
        validate_emergent_params(sp.emergent_params)
    for re_ent in result.non_unique_realm_entities:
        validate_emergent_params(re_ent.emergent_params)
    for uq_ent in result.unique_realm_entities:
        validate_emergent_params(uq_ent.emergent_params)

    snapshot_payload: dict[str, Any] = {
        "schema_version": result.schema_version,
        "world_id": result.world_id,
        "bias_mode": result.bias_mode,
        "generations_run": int(result.generations_run),
        "maturity_status": dict(result.maturity_status),
        "species_genes": [sp.to_dict() for sp in result.species_genes],
        "non_unique_realm_entities": [ent.to_dict() for ent in result.non_unique_realm_entities],
        "unique_realm_entities": [uq.to_dict() for uq in result.unique_realm_entities],
        "world_creatures": result.world_creatures,
        "realm_non_unique_creatures": result.realm_non_unique_creatures,
        "endosymbiosis_profiles": result.endosymbiosis_profiles,
        "emergent_params": thaw_emergent_params(validated_root_ep),
    }

    snapshot_path = out_dir / "ecosystem_snapshot.json"
    with snapshot_path.open("w", encoding="utf-8") as fh:
        json.dump(snapshot_payload, fh, indent=2, sort_keys=False, allow_nan=False)

    # 1. species_registry.csv
    species_csv_path = out_dir / "species_registry.csv"
    with species_csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(SPECIES_CSV_COLUMNS))
        writer.writeheader()
        for sp in result.species_genes:
            writer.writerow(
                {
                    "world_id": result.world_id,
                    "species_id": sp.species_id,
                    "home_biome_id": sp.home_biome_id,
                    "adapted_biomes_pipe": "|".join(sp.adapted_biome_ids),
                    "polymer_id": sp.polymer_id,
                    "solvent_id": sp.solvent_id,
                    "complexity_tier": sp.complexity_tier,
                    "trophic_role": sp.trophic_role,
                    "locomotion_mode": sp.locomotion_mode,
                    "symmetry_hint": sp.symmetry_hint,
                    "composite_purity": f"{sp.composite_purity:.6f}",
                    "tech_capable_flag": str(bool(sp.tech_capable_flag)).lower(),
                    "passive_domains_pipe": "|".join(sp.passive_utility_domain),
                }
            )

    # 2. realm_entities_registry.csv
    realm_csv_path = out_dir / "realm_entities_registry.csv"
    with realm_csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(REALM_CSV_COLUMNS))
        writer.writeheader()
        for ent in result.non_unique_realm_entities:
            writer.writerow(
                {
                    "world_id": result.world_id,
                    "entity_id": ent.entity_id,
                    "family_id": ent.family_id,
                    "realm_level": ent.realm_level,
                    "purity_score": f"{ent.purity_score:.6f}",
                    "bleed_affinity": f"{ent.bleed_affinity:.6f}",
                    "primary_primitive_id": ent.primary_primitive_id,
                }
            )

    # 3. unique_entities_registry.csv
    unique_csv_path = out_dir / "unique_entities_registry.csv"
    with unique_csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(UNIQUE_CSV_COLUMNS))
        writer.writeheader()
        for uq in result.unique_realm_entities:
            capture_pipe = "|".join(
                f"{step.minigame_template_id}:{step.vulnerability_axis}"
                for step in uq.capture_puzzle_chain
            )
            writer.writerow(
                {
                    "world_id": result.world_id,
                    "unique_id": uq.unique_id,
                    "solvent_id": uq.solvent_id,
                    "pocket_id": uq.pocket_id,
                    "biome_id": uq.biome_id,
                    "realm_level": uq.realm_level,
                    "recipe_hash": uq.recipe_hash,
                    "primary_exotic_primitive_id": uq.primary_exotic_primitive_id,
                    "mini_biome_archetype": uq.mini_biome_spec.get("mini_biome_archetype", ""),
                    "capture_chain_pipe": capture_pipe,
                    "instance_niche_id": uq.instance_niche_id,
                    "power_score": f"{uq.power_score:.6f}",
                    "rarity_tier": uq.rarity_tier,
                    "ability_signature": uq.ability_signature,
                    "adoption_policy": uq.adoption_policy,
                    "single_owner_lock": str(bool(uq.single_owner_lock)).lower(),
                }
            )

    # 4. World creature catalogue (procedural biological/gameplay blueprints).
    world_creature_csv_path = out_dir / "world_creatures_registry.csv"
    with world_creature_csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(WORLD_CREATURE_CSV_COLUMNS))
        writer.writeheader()
        for creature in result.world_creatures:
            writer.writerow({key: creature.get(key, "") for key in WORLD_CREATURE_CSV_COLUMNS})

    # 5. Repeatable realm-creature catalogue, separate from realm layer entities.
    realm_non_unique_csv_path = out_dir / "realm_non_unique_creatures_registry.csv"
    with realm_non_unique_csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(REALM_NON_UNIQUE_CREATURE_CSV_COLUMNS))
        writer.writeheader()
        for creature in result.realm_non_unique_creatures:
            writer.writerow({key: creature.get(key, "") for key in REALM_NON_UNIQUE_CREATURE_CSV_COLUMNS})

    # 6. Detailed Endosymbiosis / companion behavior contract.
    endosymbiosis_path = out_dir / "companion_endosymbiosis_profiles.json"
    with endosymbiosis_path.open("w", encoding="utf-8") as fh:
        json.dump(
            {
                "schema_version": "1.1",
                "world_id": result.world_id,
                "player_species_category": "PHYSICAL_WORLD_SPECIES",
                "realm_player_species": False,
                "profiles": result.endosymbiosis_profiles,
            },
            fh,
            indent=2,
            allow_nan=False,
        )

    # 7. trophic_lineage_edges.csv
    edges_csv_path = out_dir / "trophic_lineage_edges.csv"
    with edges_csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(TROPHIC_CSV_COLUMNS))
        writer.writeheader()
        for edge in result.trophic_lineage_edges:
            writer.writerow(
                {
                    "world_id": result.world_id,
                    "generation": edge.generation,
                    "interaction_mode": edge.interaction_mode,
                    "initiator_id": edge.initiator_id,
                    "target_id": edge.target_id,
                    "outcome": edge.outcome,
                    "inherited_node_or_ability": edge.inherited_node_or_ability,
                    "purity_delta": f"{edge.purity_delta:.6f}",
                }
            )

    return {
        "ecosystem_snapshot": snapshot_path,
        "species_registry": species_csv_path,
        "realm_entities_registry": realm_csv_path,
        "unique_entities_registry": unique_csv_path,
        "trophic_lineage_edges": edges_csv_path,
        "world_creatures_registry": world_creature_csv_path,
        "realm_non_unique_creatures_registry": realm_non_unique_csv_path,
        "companion_endosymbiosis_profiles": endosymbiosis_path,
    }
