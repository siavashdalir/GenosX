"""Versioned forward observation operators for protoplanetary-disk surveys.

EV-05 starts with an explicit Lupus-like 890 micron dust-continuum operator.
It maps *latent synthetic dust mass* to noisy measured flux; it is not an
inverse estimator and does not fit or overwrite the physical formation model.

The continuum relation is the optically-thin, isothermal expression
F_nu = kappa_nu * B_nu(T_dust) * M_dust / d**2. Assumptions and nuisance
parameters (dust temperature, opacity, calibration, distance, noise and
threshold) are serialized with every result. Optical-depth and morphology
selection are deliberately reported as unmodeled limitations.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import math
import random
from typing import Any, Iterable, Mapping


PLANCK_H_J_S = 6.62607015e-34
BOLTZMANN_K_J_K = 1.380649e-23
SPEED_OF_LIGHT_M_S = 299792458.0
PARSEC_M = 3.085677581491367e16
EARTH_MASS_KG = 5.9722e24
JANSKY_W_M2_HZ = 1.0e-26

LUPUS_2016_CONTINUUM_OPERATOR = "lupus_2016_890um_continuum"
LUPUS_2016_CONTINUUM_OPERATOR_VERSION = "1.1.0"


@dataclass(frozen=True, slots=True)
class ContinuumObservationSettings:
    """Declared nuisance parameters for one continuum-survey realization."""

    wavelength_um: float = 890.0
    dust_temperature_K: float = 20.0
    opacity_cm2_per_g: float = 3.37
    absolute_calibration_fraction: float = 0.10
    detection_sigma: float = 3.0

    def validate(self) -> None:
        values = {
            "wavelength_um": self.wavelength_um,
            "dust_temperature_K": self.dust_temperature_K,
            "opacity_cm2_per_g": self.opacity_cm2_per_g,
            "absolute_calibration_fraction": self.absolute_calibration_fraction,
            "detection_sigma": self.detection_sigma,
        }
        for name, value in values.items():
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{name} must be numeric")
            if not math.isfinite(float(value)):
                raise ValueError(f"{name} must be finite")
        if self.wavelength_um <= 0 or self.dust_temperature_K <= 0:
            raise ValueError("wavelength and dust temperature must be positive")
        if self.opacity_cm2_per_g <= 0:
            raise ValueError("dust opacity must be positive")
        if not 0.0 <= self.absolute_calibration_fraction < 1.0:
            raise ValueError("absolute calibration fraction must be in [0, 1)")
        if self.detection_sigma <= 0:
            raise ValueError("detection_sigma must be positive")


def planck_spectral_radiance_w_m2_hz_sr(
    frequency_hz: float, temperature_K: float
) -> float:
    """Planck spectral radiance B_nu in W m^-2 Hz^-1 sr^-1."""
    frequency = float(frequency_hz)
    temperature = float(temperature_K)
    if not math.isfinite(frequency) or frequency <= 0:
        raise ValueError("frequency_hz must be finite and positive")
    if not math.isfinite(temperature) or temperature <= 0:
        raise ValueError("temperature_K must be finite and positive")
    exponent = PLANCK_H_J_S * frequency / (BOLTZMANN_K_J_K * temperature)
    if exponent > 700.0:
        return 0.0
    return (
        2.0 * PLANCK_H_J_S * frequency**3 / SPEED_OF_LIGHT_M_S**2
        / math.expm1(exponent)
    )


def predict_optically_thin_dust_flux_mjy(
    *,
    dust_mass_earth: float,
    distance_pc: float,
    settings: ContinuumObservationSettings | None = None,
) -> float:
    """Predict integrated dust-continuum flux in mJy for an isothermal thin disk.

    The opacity is per gram of dust, not per gram of total gas+dust mass.
    No gas-to-dust ratio is applied. The returned flux is a latent model
    observable, before instrumental noise and absolute calibration uncertainty.
    """
    cfg = settings or ContinuumObservationSettings()
    cfg.validate()
    mass = float(dust_mass_earth)
    distance = float(distance_pc)
    if not math.isfinite(mass) or mass < 0:
        raise ValueError("dust_mass_earth must be finite and non-negative")
    if not math.isfinite(distance) or distance <= 0:
        raise ValueError("distance_pc must be finite and positive")

    wavelength_m = cfg.wavelength_um * 1.0e-6
    frequency_hz = SPEED_OF_LIGHT_M_S / wavelength_m
    # 1 cm^2/g = 0.1 m^2/kg.
    opacity_m2_kg = cfg.opacity_cm2_per_g * 0.1
    radiance = planck_spectral_radiance_w_m2_hz_sr(
        frequency_hz, cfg.dust_temperature_K
    )
    flux_w_m2_hz = (
        opacity_m2_kg
        * radiance
        * mass * EARTH_MASS_KG
        / (distance * PARSEC_M) ** 2
    )
    return flux_w_m2_hz / JANSKY_W_M2_HZ * 1000.0


def _finite_positive(value: Any, name: str, *, allow_zero: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be numeric")
    number = float(value)
    if not math.isfinite(number) or number < 0 or (number == 0 and not allow_zero):
        qualifier = "non-negative" if allow_zero else "positive"
        raise ValueError(f"{name} must be finite and {qualifier}")
    return number


def simulate_lupus_continuum_observations(
    targets: Iterable[Mapping[str, Any]],
    *,
    seed: int,
    settings: ContinuumObservationSettings | None = None,
    calibration_standard_normal: float = 0.0,
) -> dict[str, Any]:
    """Forward-model selected targets through a Lupus-like continuum survey.

    Input target rows require target_id, distance_pc, and rms_mjy_per_beam.
    Rows marked observed_by_alma=False are retained as not-observed parent
    sample members. For observed targets, dust_mass_earth is the latent input.

    One calibration draw is shared across the survey realization; independent
    Gaussian image noise is drawn per target from the supplied deterministic
    seed. Detection uses measured_flux > detection_sigma * rms, preserving
    negative measured fluxes and nondetections rather than truncating them.
    """
    cfg = settings or ContinuumObservationSettings()
    cfg.validate()
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")
    calibration_draw = float(calibration_standard_normal)
    if not math.isfinite(calibration_draw):
        raise ValueError("calibration_standard_normal must be finite")
    calibration_factor = (
        1.0 + cfg.absolute_calibration_fraction * calibration_draw
    )
    if calibration_factor <= 0:
        raise ValueError("calibration realization must leave a positive flux scale")

    rng = random.Random(seed)
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, target in enumerate(targets):
        target_id = str(target.get("target_id", ""))
        if not target_id or target_id in seen:
            raise ValueError(f"target_id is missing or duplicated: {target_id!r}")
        seen.add(target_id)
        observed = target.get("observed_by_alma", True)
        if not isinstance(observed, bool):
            raise ValueError(f"{target_id}.observed_by_alma must be a boolean")
        if not observed:
            rows.append({
                "target_id": target_id,
                "sample_status": "not_observed",
                "latent_dust_mass_earth": None,
                "predicted_flux_mjy": None,
                "calibrated_flux_mjy": None,
                "measured_flux_mjy": None,
                "statistical_noise_sigma_mjy": None,
                "effective_noise_beam_count": None,
                "detection_threshold_mjy": None,
                "detection_status": "not_observed",
                "upper_limit_mjy": None,
            })
            continue

        distance = _finite_positive(target.get("distance_pc"), f"{target_id}.distance_pc")
        rms = _finite_positive(
            target.get("rms_mjy_per_beam"), f"{target_id}.rms_mjy_per_beam"
        )
        noise_beam_count = _finite_positive(
            target.get("effective_noise_beam_count", 1.0),
            f"{target_id}.effective_noise_beam_count",
        )
        if noise_beam_count < 1.0:
            raise ValueError(
                f"{target_id}.effective_noise_beam_count must be at least one"
            )
        integrated_noise_sigma = rms * math.sqrt(noise_beam_count)
        dust_mass = _finite_positive(
            target.get("dust_mass_earth"), f"{target_id}.dust_mass_earth",
            allow_zero=True,
        )
        predicted = predict_optically_thin_dust_flux_mjy(
            dust_mass_earth=dust_mass,
            distance_pc=distance,
            settings=cfg,
        )
        calibrated = predicted * calibration_factor
        noise = rng.gauss(0.0, integrated_noise_sigma)
        measured = calibrated + noise
        threshold = cfg.detection_sigma * integrated_noise_sigma
        detected = measured > threshold
        rows.append({
            "target_id": target_id,
            "sample_status": "observed",
            "latent_dust_mass_earth": dust_mass,
            "distance_pc": distance,
            "predicted_flux_mjy": predicted,
            "calibrated_flux_mjy": calibrated,
            "measured_flux_mjy": measured,
            "statistical_noise_sigma_mjy": integrated_noise_sigma,
            "effective_noise_beam_count": noise_beam_count,
            "detection_threshold_mjy": threshold,
            "detection_status": "detected" if detected else "not_detected",
            "upper_limit_mjy": None if detected else threshold,
        })

    observed_rows = [row for row in rows if row["sample_status"] == "observed"]
    detections = sum(row["detection_status"] == "detected" for row in observed_rows)
    canonical_settings = asdict(cfg)
    payload = {
        "schema_version": "1.1",
        "operator_id": LUPUS_2016_CONTINUUM_OPERATOR,
        "operator_version": LUPUS_2016_CONTINUUM_OPERATOR_VERSION,
        "survey_reference": {
            "catalog_id": "J/ApJ/828/46",
            "paper_doi": "10.3847/0004-637X/828/1/46",
            "observing_wavelength_um": cfg.wavelength_um,
            "continuum_detection_definition": (
                f"measured integrated flux > {cfg.detection_sigma:g} x integrated statistical noise sigma"
            ),
        },
        "root_seed": seed,
        "calibration_draw_standard_normal": calibration_draw,
        "calibration_factor": calibration_factor,
        "settings": canonical_settings,
        "sample_accounting": {
            "parent_target_count": len(rows),
            "observed_target_count": len(observed_rows),
            "not_observed_target_count": len(rows) - len(observed_rows),
            "detected_target_count": detections,
            "nondetected_target_count": len(observed_rows) - detections,
        },
        "targets": rows,
        "assumptions": [
            "Dust continuum emission is optically thin and isothermal.",
            "Flux is integrated disk continuum; no beam convolution or spatial filtering is modeled.",
            "Dust opacity is per gram of dust; no gas-to-dust conversion is applied.",
            "Dust temperature and opacity are fixed nuisance parameters for this realization.",
            "One absolute calibration factor is shared by the survey realization.",
            "Integrated-flux statistical noise scales as per-beam rms times the square root of the supplied effective independent beam count.",
            "Correlated image noise and beam-count estimation are not modeled; effective_noise_beam_count must be supplied from the imaging/measurement pipeline for resolved-source realism.",
            "A target outside the observed subset is not a nondetection and is retained as not_observed.",
        ],
        "unmodeled_selection_effects": [
            "Parent-sample target selection and multiplicity/evolutionary-class cuts.",
            "Angular resolution, visibility sampling, spatial filtering, deblending and beam convolution.",
            "Resolved morphology and inclination-dependent optical-depth effects.",
            "Free-free or other non-dust continuum contributions.",
            "Heterogeneous observing setups beyond each target's supplied rms.",
            "Follow-up inclusion rules and ancillary-data availability.",
        ],
        "not_calibration": (
            "This is an explicit first-order observation operator. Its outputs are synthetic survey-space data, "
            "not an empirical fit, recovered Lupus catalog, or complete reproduction of the Ansdell et al. survey."
        ),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    payload["observation_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return payload


__all__ = [
    "ContinuumObservationSettings",
    "LUPUS_2016_CONTINUUM_OPERATOR",
    "LUPUS_2016_CONTINUUM_OPERATOR_VERSION",
    "planck_spectral_radiance_w_m2_hz_sr",
    "predict_optically_thin_dust_flux_mjy",
    "simulate_lupus_continuum_observations",
]
