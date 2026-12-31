"""Sizing calculator for a bounded canonical world set plus lightweight sky systems.

This calculator does not generate full planetary worlds. It estimates a catalog
size needed to populate observable sky fields and to support local impactor
reservoir context. Impact rates on the canonical worlds must still be computed
from each target system's own dynamical/impactor model; unrelated stars do not
physically increase the impact rate on a target planet.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
import argparse
import json
from pathlib import Path
from typing import Any

from .pipeline import resolve_external_output_path


@dataclass(frozen=True)
class SizingResult:
    canonical_life_enabled_systems: int
    impact_context_systems: int
    sky_visibility_systems: int
    recommended_total_systems: int
    additional_lightweight_systems: int
    full_world_systems: int
    confidence: str
    assumptions: dict[str, Any]
    caveats: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def calculate_system_requirements(
    canonical_life_enabled_systems: int,
    *,
    visible_systems_per_sky_field: int = 24,
    sky_fields_per_canonical_world: int = 1,
    impact_context_systems_per_world: int = 0,
    minimum_total_systems: int | None = None,
    maximum_total_systems: int = 500,
) -> SizingResult:
    """Return a transparent planning estimate, not a claim of physical necessity.

    Sky requirement is a presentation target: systems_per_field × number of
    independent sky fields. The impact-context input is reserved for systems
    that are dynamically part of a target system (e.g. companions or a
    specifically modelled shared reservoir), not arbitrary background stars.
    """
    integer_inputs = {
        "canonical_life_enabled_systems": canonical_life_enabled_systems,
        "visible_systems_per_sky_field": visible_systems_per_sky_field,
        "sky_fields_per_canonical_world": sky_fields_per_canonical_world,
        "impact_context_systems_per_world": impact_context_systems_per_world,
        "maximum_total_systems": maximum_total_systems,
    }
    for name, value in integer_inputs.items():
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{name} must be an integer")
    if minimum_total_systems is not None and (
        isinstance(minimum_total_systems, bool) or not isinstance(minimum_total_systems, int)
    ):
        raise ValueError("minimum_total_systems must be an integer when provided")
    n = canonical_life_enabled_systems
    if n < 1:
        raise ValueError("canonical_life_enabled_systems must be at least 1")
    if visible_systems_per_sky_field < 1 or sky_fields_per_canonical_world < 1:
        raise ValueError("sky sizing inputs are outside valid ranges")
    if impact_context_systems_per_world < 0:
        raise ValueError("impact context count cannot be negative")
    minimum_total_systems = n if minimum_total_systems is None else minimum_total_systems
    if minimum_total_systems < n or maximum_total_systems < minimum_total_systems:
        raise ValueError("total-system bounds must include canonical systems")

    # Local impact context is a validation/coverage requirement for each
    # canonical system, not a request to synthesize unrelated stars. The game
    # can represent this context as reservoirs and dynamical components within
    # each target system record. It therefore does not inflate catalogue count.
    impact_context = n
    sky_requirement = n * sky_fields_per_canonical_world * visible_systems_per_sky_field
    recommended = max(n, sky_requirement, minimum_total_systems)
    recommended = min(recommended, maximum_total_systems)
    recommended = max(n, recommended)
    additional = recommended - n

    return SizingResult(
        canonical_life_enabled_systems=n,
        impact_context_systems=impact_context,
        sky_visibility_systems=sky_requirement,
        recommended_total_systems=recommended,
        additional_lightweight_systems=additional,
        full_world_systems=n,
        confidence="planning_estimate_not_scientific_occurrence_prediction",
        assumptions={
            "visible_systems_per_sky_field": visible_systems_per_sky_field,
            "sky_fields_per_canonical_world": sky_fields_per_canonical_world,
            "impact_context_systems_per_world": impact_context_systems_per_world,
            "impact_context_is_local_to_each_canonical_system": True,
            "minimum_total_systems": minimum_total_systems,
            "maximum_total_systems": maximum_total_systems,
            "sky_visibility_is_a_game_presentation_target": True,
            "background_systems_do_not_increase_local_impact_flux": True,
        },
        caveats=[
            "Impact histories are target-system-specific; unrelated background stars do not create impacts on canonical planets.",
            "A visually rich sky needs star positions, brightness/color proxies and optional compact orbital summaries, not full planetary-world bundles.",
            "A star count cannot guarantee a beautiful sky without a viewing distance, field of view, limiting magnitude and visual-density target.",
            "This estimate is not an estimate of the number of real stars or planets in a physical galaxy.",
        ],
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--life-enabled-systems", type=int, default=6)
    parser.add_argument("--visible-per-sky-field", type=int, default=24)
    parser.add_argument("--sky-fields-per-world", type=int, default=1)
    parser.add_argument("--impact-context-per-world", type=int, default=0)
    parser.add_argument("--minimum-total", type=int)
    parser.add_argument("--maximum-total", type=int, default=500)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = calculate_system_requirements(
        args.life_enabled_systems,
        visible_systems_per_sky_field=args.visible_per_sky_field,
        sky_fields_per_canonical_world=args.sky_fields_per_world,
        impact_context_systems_per_world=args.impact_context_per_world,
        minimum_total_systems=args.minimum_total,
        maximum_total_systems=args.maximum_total,
    ).to_dict()
    payload = json.dumps(result, indent=2, allow_nan=False) + "\n"
    if args.output:
        destination = resolve_external_output_path(
            Path(__file__).resolve().parents[4], args.output
        )
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
