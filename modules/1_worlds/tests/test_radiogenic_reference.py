from __future__ import annotations

import math

import pytest

from module1_world_engine.calibration.radiogenic_reference import (
    EARTH_REFERENCE_AGE_MYR,
    earth_reference_long_lived_radiogenic_power,
)


def test_earth_reference_long_lived_power_reproduces_present_day_bse_table():
    result = earth_reference_long_lived_radiogenic_power(0.0)
    powers = dict(result.isotope_power_w)

    assert set(powers) == {"U238", "U235", "Th232", "K40", "Rb87", "Sm147"}
    assert powers["U238"] == pytest.approx(7.619e12)
    assert powers["U235"] == pytest.approx(3.27e11)
    assert powers["Th232"] == pytest.approx(7.979e12)
    assert powers["K40"] == pytest.approx(3.83e12)
    assert powers["Rb87"] == pytest.approx(2.77e10)
    assert powers["Sm147"] == pytest.approx(7.56e10)
    assert result.total_power_w == pytest.approx(19.8583e12)
    assert result.inventory_scope == "reference_bulk_silicate_earth_long_lived_nuclides_only"


def test_earth_reference_long_lived_power_back_extrapolates_isotopes_independently():
    present = earth_reference_long_lived_radiogenic_power(0.0)
    formation = earth_reference_long_lived_radiogenic_power(EARTH_REFERENCE_AGE_MYR)

    assert formation.total_power_w / 1.0e12 == pytest.approx(102.05376, rel=2e-6)
    present_by_isotope = dict(present.isotope_power_w)
    formation_by_isotope = dict(formation.isotope_power_w)

    assert formation_by_isotope["U235"] / present_by_isotope["U235"] > (
        formation_by_isotope["U238"] / present_by_isotope["U238"]
    )
    assert all(
        formation_by_isotope[name] > present_by_isotope[name]
        for name in present_by_isotope
    )
    assert math.isclose(
        formation.total_power_w,
        math.fsum(formation_by_isotope.values()),
        rel_tol=1e-14,
    )


@pytest.mark.parametrize("age", [-1.0, float("nan"), float("inf"), 4568.0, True, "bad"])
def test_earth_reference_long_lived_power_rejects_invalid_age(age):
    with pytest.raises(ValueError, match="age_myr_before_present"):
        earth_reference_long_lived_radiogenic_power(age)
