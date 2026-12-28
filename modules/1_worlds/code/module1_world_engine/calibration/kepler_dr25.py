"""Kepler Q1-Q17 DR25 transit observation operator foundation.

The target-specific DR25 recovery probability is supplied by a separate
completeness-product importer/interpolator. This module applies geometric
transit probability and the supplied conditional recovery probability. The
candidate-reliability value is carried separately as an occurrence-likelihood
weight; it is never multiplied into the physical detection probability.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
from typing import Any, Iterable, Mapping


SOLAR_RADIUS_M = 6.957e8
EARTH_RADIUS_M = 6.371e6
AU_M = 1.495978707e11
KEPLER_DR25_OPERATOR_ID = "kepler_q1_q17_dr25_transit"
KEPLER_DR25_OPERATOR_VERSION = "1.0.0"


def _probability(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be numeric")
    result = float(value)
    if not math.isfinite(result) or not 0.0 <= result <= 1.0:
        raise ValueError(f"{field} must be finite and within [0, 1]")
    return result


def _positive(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be numeric")
    result = float(value)
    if not math.isfinite(result) or result <= 0.0:
        raise ValueError(f"{field} must be finite and positive")
    return result


def circular_geometric_transit_probability(
    *,
    stellar_radius_solar: float,
    planet_radius_earth: float,
    semimajor_axis_au: float,
) -> float:
    """Transit probability for isotropic inclinations and circular orbits.

    The approximation is (R_star + R_planet)/a, capped at unity. Eccentricity,
    argument of periastron and grazing-transit classification are not modeled.
    """
    stellar_radius = _positive(stellar_radius_solar, "stellar_radius_solar")
    planet_radius = _positive(planet_radius_earth, "planet_radius_earth")
    semimajor_axis = _positive(semimajor_axis_au, "semimajor_axis_au")
    ratio = (
        stellar_radius * SOLAR_RADIUS_M + planet_radius * EARTH_RADIUS_M
    ) / (semimajor_axis * AU_M)
    return min(1.0, ratio)


def simulate_kepler_dr25_observations(
    planets: Iterable[Mapping[str, Any]],
    *,
    seed: int,
    data_release: str = "Q1-Q17 DR25",
) -> dict[str, Any]:
    """Simulate detections of known synthetic planets through DR25 recovery inputs.

    Each planet must supply target/planet IDs, host-star radius, planet radius,
    semimajor axis and a DR25 conditional-on-transit recovery probability. The
    probability should be looked up or interpolated from the target-specific
    numerical completeness product using period and radius, and must not
    include the geometric transit probability (which is applied here).

    Optional candidate_reliability is copied only to a detected candidate as a
    separate probability weight. Changing it cannot change whether a transit
    is detected. This function does not simulate false-positive candidates.
    """
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")
    if data_release != "Q1-Q17 DR25":
        raise ValueError("only the explicitly versioned Q1-Q17 DR25 product is supported")

    rng = random.Random(seed)
    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for planet in planets:
        target_id = str(planet.get("target_id", ""))
        planet_id = str(planet.get("planet_id", ""))
        if not target_id or not planet_id or (target_id, planet_id) in seen:
            raise ValueError("target_id and planet_id must be present and unique")
        seen.add((target_id, planet_id))

        stellar_radius = _positive(
            planet.get("stellar_radius_solar"), f"{planet_id}.stellar_radius_solar"
        )
        planet_radius = _positive(
            planet.get("planet_radius_earth"), f"{planet_id}.planet_radius_earth"
        )
        semimajor_axis = _positive(
            planet.get("semimajor_axis_au"), f"{planet_id}.semimajor_axis_au"
        )
        orbital_period = _positive(
            planet.get("orbital_period_days"), f"{planet_id}.orbital_period_days"
        )
        recovery = _probability(
            planet.get("dr25_conditional_recovery_probability"),
            f"{planet_id}.dr25_conditional_recovery_probability",
        )
        reliability_value = planet.get("candidate_reliability")
        reliability = (
            None if reliability_value is None
            else _probability(reliability_value, f"{planet_id}.candidate_reliability")
        )
        geometric = circular_geometric_transit_probability(
            stellar_radius_solar=stellar_radius,
            planet_radius_earth=planet_radius,
            semimajor_axis_au=semimajor_axis,
        )
        detection_probability = geometric * recovery
        detected = rng.random() < detection_probability
        rows.append({
            "target_id": target_id,
            "planet_id": planet_id,
            "stellar_radius_solar": stellar_radius,
            "planet_radius_earth": planet_radius,
            "semimajor_axis_au": semimajor_axis,
            "orbital_period_days": orbital_period,
            "dr25_conditional_recovery_probability": recovery,
            "geometric_transit_probability": geometric,
            "detection_probability": detection_probability,
            "detected": detected,
            "candidate_reliability": reliability if detected else None,
            "reliability_weighted_candidate_count": (
                reliability if detected and reliability is not None else None
            ),
        })

    detected_count = sum(row["detected"] for row in rows)
    payload = {
        "schema_version": "1.0",
        "operator_id": KEPLER_DR25_OPERATOR_ID,
        "operator_version": KEPLER_DR25_OPERATOR_VERSION,
        "data_release": data_release,
        "root_seed": seed,
        "planet_count": len(rows),
        "detected_candidate_count": detected_count,
        "undetected_planet_count": len(rows) - detected_count,
        "reliability_semantics": (
            "candidate_reliability is attached as a separate candidate weight; "
            "it is not included in the detection probability"
        ),
        "targets_and_planets": rows,
        "assumptions": [
            "Orbital orientations are isotropic.",
            "Circular-orbit geometric transit probability is approximated by (R_star + R_planet)/a.",
            "DR25 conditional recovery probability is supplied externally for the specific target, planet radius and orbital period.",
            "The input recovery probability is conditional on a transiting signal; geometric transit probability is applied separately.",
            "Candidate reliability is a separate weighting input and does not change the physical detection draw.",
            "Eccentricity, grazing-transit classification, multi-planet transit interactions and transit timing variations are not modeled.",
            "False-positive candidate generation and vetting confusion are not simulated.",
        ],
        "unmodeled_selection_effects": [
            "Stellar/target sample selection and target eligibility upstream of the DR25 products.",
            "Detailed injection-recovery surface interpolation, MES model and uncertainties in the externally supplied completeness.",
            "Astrophysical false-positive generation and population-level reliability calibration.",
            "Multi-planet signal interactions, transit timing variations and eccentric orbital geometry.",
        ],
        "not_calibration": (
            "This is a DR25-compatible observation-kernel interface, not a download or reproduction of the NASA "
            "completeness/reliability products and not an empirical occurrence-rate result."
        ),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    payload["observation_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return payload


__all__ = [
    "KEPLER_DR25_OPERATOR_ID",
    "KEPLER_DR25_OPERATOR_VERSION",
    "circular_geometric_transit_probability",
    "simulate_kepler_dr25_observations",
]
