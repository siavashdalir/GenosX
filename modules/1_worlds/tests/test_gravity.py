from __future__ import annotations

import math
import pytest

from module1_world_engine.gravity import (
    GravityUncertainty,
    MissingGravityInputsError,
    calculate_surface_gravity,
    fixed_column_isothermal_profile,
)


def test_surface_gravity_matches_earth_reference_and_inverse_square_scaling():
    earth_g, sigma = calculate_surface_gravity(
        mass_kg=5.9722e24, radius_m=6.371e6
    )
    assert earth_g == pytest.approx(9.8203, rel=2e-3)
    assert sigma is None
    doubled_radius, _ = calculate_surface_gravity(
        mass_kg=5.9722e24, radius_m=2 * 6.371e6
    )
    assert doubled_radius == pytest.approx(earth_g / 4.0)


def test_gravity_uncertainty_uses_mass_and_twice_radius_sensitivity():
    _, sigma = calculate_surface_gravity(
        mass_kg=10.0, radius_m=2.0, mass_sigma_kg=0.2, radius_sigma_m=0.1,
        assume_independent_inputs=True,
    )
    expected_relative = math.sqrt(0.02**2 + 0.10**2)
    gravity, _ = calculate_surface_gravity(mass_kg=10.0, radius_m=2.0)
    assert sigma == pytest.approx(gravity * expected_relative)


def test_fixed_column_hydrostatic_profile_responds_to_gravity_consistently():
    common = dict(
        temperature_k=288.0, mean_molar_mass_kg_mol=0.02897,
        atmospheric_column_mass_kg_m2=10332.0, altitudes_m=(0.0, 1000.0, 10000.0),
    )
    earth = fixed_column_isothermal_profile(
        mass_kg=5.9722e24, radius_m=6.371e6, **common
    )
    heavier = fixed_column_isothermal_profile(
        mass_kg=2 * 5.9722e24, radius_m=6.371e6, **common
    )
    assert heavier.surface_gravity_m_s2 == pytest.approx(2 * earth.surface_gravity_m_s2)
    assert heavier.surface_pressure_pa == pytest.approx(2 * earth.surface_pressure_pa)
    assert heavier.scale_height_m == pytest.approx(earth.scale_height_m / 2)
    assert earth.pressure_by_altitude_pa[0][1] == pytest.approx(earth.surface_pressure_pa)
    assert all(
        earth.pressure_by_altitude_pa[i][1] > earth.pressure_by_altitude_pa[i + 1][1]
        for i in range(2)
    )


def test_fixed_column_profile_uncertainty_is_finite_and_deterministic():
    args = dict(
        mass_kg=5.9722e24, radius_m=6.371e6, temperature_k=288.0,
        mean_molar_mass_kg_mol=0.02897, atmospheric_column_mass_kg_m2=10332.0,
        altitudes_m=(0.0, 1000.0),
        uncertainty=GravityUncertainty(
            mass_sigma_kg=1e22, radius_sigma_m=1000.0,
            temperature_sigma_k=2.0, molar_mass_sigma_kg_mol=1e-5,
            column_mass_sigma_kg_m2=20.0,
            assume_independent_inputs=True,
        ),
    )
    first = fixed_column_isothermal_profile(**args)
    second = fixed_column_isothermal_profile(**args)
    assert first == second
    assert first.gravity_sigma_m_s2 > 0
    assert first.scale_height_sigma_m > 0
    assert first.surface_pressure_sigma_pa > 0
    assert all(math.isfinite(p) and p > 0 for _, p in first.pressure_by_altitude_pa)


@pytest.mark.parametrize("kwargs", [
    {"mass_kg": 0.0, "radius_m": 1.0},
    {"mass_kg": 1.0, "radius_m": 0.0},
    {"mass_kg": 1.0, "radius_m": 1.0, "mass_sigma_kg": -1.0},
])
def test_gravity_rejects_invalid_physical_inputs(kwargs):
    with pytest.raises(ValueError):
        calculate_surface_gravity(**kwargs)


def test_hydrostatic_profile_rejects_negative_altitude_and_unknown_zero_inputs():
    base = dict(
        mass_kg=1.0, radius_m=1.0, temperature_k=300.0,
        mean_molar_mass_kg_mol=0.03, atmospheric_column_mass_kg_m2=100.0,
        altitudes_m=(-1.0,),
    )
    with pytest.raises(ValueError, match="altitudes"):
        fixed_column_isothermal_profile(**base)
    with pytest.raises(ValueError, match="atmospheric_column_mass"):
        fixed_column_isothermal_profile(**{**base, "altitudes_m": (0.0,),
                                            "atmospheric_column_mass_kg_m2": 0.0})


def test_gravity_reports_missing_inputs_without_defaulting_them():
    with pytest.raises(MissingGravityInputsError) as missing_gravity:
        calculate_surface_gravity()
    assert missing_gravity.value.missing_inputs == ("mass_kg", "radius_m")

    with pytest.raises(MissingGravityInputsError) as missing_atmosphere:
        fixed_column_isothermal_profile(
            radius_m=6.371e6, temperature_k=288.0,
            mean_molar_mass_kg_mol=0.02897,
            atmospheric_column_mass_kg_m2=10332.0, altitudes_m=(0.0,),
        )
    assert missing_atmosphere.value.missing_inputs == ("mass_kg",)


