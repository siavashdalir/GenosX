"""Deterministic tailoring loadout & fur-compression evaluator for Module 7 alignment."""

from __future__ import annotations

from .models_0f import GarmentLoadoutMetrics, RegistrySnapshot0F


def evaluate_tailored_garment(
    snapshot: RegistrySnapshot0F,
    material_id: str,
    component_ids: tuple[str, ...],
    grooming_state: str = "PUFFED",
    hero_archetype_id: str = "Humanoid",
) -> GarmentLoadoutMetrics:
    """Evaluate coverage, armor/flexibility tradeoff, and fur compression under Module 7 rules."""
    if material_id not in snapshot.materials:
        raise ValueError(f"Unknown tailoring material_id: {material_id}")
    if grooming_state not in snapshot.fur_grooming_profiles:
        raise ValueError(f"Unknown fur grooming_state: {grooming_state}")

    mat = snapshot.materials[material_id]
    groom = snapshot.fur_grooming_profiles[grooming_state]

    coverage = 0.0
    for cid in component_ids:
        if cid not in snapshot.components:
            raise ValueError(f"Unknown tailoring component_id: {cid}")
        comp = snapshot.components[cid]
        if hero_archetype_id not in comp.compatible_hero_archetypes:
            raise ValueError(
                f"Component {cid} incompatible with hero archetype {hero_archetype_id}"
            )
        coverage += comp.coverage_fraction
    coverage = min(1.0, coverage)

    eff_armor = mat.armor_rating * coverage
    eff_flex = max(0.1, 1.0 - (1.0 - mat.flexibility_retention) * coverage)
    # Tighter/heavier coverage compresses fur along covered regions
    eff_fur_vol = groom.fur_volume_scale * (
        1.0 - coverage * (1.0 - groom.armor_compression_factor)
    )
    eff_insul = min(
        1.5,
        (mat.thermal_insulation * coverage + 0.35 * (1.0 - coverage))
        * groom.insulation_multiplier,
    )

    return GarmentLoadoutMetrics(
        material_id=material_id,
        grooming_state=grooming_state,
        total_coverage=round(coverage, 4),
        effective_armor=round(eff_armor, 4),
        effective_flexibility=round(eff_flex, 4),
        effective_fur_volume_scale=round(eff_fur_vol, 4),
        effective_insulation=round(eff_insul, 4),
    )
