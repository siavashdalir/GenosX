from __future__ import annotations

from pathlib import Path
import sys

import pytest

from module1_world_engine.ensemble_sizing import calculate_system_requirements


def test_six_canonical_worlds_size_sky_catalog_separately_from_full_worlds():
    result = calculate_system_requirements(6)
    assert result.full_world_systems == 6
    assert result.sky_visibility_systems == 144
    assert result.recommended_total_systems == 144
    assert result.additional_lightweight_systems == 138


def test_impact_context_does_not_count_unrelated_background_stars():
    result = calculate_system_requirements(6, visible_systems_per_sky_field=10)
    assert result.impact_context_systems == 6
    assert result.recommended_total_systems == 60


def test_impact_context_alone_does_not_inflate_unrelated_catalogue():
    result = calculate_system_requirements(
        6,
        visible_systems_per_sky_field=1,
        impact_context_systems_per_world=2,
    )
    assert result.impact_context_systems == 6
    assert result.recommended_total_systems == 6


def test_explicit_local_dynamical_context_can_increase_impact_context():
    result = calculate_system_requirements(
        6, visible_systems_per_sky_field=10, impact_context_systems_per_world=2
    )
    assert result.impact_context_systems == 6
    assert result.recommended_total_systems == 60


@pytest.mark.parametrize("n", [0, -1])
def test_invalid_canonical_world_count_fails(n):
    with pytest.raises(ValueError):
        calculate_system_requirements(n)


def test_sky_count_is_capped_without_reducing_canonical_world_count():
    result = calculate_system_requirements(
        6, visible_systems_per_sky_field=1000, maximum_total_systems=80
    )
    assert result.recommended_total_systems == 80
    assert result.full_world_systems == 6


@pytest.mark.parametrize("value", [True, 6.0, "6"])
def test_sizing_rejects_non_integer_canonical_counts(value):
    with pytest.raises(ValueError, match="must be an integer"):
        calculate_system_requirements(value)


def test_sizing_rejects_boolean_and_non_integer_bounds():
    with pytest.raises(ValueError, match="visible_systems_per_sky_field must be an integer"):
        calculate_system_requirements(6, visible_systems_per_sky_field=True)
    with pytest.raises(ValueError, match="maximum_total_systems must be an integer"):
        calculate_system_requirements(6, maximum_total_systems=144.0)



def test_sizing_cli_rejects_output_inside_source_checkout(monkeypatch):
    from module1_world_engine import ensemble_sizing

    repository = Path(__file__).resolve().parents[3]
    output = repository / "outputs" / "blocked-sizing-result.json"
    monkeypatch.setattr(
        sys,
        "argv",
        ["genosx-ensemble-sizing", "--output", str(output)],
    )
    with pytest.raises(ValueError, match="outside the GenosX source checkout"):
        ensemble_sizing.main()
    assert not output.exists()
