"""Kepler Q1-Q17 DR25 transit observation operator foundation.

The target-specific DR25 pipeline-completeness value is supplied by a separate
completeness-product importer/interpolator. This module applies geometric
transit probability and the supplied conditional pipeline-completeness value. The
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
    """Simulate known synthetic planets through an externally prepared DR25 contour.

    Each row must supply the target-specific per-target pipeline-completeness
    contour at the given orbital period and planet radius. That contour is the
    product of the official window-function, one-sigma-depth and pipeline
    detection-efficiency model; it excludes geometric transit probability.
    The SHA-256 digest binds the probability to a separate source manifest.

    An optional candidate_reliability_probability is accepted only with a
    declared source and is carried as a separate candidate weight. It is not
    computed by this operator and cannot change whether a transit is detected.
    False-positive candidate generation is not simulated.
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
        completeness_model_id = planet.get("completeness_model_id")
        if not isinstance(completeness_model_id, str) or not completeness_model_id.strip():
            raise ValueError(f"{planet_id}.completeness_model_id must be a non-empty string")
        completeness_manifest_sha256 = planet.get("completeness_input_manifest_sha256")
        if (
            not isinstance(completeness_manifest_sha256, str)
            or len(completeness_manifest_sha256) != 64
            or any(char not in "0123456789abcdef" for char in completeness_manifest_sha256)
        ):
            raise ValueError(
                f"{planet_id}.completeness_input_manifest_sha256 must be a lowercase SHA-256 digest"
            )
        pipeline_completeness = _probability(
            planet.get("dr25_pipeline_completeness_probability"),
            f"{planet_id}.dr25_pipeline_completeness_probability",
        )
        reliability_value = planet.get("candidate_reliability_probability")
        reliability_source = planet.get("candidate_reliability_source")
        if reliability_value is None:
            if reliability_source not in (None, ""):
                raise ValueError(
                    f"{planet_id}.candidate_reliability_source requires a reliability probability"
                )
            reliability_source = None
            reliability = None
        else:
            reliability = _probability(
                reliability_value, f"{planet_id}.candidate_reliability_probability"
            )
            if not isinstance(reliability_source, str) or not reliability_source.strip():
                raise ValueError(
                    f"{planet_id}.candidate_reliability_source must identify the source of its probability"
                )
        geometric = circular_geometric_transit_probability(
            stellar_radius_solar=stellar_radius,
            planet_radius_earth=planet_radius,
            semimajor_axis_au=semimajor_axis,
        )
        detection_probability = geometric * pipeline_completeness
        detected = rng.random() < detection_probability
        rows.append({
            "target_id": target_id,
            "planet_id": planet_id,
            "stellar_radius_solar": stellar_radius,
            "planet_radius_earth": planet_radius,
            "semimajor_axis_au": semimajor_axis,
            "orbital_period_days": orbital_period,
            "dr25_pipeline_completeness_probability": pipeline_completeness,
            "completeness_model_id": completeness_model_id,
            "completeness_input_manifest_sha256": completeness_manifest_sha256,
            "geometric_transit_probability": geometric,
            "detection_probability": detection_probability,
            "detected": detected,
            "candidate_reliability_probability": reliability if detected else None,
            "candidate_reliability_source": reliability_source if detected else None,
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
        "completeness_semantics": (
            "dr25_pipeline_completeness_probability is the per-target DR25 pipeline completeness contour "
            "from the official window-function, one-sigma-depth and pipeline-detection-efficiency model; "
            "it excludes geometric transit probability"
        ),
        "reliability_semantics": (
            "candidate_reliability_probability is an external, source-declared candidate weight; "
            "it is not computed by this operator and is not included in the detection probability"
        ),
        "targets_and_planets": rows,
        "assumptions": [
            "Orbital orientations are isotropic.",
            "Circular-orbit geometric transit probability is approximated by (R_star + R_planet)/a.",
            "A per-target DR25 pipeline-completeness contour is supplied externally for the specific target, planet radius and orbital period; the contour combines window function, one-sigma depth and pipeline detection efficiency.",
            "The supplied per-target completeness contour represents pipeline recovery conditional on a transiting signal; geometric transit probability is applied separately.",
            "Any candidate reliability probability is an external source-declared weight and does not change the physical detection draw.",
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