def test_gravity_uncertainty_accounts_for_declared_mass_radius_covariance():
    independent, _ = calculate_surface_gravity(
        mass_kg=10.0, radius_m=2.0, mass_sigma_kg=0.2, radius_sigma_m=0.1,
        assume_independent_inputs=True,
    )
    _, independent_sigma = calculate_surface_gravity(
        mass_kg=10.0, radius_m=2.0, mass_sigma_kg=0.2, radius_sigma_m=0.1,
        assume_independent_inputs=True,
    )
    _, correlated_sigma = calculate_surface_gravity(
        mass_kg=10.0, radius_m=2.0, mass_sigma_kg=0.2, radius_sigma_m=0.1,
        mass_radius_covariance_kg_m=0.01,
    )
    assert independent > 0
    assert correlated_sigma < independent_sigma
    with pytest.raises(ValueError, match="covariance bound"):
        calculate_surface_gravity(
            mass_kg=10.0, radius_m=2.0, mass_sigma_kg=0.2, radius_sigma_m=0.1,
            mass_radius_covariance_kg_m=0.03,
        )


def test_hydrostatic_profile_propagates_correlated_uncertainty_by_altitude():
    base = dict(
        mass_kg=5.9722e24, radius_m=6.371e6, temperature_k=288.0,
        mean_molar_mass_kg_mol=0.02897, atmospheric_column_mass_kg_m2=10332.0,
        altitudes_m=(0.0, 1000.0, 10000.0),
    )
    independent = fixed_column_isothermal_profile(
        **base,
        uncertainty=GravityUncertainty(
            mass_sigma_kg=1e22, radius_sigma_m=1000.0,
            temperature_sigma_k=2.0, molar_mass_sigma_kg_mol=1e-5,
            column_mass_sigma_kg_m2=20.0,
            assume_independent_inputs=True,
        ),
    )
    correlated = fixed_column_isothermal_profile(
        **base,
        uncertainty=GravityUncertainty(
            mass_sigma_kg=1e22, radius_sigma_m=1000.0,
            temperature_sigma_k=2.0, molar_mass_sigma_kg_mol=1e-5,
            column_mass_sigma_kg_m2=20.0,
            temperature_molar_mass_covariance_k_kg_mol=1e-5,
            assume_independent_inputs=True,
        ),
    )
    assert correlated.scale_height_sigma_m < independent.scale_height_sigma_m
    assert correlated.pressure_sigma_by_altitude_pa[0][1] == pytest.approx(
        correlated.surface_pressure_sigma_pa
    )
    assert len(correlated.pressure_sigma_by_altitude_pa) == len(base["altitudes_m"])
    assert all(
        math.isfinite(sigma) and sigma >= 0
        for _, sigma in correlated.pressure_sigma_by_altitude_pa
    )
    with pytest.raises(ValueError, match="covariance bound"):
        fixed_column_isothermal_profile(
            **base,
            uncertainty=GravityUncertainty(
                temperature_sigma_k=2.0, molar_mass_sigma_kg_mol=1e-5,
                temperature_molar_mass_covariance_k_kg_mol=3e-5,
            ),
        )



def test_gravity_uncertainty_is_not_reported_as_zero_when_inputs_are_unknown():
    gravity, sigma = calculate_surface_gravity(mass_kg=10.0, radius_m=2.0)
    assert gravity > 0
    assert sigma is None

    profile = fixed_column_isothermal_profile(
        mass_kg=5.9722e24, radius_m=6.371e6, temperature_k=288.0,
        mean_molar_mass_kg_mol=0.02897, atmospheric_column_mass_kg_m2=10332.0,
        altitudes_m=(0.0, 1000.0),
    )
    assert profile.uncertainty_status == "unavailable"
    assert profile.gravity_sigma_m_s2 is None
    assert profile.scale_height_sigma_m is None
    assert profile.surface_pressure_sigma_pa is None
    assert all(value is None for _, value in profile.pressure_sigma_by_altitude_pa)


def test_gravity_uncertainty_marks_partial_inputs_and_requires_explicit_independence():
    profile = fixed_column_isothermal_profile(
        mass_kg=5.9722e24, radius_m=6.371e6, temperature_k=288.0,
        mean_molar_mass_kg_mol=0.02897, atmospheric_column_mass_kg_m2=10332.0,
        altitudes_m=(0.0,),
        uncertainty=GravityUncertainty(mass_sigma_kg=1e22),
    )
    assert profile.uncertainty_status == "partial"
    assert profile.gravity_sigma_m_s2 is None
    assert any("Missing input standard uncertainties" in note for note in profile.uncertainty_notes)

    complete = fixed_column_isothermal_profile(
        mass_kg=5.9722e24, radius_m=6.371e6, temperature_k=288.0,
        mean_molar_mass_kg_mol=0.02897, atmospheric_column_mass_kg_m2=10332.0,
        altitudes_m=(0.0,),
        uncertainty=GravityUncertainty(
            mass_sigma_kg=0.0, radius_sigma_m=0.0, temperature_sigma_k=0.0,
            molar_mass_sigma_kg_mol=0.0, column_mass_sigma_kg_m2=0.0,
            assume_independent_inputs=True,
        ),
    )
    assert complete.uncertainty_status == "assumed_exact"
    assert complete.gravity_sigma_m_s2 == 0.0
    assert complete.surface_pressure_sigma_pa == 0.0
