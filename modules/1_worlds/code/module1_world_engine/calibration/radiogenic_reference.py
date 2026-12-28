"""Earth-reference long-lived radionuclide heating benchmark.

This is a calibration reference, not a production planetary heat-source model.
It back-extrapolates published present-day bulk-silicate-Earth isotope powers
using their individual isotope half-lives. It omits short-lived nuclides,
including 26Al, and does not provide reservoir-specific or covariance-aware
uncertainty propagation.
"""
from __future__ import annotations

from dataclasses import dataclass
import math


EARTH_REFERENCE_AGE_MYR = 4567.0
SOURCE_DOI = "10.1029/2019GC008865"

# Present-day BSE isotope power (W) and half-life (Ga), from
# McDonough, Sramek & Wipperfurth (2020), Table 3.
_LONG_LIVED_REFERENCE = (
    ("U238", 4.4683, 7.619e12),
    ("U235", 0.70348, 3.27e11),
    ("Th232", 14.1, 7.979e12),
    ("K40", 1.262, 3.83e12),
    ("Rb87", 49.61, 2.77e10),
    ("Sm147", 106.3, 7.56e10),
)


@dataclass(frozen=True, slots=True)
class EarthReferenceRadiogenicPower:
    """Long-lived isotope heat powers for the reference BSE composition."""

    age_myr_before_present: float
    isotope_power_w: tuple[tuple[str, float], ...]
    total_power_w: float
    source_doi: str = SOURCE_DOI
    inventory_scope: str = "reference_bulk_silicate_earth_long_lived_nuclides_only"
    uncertainty_scope: str = (
        "central reference values only; published abundance uncertainties and "
        "correlations are not propagated"
    )

    def as_dict(self) -> dict[str, object]:
        return {
            "age_myr_before_present": self.age_myr_before_present,
            "isotope_power_w": dict(self.isotope_power_w),
            "total_power_w": self.total_power_w,
            "source_doi": self.source_doi,
            "inventory_scope": self.inventory_scope,
            "uncertainty_scope": self.uncertainty_scope,
        }


def earth_reference_long_lived_radiogenic_power(
    age_myr_before_present: float,
) -> EarthReferenceRadiogenicPower:
    """Back-extrapolate the reference BSE long-lived isotope powers.

    For isotope i:
        P_i(t) = P_i(now) * exp(ln(2) * t / t_half,i)

    Age is measured before present and is bounded by the approximate solar-
    system age. The result is not an estimate for arbitrary planets, a core
    inventory, or an early accretion/magma-ocean thermal model. Short-lived
    nuclides (especially 26Al) are intentionally excluded.
    """
    if isinstance(age_myr_before_present, bool):
        raise ValueError("age_myr_before_present must be a finite number")
    try:
        age = float(age_myr_before_present)
    except (TypeError, ValueError) as exc:
        raise ValueError("age_myr_before_present must be a finite number") from exc
    if not math.isfinite(age) or not 0.0 <= age <= EARTH_REFERENCE_AGE_MYR:
        raise ValueError(
            f"age_myr_before_present must be finite and within 0..{EARTH_REFERENCE_AGE_MYR:g} Myr"
        )

    isotope_powers = tuple(
        (
            isotope,
            present_power_w
            * math.exp(math.log(2.0) * age / (half_life_ga * 1000.0)),
        )
        for isotope, half_life_ga, present_power_w in _LONG_LIVED_REFERENCE
    )
    total_power = math.fsum(power for _, power in isotope_powers)
    return EarthReferenceRadiogenicPower(
        age_myr_before_present=age,
        isotope_power_w=isotope_powers,
        total_power_w=total_power,
    )
