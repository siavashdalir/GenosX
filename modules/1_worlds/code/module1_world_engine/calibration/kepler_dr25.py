"""Kepler Q1-Q17 DR25 transit observation operator foundation.

The target-specific DR25 pipeline-completeness value is supplied by a separate
completeness-product importer/interpolator. This module applies geometric
transit probability and the supplied conditional pipeline-completeness value. The
candidate-reliability value is carried separately as an occurrence-likelihood
weight; it is never multiplied into the physical detection probability.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import random
import sys
import threading
from typing import Any, Iterable, Mapping
from datetime import datetime, timezone
from pathlib import Path
import re


SOLAR_RADIUS_M = 6.957e8
EARTH_RADIUS_M = 6.371e6
AU_M = 1.495978707e11
KEPLER_DR25_OPERATOR_ID = "kepler_q1_q17_dr25_transit"
KEPLER_DR25_OPERATOR_VERSION = "2.0.0"
KEPLER_DR25_COMPLETENESS_MODEL_ID = "NASA-KeplerPORTs-KSCI-19111-001"
KEPLERPORTS_REPOSITORY = "https://github.com/nasa/KeplerPORTs"
KEPLERPORTS_COMMIT = "6770bc14516592f4e502a20d5c67e61d361c050f"
KEPLERPORTS_SCRIPT_PATH = "KeplerPORTs.py"
KEPLERPORTS_SCRIPT_BLOB_SHA = "8d8352fdb94471c58a6b36c6cc1061475bfbb633"
_KEPLERPORTS_EXECUTION_LOCK = threading.RLock()
_REQUIRED_ASSET_ROLES = {
    "window_function_fits",
    "one_sigma_depth_fits",
    "detection_efficiency_hdf5",
    "detection_efficiency_base_ascii",
    "detection_efficiency_cdpp_slopes_ascii",
}
_SHARED_ASSET_NAMES = {
    "detection_efficiency_hdf5": "detectEffData_alpha12_02272017.h5",
    "detection_efficiency_base_ascii": "detectEffData_alpha_base_02272017.txt",
    "detection_efficiency_cdpp_slopes_ascii": "detectEffData_alpha12_SlopeLongShort_02272017.txt",
}


def _canonical_sha256(value: Mapping[str, Any]) -> str:
    payload = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _finite_number(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be numeric")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{field} must be finite")
    return result


def _strictly_increasing_axis(values: Any, field: str) -> list[float]:
    if not isinstance(values, list) or len(values) < 2:
        raise ValueError(f"{field} must contain at least two grid coordinates")
    axis = [_positive(value, f"{field}[{index}]") for index, value in enumerate(values)]
    if any(right <= left for left, right in zip(axis, axis[1:])):
        raise ValueError(f"{field} must be strictly increasing")
    return axis


def compute_kepler_dr25_contour_sha256(contour: Mapping[str, Any]) -> str:
    """Hash the exact coordinate axes and probability grid of a DR25 contour."""
    payload = {
        "period_days": contour["period_days"],
        "planet_radius_earth": contour["planet_radius_earth"],
        "pipeline_recovery_probability_grid": contour[
            "pipeline_recovery_probability_grid"
        ],
    }
    return _canonical_sha256(payload)


def compute_kepler_dr25_product_manifest_sha256(
    product: Mapping[str, Any],
) -> str:
    """Hash a per-target product manifest, excluding its self-hash field."""
    payload = {key: value for key, value in product.items()
               if key != "product_manifest_sha256"}
    return _canonical_sha256(payload)


def _verify_kepler_dr25_product(
    product: Mapping[str, Any],
) -> dict[str, Any]:
    """Verify provenance, target assets and the precomputed target contour."""
    if not isinstance(product, Mapping):
        raise ValueError("Kepler DR25 completeness product must be an object")
    if product.get("schema_version") != "1.0":
        raise ValueError("Kepler DR25 completeness product schema_version must be 1.0")
    product_id_value = product.get("product_id")
    if not isinstance(product_id_value, str) or not product_id_value.strip():
        raise ValueError("Kepler DR25 product_id must be a non-empty string")
    if product.get("data_release") != "Q1-Q17 DR25":
        raise ValueError("Kepler DR25 product must identify Q1-Q17 DR25")
    if product.get("pipeline_version") != "SOC 9.3":
        raise ValueError("Kepler DR25 product must identify pipeline version SOC 9.3")
    if product.get("completeness_model_id") != KEPLER_DR25_COMPLETENESS_MODEL_ID:
        raise ValueError("Kepler DR25 product must use the pinned NASA KeplerPORTs model")
    target_id = product.get("target_id")
    if (
        not isinstance(target_id, str)
        or not re.fullmatch(r"[0-9]{1,9}", target_id)
    ):
        raise ValueError("Kepler DR25 target_id must be a numeric KIC identifier string")

    source = product.get("software_source")
    expected_source = {
        "repository": KEPLERPORTS_REPOSITORY,
        "commit_sha": KEPLERPORTS_COMMIT,
        "source_path": KEPLERPORTS_SCRIPT_PATH,
        "source_blob_sha": KEPLERPORTS_SCRIPT_BLOB_SHA,
    }
    if source != expected_source:
        raise ValueError("KeplerPORTs software provenance does not match the pinned NASA source revision")

    data_root_value = product.get("data_root")
    if not isinstance(data_root_value, str) or not data_root_value:
        raise ValueError("Kepler DR25 data_root must be an absolute external directory")
    data_root = Path(data_root_value).expanduser()
    if not data_root.is_absolute():
        raise ValueError("Kepler DR25 data_root must be absolute")
    data_root = data_root.resolve(strict=True)
    repository = Path(__file__).resolve().parents[5]
    if data_root == repository or data_root.is_relative_to(repository):
        raise ValueError("Kepler DR25 source assets must be outside the GenosX checkout")
    if not data_root.is_dir():
        raise ValueError("Kepler DR25 data_root must be a directory")

    assets = product.get("source_assets")
    if not isinstance(assets, list):
        raise ValueError("Kepler DR25 product must declare source_assets")
    assets_by_role: dict[str, Mapping[str, Any]] = {}
    for asset in assets:
        if not isinstance(asset, Mapping):
            raise ValueError("Kepler DR25 source asset entries must be objects")
        role = asset.get("role")
        if not isinstance(role, str) or role in assets_by_role:
            raise ValueError("Kepler DR25 source asset roles must be present and unique")
        assets_by_role[role] = asset
    if set(assets_by_role) != _REQUIRED_ASSET_ROLES:
        raise ValueError(
            "Kepler DR25 product must include exactly the two target FITS assets "
            "and three shared detection-efficiency assets"
        )

    target_prefix = f"kplr{int(target_id):09d}"
    for role, asset in assets_by_role.items():
        relative = asset.get("path")
        if not isinstance(relative, str) or not relative:
            raise ValueError(f"Kepler DR25 asset {role} requires a relative path")
        relative_path = Path(relative)
        if relative_path.is_absolute() or any(part in {"", ".", ".."} for part in relative_path.parts):
            raise ValueError(f"Kepler DR25 asset path is unsafe: {relative!r}")
        actual_path = (data_root / relative_path).resolve(strict=True)
        if not actual_path.is_relative_to(data_root):
            raise ValueError(f"Kepler DR25 asset escapes data_root: {relative!r}")
        if not actual_path.is_file():
            raise ValueError(f"Kepler DR25 asset is not a file: {relative!r}")
        expected_size = asset.get("size_bytes")
        expected_sha = asset.get("sha256")
        if isinstance(expected_size, bool) or not isinstance(expected_size, int) or expected_size < 1:
            raise ValueError(f"Kepler DR25 asset {role} size_bytes must be a positive integer")
        if not isinstance(expected_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha):
            raise ValueError(f"Kepler DR25 asset {role} sha256 must be a lowercase SHA-256 digest")
        payload = actual_path.read_bytes()
        if len(payload) != expected_size:
            raise ValueError(f"Kepler DR25 asset byte-size mismatch: {relative!r}")
        if hashlib.sha256(payload).hexdigest() != expected_sha:
            raise ValueError(f"Kepler DR25 asset SHA-256 mismatch: {relative!r}")
        if role == "window_function_fits":
            if actual_path.name != target_prefix + "_dr25_window.fits":
                raise ValueError("Kepler DR25 window FITS filename does not match target_id")
        elif role == "one_sigma_depth_fits":
            if actual_path.name != target_prefix + "_dr25_onesigdepth.fits":
                raise ValueError("Kepler DR25 one-sigma-depth FITS filename does not match target_id")
        elif actual_path.name != _SHARED_ASSET_NAMES[role]:
            raise ValueError(f"Kepler DR25 shared model asset filename is incorrect for {role}")

    target = product.get("target_parameters")
    if not isinstance(target, Mapping):
        raise ValueError("Kepler DR25 product target_parameters must be an object")
    target_parameters = {
        "stellar_radius_solar": _positive(
            target.get("stellar_radius_solar"), "target_parameters.stellar_radius_solar"
        ),
        "logg_cgs": _finite_number(target.get("logg_cgs"), "target_parameters.logg_cgs"),
        "effective_temperature_K": _positive(
            target.get("effective_temperature_K"), "target_parameters.effective_temperature_K"
        ),
        "cdpp_slope_long": _finite_number(
            target.get("cdpp_slope_long"), "target_parameters.cdpp_slope_long"
        ),
        "cdpp_slope_short": _finite_number(
            target.get("cdpp_slope_short"), "target_parameters.cdpp_slope_short"
        ),
        "duty_cycle": _probability(target.get("duty_cycle"), "target_parameters.duty_cycle"),
        "data_span_days": _positive(
            target.get("data_span_days"), "target_parameters.data_span_days"
        ),
        "eccentricity": _finite_number(
            target.get("eccentricity"), "target_parameters.eccentricity"
        ),
        "limb_darkening_coefficients": [
            _finite_number(value, f"target_parameters.limb_darkening_coefficients[{index}]")
            for index, value in enumerate(target.get("limb_darkening_coefficients", []))
        ],
    }
    if not -1.0 <= target_parameters["logg_cgs"] <= 7.0:
        raise ValueError("target_parameters.logg_cgs is outside the supported stellar range [-1, 7]")
    if target_parameters["eccentricity"] != 0.0:
        raise ValueError(
            "this GenosX Kepler DR25 operator currently supports only circular-orbit contours (eccentricity=0)"
        )
    if not 1 <= len(target_parameters["limb_darkening_coefficients"]) <= 4:
        raise ValueError(
            "target_parameters.limb_darkening_coefficients must contain 1..4 finite coefficients"
        )

    contour_generation = product.get("contour_generation")
    if not isinstance(contour_generation, Mapping):
        raise ValueError("Kepler DR25 product contour_generation must be an object")
    if contour_generation.get("function_name") != "kepler_single_comp_dr25":
        raise ValueError("Kepler DR25 contour must identify kepler_single_comp_dr25 as its generator")
    random_seed = contour_generation.get("numpy_random_seed")
    if isinstance(random_seed, bool) or not isinstance(random_seed, int) or not 0 <= random_seed <= 0xFFFFFFFF:
        raise ValueError("contour_generation.numpy_random_seed must be between 0 and 2^32-1")
    for version_field in ("numpy_version", "scipy_version", "astropy_version", "h5py_version"):
        version_value = contour_generation.get(version_field)
        if not isinstance(version_value, str) or not version_value.strip():
            raise ValueError(f"contour_generation.{version_field} must be a non-empty version string")
    if contour_generation.get("software_source_blob_sha") != KEPLERPORTS_SCRIPT_BLOB_SHA:
        raise ValueError(
            "Kepler DR25 contour-generation provenance does not identify the pinned NASA source blob"
        )
    generated_at = contour_generation.get("generated_at_utc")
    if not isinstance(generated_at, str) or not generated_at.endswith("Z"):
        raise ValueError("contour_generation.generated_at_utc must be a UTC timestamp ending in Z")
    try:
        parsed_generated_at = datetime.fromisoformat(generated_at[:-1] + "+00:00")
    except ValueError as exc:
        raise ValueError("contour_generation.generated_at_utc must be a valid ISO-8601 timestamp") from exc
    if parsed_generated_at.utcoffset() is None or parsed_generated_at.utcoffset().total_seconds() != 0:
        raise ValueError("contour_generation.generated_at_utc must be UTC")

    contour = product.get("contour")
    if not isinstance(contour, Mapping):
        raise ValueError("Kepler DR25 product contour must be an object")
    if contour.get("probability_semantics") != (
        "pipeline_detection_efficiency_times_window_function; excludes_geometric_transit_probability"
    ):
        raise ValueError("Kepler DR25 contour probability semantics are not the required conditional recovery")
    periods = _strictly_increasing_axis(contour.get("period_days"), "contour.period_days")
    radii = _strictly_increasing_axis(contour.get("planet_radius_earth"), "contour.planet_radius_earth")
    period_domain = contour_generation.get("period_domain_days")
    if not isinstance(period_domain, list) or len(period_domain) != 2:
        raise ValueError("contour_generation.period_domain_days must contain [minimum, maximum]")
    period_min = _positive(period_domain[0], "contour_generation.period_domain_days[0]")
    period_max = _positive(period_domain[1], "contour_generation.period_domain_days[1]")
    if period_max <= period_min or periods[0] < period_min or periods[-1] > period_max:
        raise ValueError("contour period grid lies outside the recorded target FITS period domain")
    duration_domain = contour_generation.get("transit_duration_hours_range")
    if not isinstance(duration_domain, list) or len(duration_domain) != 2:
        raise ValueError("contour_generation.transit_duration_hours_range must contain [minimum, maximum]")
    duration_min = _positive(
        duration_domain[0], "contour_generation.transit_duration_hours_range[0]"
    )
    duration_max = _positive(
        duration_domain[1], "contour_generation.transit_duration_hours_range[1]"
    )
    if duration_max < duration_min or duration_min < 1.5 or duration_max > 14.99:
        raise ValueError(
            "contour transit-duration range lies outside the NASA searched duration domain"
        )
    grid = contour.get("pipeline_recovery_probability_grid")
    if not isinstance(grid, list) or len(grid) != len(radii):
        raise ValueError("Kepler DR25 contour grid must have one row per planet-radius coordinate")
    numeric_grid: list[list[float]] = []
    for row_index, row in enumerate(grid):
        if not isinstance(row, list) or len(row) != len(periods):
            raise ValueError("Kepler DR25 contour grid must have one column per period coordinate")
        numeric_grid.append([
            _probability(value, f"contour.grid[{row_index}][{column_index}]")
            for column_index, value in enumerate(row)
        ])
    expected_contour_sha = compute_kepler_dr25_contour_sha256({
        "period_days": contour["period_days"],
        "planet_radius_earth": contour["planet_radius_earth"],
        "pipeline_recovery_probability_grid": contour["pipeline_recovery_probability_grid"],
    })
    if contour.get("contour_sha256") != expected_contour_sha:
        raise ValueError("Kepler DR25 contour grid SHA-256 mismatch")

    expected_product_sha = compute_kepler_dr25_product_manifest_sha256(product)
    if product.get("product_manifest_sha256") != expected_product_sha:
        raise ValueError("Kepler DR25 product manifest SHA-256 mismatch")
    return {
        "product_id": product.get("product_id"),
        "target_id": target_id,
        "product_manifest_sha256": expected_product_sha,
        "contour_sha256": expected_contour_sha,
        "completeness_model_id": KEPLER_DR25_COMPLETENESS_MODEL_ID,
        "period_days": periods,
        "planet_radius_earth": radii,
        "pipeline_recovery_probability_grid": numeric_grid,
        "target_parameters": target_parameters,
        "contour_generation": dict(contour_generation),
        "source_assets": [
            {
                "role": role,
                "path": assets_by_role[role]["path"],
                "sha256": assets_by_role[role]["sha256"],
            }
            for role in sorted(assets_by_role)
        ],
    }


def verify_kepler_dr25_completeness_product(
    product: Mapping[str, Any],
) -> dict[str, Any]:
    """Public verifier for a per-target DR25 product manifest and its source assets."""
    return _verify_kepler_dr25_product(product)


def _load_pinned_keplerports_module(data_root: Path):
    """Load the exact NASA source file after checking its Git blob identity."""
    source_path = (data_root / KEPLERPORTS_SCRIPT_PATH).resolve(strict=True)
    if not source_path.is_file() or not source_path.is_relative_to(data_root):
        raise ValueError("Pinned KeplerPORTs.py must be a regular file inside data_root")
    source_bytes = source_path.read_bytes()
    git_blob_sha = hashlib.sha1(
        b"blob " + str(len(source_bytes)).encode("ascii") + b"\0" + source_bytes
    ).hexdigest()
    if git_blob_sha != KEPLERPORTS_SCRIPT_BLOB_SHA:
        raise ValueError(
            "KeplerPORTs.py Git blob SHA does not match the pinned NASA source revision"
        )
    module_name = f"_genosx_keplerports_{KEPLERPORTS_COMMIT}"
    cached = sys.modules.get(module_name)
    if cached is not None:
        return cached
    spec = importlib.util.spec_from_file_location(module_name, source_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Unable to construct an import spec for the pinned KeplerPORTs.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop(module_name, None)
        raise
    return module


def _keplerports_common_period_domain(
    module: Any, data_root: Path, target_id: str
) -> tuple[float, float]:
    """Return the common period interval supported by every required FITS HDU."""
    prefix = f"kplr{int(target_id):09d}"
    paths = (
        data_root / f"{prefix}_dr25_window.fits",
        data_root / f"{prefix}_dr25_onesigdepth.fits",
    )
    lower_bounds: list[float] = []
    upper_bounds: list[float] = []
    for path in paths:
        with module.fits.open(path, mode="readonly", memmap=False) as hdus:
            if len(hdus) < 15:
                raise ValueError(
                    f"Kepler DR25 FITS asset must contain the primary HDU and 14 duration HDUs: {path.name}"
                )
            column = "PERIOD"
            for index in range(1, 15):
                try:
                    values = module.np.asarray(hdus[index].data[column], dtype=float).reshape(-1)
                except Exception as exc:
                    raise ValueError(
                        f"Kepler DR25 FITS asset {path.name} HDU {index} lacks a usable PERIOD column"
                    ) from exc
                if (
                    values.size < 2
                    or not module.np.all(module.np.isfinite(values))
                    or module.np.any(module.np.diff(values) <= 0.0)
                ):
                    raise ValueError(
                        f"Kepler DR25 FITS asset {path.name} HDU {index} has an invalid PERIOD grid"
                    )
                lower_bounds.append(float(values[0]))
                upper_bounds.append(float(values[-1]))
    lower, upper = max(lower_bounds), min(upper_bounds)
    if not math.isfinite(lower) or not math.isfinite(upper) or lower <= 0 or upper <= lower:
        raise ValueError("The two target-specific DR25 FITS assets have no common period domain")
    return lower, upper


def _keplerports_transit_duration_range(
    module: Any,
    *,
    stellar_radius_solar: float,
    logg_cgs: float,
    period_days: list[float],
) -> tuple[float, float]:
    """Calculate NASA's zero-impact transit duration over the requested period grid."""
    values = module.np.asarray(
        module.transit_duration_zero(
            stellar_radius_solar,
            logg_cgs,
            module.np.asarray(period_days, dtype=float),
            0.0,
        ),
        dtype=float,
    ).reshape(-1)
    if values.shape != (len(period_days),) or not module.np.all(module.np.isfinite(values)):
        raise ValueError("Pinned KeplerPORTs returned an invalid transit-duration vector")
    low, high = float(values.min()), float(values.max())
    # The pinned upstream routine clamps durations to [1.5, 14.99] hours
    # before selecting adjacent duration FITS. Do not silently accept that.
    if low < 1.5 or high > 14.99:
        raise ValueError(
            "Requested contour grid lies outside the NASA searched transit-duration domain "
            "[1.5, 14.99] hours; internal duration clamping is not accepted"
        )
    return low, high


def _keplerports_runtime_versions() -> dict[str, str]:
    from importlib.metadata import version

    return {
        "numpy_version": version("numpy"),
        "scipy_version": version("scipy"),
        "astropy_version": version("astropy"),
        "h5py_version": version("h5py"),
    }


def build_kepler_dr25_completeness_product(
    *,
    target_id: str,
    target_parameters: Mapping[str, Any],
    data_root: str | Path,
    period_days: list[float],
    planet_radius_earth: list[float],
    numpy_random_seed: int,
    product_id: str | None = None,
) -> dict[str, Any]:
    """Reproduce a target-specific Q1-Q17 DR25 contour with pinned NASA KeplerPORTs.

    The data directory must contain the pinned KeplerPORTs.py source, the two
    target FITS files and the three shared detection-efficiency assets. Source
    and asset bytes are verified before the official NASA contour function runs.
    """
    if not isinstance(target_id, str) or not re.fullmatch(r"[0-9]{1,9}", target_id):
        raise ValueError("target_id must be a numeric KIC identifier string")
    if isinstance(numpy_random_seed, bool) or not isinstance(numpy_random_seed, int):
        raise ValueError("numpy_random_seed must be an integer")
    if not 0 <= numpy_random_seed <= 0xFFFFFFFF:
        raise ValueError("numpy_random_seed must be between 0 and 2^32-1")
    if not isinstance(target_parameters, Mapping):
        raise ValueError("target_parameters must be an object")

    root = Path(data_root).expanduser().resolve(strict=True)
    repository = Path(__file__).resolve().parents[5]
    if not root.is_dir() or root == repository or root.is_relative_to(repository):
        raise ValueError("Kepler DR25 source assets must be stored in an external data directory")

    periods = _strictly_increasing_axis(period_days, "period_days")
    radii = _strictly_increasing_axis(planet_radius_earth, "planet_radius_earth")
    if len(periods) > 500 or len(radii) > 500 or len(periods) * len(radii) > 100_000:
        raise ValueError(
            "Kepler DR25 contour grid is bounded to 500 coordinates per axis and 100,000 cells"
        )

    target = {
        "stellar_radius_solar": _positive(
            target_parameters.get("stellar_radius_solar"), "target_parameters.stellar_radius_solar"
        ),
        "logg_cgs": _finite_number(
            target_parameters.get("logg_cgs"), "target_parameters.logg_cgs"
        ),
        "effective_temperature_K": _positive(
            target_parameters.get("effective_temperature_K"),
            "target_parameters.effective_temperature_K",
        ),
        "cdpp_slope_long": _finite_number(
            target_parameters.get("cdpp_slope_long"), "target_parameters.cdpp_slope_long"
        ),
        "cdpp_slope_short": _finite_number(
            target_parameters.get("cdpp_slope_short"), "target_parameters.cdpp_slope_short"
        ),
        "duty_cycle": _probability(
            target_parameters.get("duty_cycle"), "target_parameters.duty_cycle"
        ),
        "data_span_days": _positive(
            target_parameters.get("data_span_days"), "target_parameters.data_span_days"
        ),
        "eccentricity": 0.0,
        "limb_darkening_coefficients": [
            _finite_number(value, f"target_parameters.limb_darkening_coefficients[{index}]")
            for index, value in enumerate(
                target_parameters.get("limb_darkening_coefficients", [])
            )
        ],
    }
    if not 1 <= len(target["limb_darkening_coefficients"]) <= 4:
        raise ValueError("limb_darkening_coefficients must contain 1..4 finite coefficients")
    if target["stellar_radius_solar"] <= 0 or not -1.0 <= target["logg_cgs"] <= 7.0:
        raise ValueError("Kepler target stellar radius/logg are outside supported bounds")
    radius_limit_earth = (
        target["stellar_radius_solar"] * 696_000_000.0 / 6_378_137.0
    )
    if radii[-1] >= radius_limit_earth:
        raise ValueError("planet-radius contour must remain below the target stellar radius")

    target_prefix = f"kplr{int(target_id):09d}"
    asset_specs = [
        ("window_function_fits", f"{target_prefix}_dr25_window.fits"),
        ("one_sigma_depth_fits", f"{target_prefix}_dr25_onesigdepth.fits"),
        ("detection_efficiency_hdf5", _SHARED_ASSET_NAMES["detection_efficiency_hdf5"]),
        ("detection_efficiency_base_ascii", _SHARED_ASSET_NAMES["detection_efficiency_base_ascii"]),
        ("detection_efficiency_cdpp_slopes_ascii", _SHARED_ASSET_NAMES["detection_efficiency_cdpp_slopes_ascii"]),
    ]
    source_assets: list[dict[str, Any]] = []
    for role, filename in asset_specs:
        path = (root / filename).resolve(strict=True)
        if not path.is_file() or not path.is_relative_to(root):
            raise ValueError(f"Required Kepler DR25 source asset is missing or unsafe: {filename}")
        payload = path.read_bytes()
        if not payload:
            raise ValueError(f"Required Kepler DR25 source asset is empty: {filename}")
        source_assets.append({
            "role": role,
            "path": filename,
            "size_bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
        })

    module = _load_pinned_keplerports_module(root)
    lower_period, upper_period = _keplerports_common_period_domain(module, root, target_id)
    if periods[0] < lower_period or periods[-1] > upper_period:
        raise ValueError(
            "Requested period grid lies outside the common target FITS domain "
            f"[{lower_period}, {upper_period}]; the NASA routine's internal period clamping is not accepted"
        )
    duration_min, duration_max = _keplerports_transit_duration_range(
        module,
        stellar_radius_solar=target["stellar_radius_solar"],
        logg_cgs=target["logg_cgs"],
        period_days=periods,
    )

    data = module.kepler_single_comp_data()
    data.id = int(target_id)
    data.period_want = module.np.asarray(periods, dtype=float)
    data.rp_want = module.np.asarray(radii, dtype=float)
    data.rstar = target["stellar_radius_solar"]
    data.logg = target["logg_cgs"]
    data.teff = target["effective_temperature_K"]
    data.ecc = 0.0
    data.dataspan = target["data_span_days"]
    data.dutycycle = target["duty_cycle"]
    data.limbcoeffs = module.np.asarray(target["limb_darkening_coefficients"], dtype=float)
    data.cdppSlopeLong = target["cdpp_slope_long"]
    data.cdppSlopeShort = target["cdpp_slope_short"]
    data.planet_detection_metric_path = str(root)

    # The pinned source calls kepler_detection_efficiency_model_data() without
    # forwarding filePath, although its constructor accepts one. Bind that
    # constructor to this verified root under a lock instead of changing CWD
    # or modifying the upstream source file.
    with _KEPLERPORTS_EXECUTION_LOCK:
        original_init = module.kepler_detection_efficiency_model_data.__init__

        def _init_from_verified_root(self, filePath=""):
            return original_init(self, filePath=str(root))

        random_state = module.np.random.get_state()
        module.kepler_detection_efficiency_model_data.__init__ = _init_from_verified_root
        try:
            module.np.random.seed(numpy_random_seed)
            recovery_grid, _total_detection_grid, _efficiency_model = (
                module.kepler_single_comp_dr25(data)
            )
        finally:
            module.kepler_detection_efficiency_model_data.__init__ = original_init
            module.np.random.set_state(random_state)

    numeric_grid = module.np.asarray(recovery_grid, dtype=float)
    if numeric_grid.shape != (len(radii), len(periods)):
        raise ValueError(
            "Pinned NASA KeplerPORTs returned a contour with an unexpected shape: "
            f"{numeric_grid.shape}"
        )
    if (
        not module.np.all(module.np.isfinite(numeric_grid))
        or module.np.any(numeric_grid < 0.0)
        or module.np.any(numeric_grid > 1.0)
    ):
        raise ValueError("Pinned NASA KeplerPORTs returned non-finite or out-of-range completeness values")

    contour = {
        "probability_semantics": (
            "pipeline_detection_efficiency_times_window_function; "
            "excludes_geometric_transit_probability"
        ),
        "period_days": periods,
        "planet_radius_earth": radii,
        "pipeline_recovery_probability_grid": numeric_grid.tolist(),
    }
    contour["contour_sha256"] = compute_kepler_dr25_contour_sha256(contour)
    versions = _keplerports_runtime_versions()
    product: dict[str, Any] = {
        "schema_version": "1.0",
        "product_id": product_id or (
            f"kic-{target_id}-dr25-{contour['contour_sha256'][:16]}"
        ),
        "data_release": "Q1-Q17 DR25",
        "pipeline_version": "SOC 9.3",
        "completeness_model_id": KEPLER_DR25_COMPLETENESS_MODEL_ID,
        "target_id": target_id,
        "software_source": {
            "repository": KEPLERPORTS_REPOSITORY,
            "commit_sha": KEPLERPORTS_COMMIT,
            "source_path": KEPLERPORTS_SCRIPT_PATH,
            "source_blob_sha": KEPLERPORTS_SCRIPT_BLOB_SHA,
        },
        "data_root": str(root),
        "source_assets": source_assets,
        "target_parameters": target,
        "contour_generation": {
            "function_name": "kepler_single_comp_dr25",
            "numpy_random_seed": numpy_random_seed,
            **versions,
            "software_source_blob_sha": KEPLERPORTS_SCRIPT_BLOB_SHA,
            "period_domain_days": [lower_period, upper_period],
            "transit_duration_hours_range": [duration_min, duration_max],
            "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
        "contour": contour,
    }
    product["product_manifest_sha256"] = compute_kepler_dr25_product_manifest_sha256(product)
    _verify_kepler_dr25_product(product)
    return product


def _bracket_log_axis(axis: list[float], value: float, field: str) -> tuple[int, int, float]:
    number = _positive(value, field)
    if number < axis[0] or number > axis[-1]:
        raise ValueError(
            f"{field}={number} lies outside the supplied DR25 contour domain "
            f"[{axis[0]}, {axis[-1]}]; extrapolation is forbidden"
        )
    if math.isclose(number, axis[0], rel_tol=0.0, abs_tol=1e-12):
        return 0, 0, 0.0
    if math.isclose(number, axis[-1], rel_tol=0.0, abs_tol=1e-12):
        last = len(axis) - 1
        return last, last, 0.0
    log_value = math.log(number)
    for index, (left, right) in enumerate(zip(axis, axis[1:])):
        if left <= number <= right:
            fraction = (log_value - math.log(left)) / (math.log(right) - math.log(left))
            return index, index + 1, fraction
    raise ValueError(f"{field} could not be bracketed in the supplied contour")


def _interpolate_verified_kepler_dr25_product(
    validated: Mapping[str, Any],
    *,
    orbital_period_days: float,
    planet_radius_earth: float,
) -> float:
    p0, p1, fp = _bracket_log_axis(
        list(validated["period_days"]), orbital_period_days, "orbital_period_days"
    )
    r0, r1, fr = _bracket_log_axis(
        list(validated["planet_radius_earth"]), planet_radius_earth, "planet_radius_earth"
    )
    grid = validated["pipeline_recovery_probability_grid"]
    lower = grid[r0][p0] * (1.0 - fp) + grid[r0][p1] * fp
    upper = grid[r1][p0] * (1.0 - fp) + grid[r1][p1] * fp
    return lower * (1.0 - fr) + upper * fr


def interpolate_kepler_dr25_completeness(
    product: Mapping[str, Any],
    *,
    orbital_period_days: float,
    planet_radius_earth: float,
) -> float:
    """Return bilinear log-period/log-radius interpolation of a verified contour."""
    validated = _verify_kepler_dr25_product(product)
    return _interpolate_verified_kepler_dr25_product(
        validated,
        orbital_period_days=orbital_period_days,
        planet_radius_earth=planet_radius_earth,
    )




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


def kepler_dr25_geometric_transit_probability(
    *,
    stellar_radius_solar: float,
    logg_cgs: float,
    orbital_period_days: float,
) -> float:
    """Match NASA KeplerPORTs prob_to_transit for circular orbits.

    The pinned DR25 implementation uses R_star/a (not (R_star + R_planet)/a),
    with stellar mass inferred from radius and logg. Keep this convention
    separate from the finite-planet approximation exposed above so occurrence
    calculations remain comparable to the official DR25 model.
    """
    stellar_radius = _positive(stellar_radius_solar, "stellar_radius_solar")
    logg = _finite_number(logg_cgs, "logg_cgs")
    period = _positive(orbital_period_days, "orbital_period_days")
    if not -1.0 <= logg <= 7.0:
        raise ValueError("logg_cgs is outside the supported stellar range [-1, 7]")
    stellar_mass = 10.0 ** logg * stellar_radius ** 2 / 10.0 ** 4.437
    semimajor_axis_au = stellar_mass ** (1.0 / 3.0) * (period / 365.25) ** (2.0 / 3.0)
    probability = (
        stellar_radius * 6.9598e8
    ) / (semimajor_axis_au * 1.49598e11)
    return min(1.0, probability)


def simulate_kepler_dr25_observations(
    planets: Iterable[Mapping[str, Any]],
    *,
    completeness_products: Iterable[Mapping[str, Any]],
    seed: int,
    data_release: str = "Q1-Q17 DR25",
) -> dict[str, Any]:
    """Simulate synthetic planets through verified NASA KeplerPORTs DR25 contours.

    The per-target product manifest binds the official DR25 window and one-sigma
    depth FITS files, shared detection-efficiency data tables, the pinned
    KeplerPORTs source revision, target-specific contour grid and stellar/data
    parameters. Completeness is interpolated in log period/log radius and must
    remain inside the supplied contour domain. Geometric transit probability
    is applied separately; candidate reliability never affects detection.
    """
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")
    if data_release != "Q1-Q17 DR25":
        raise ValueError("only the explicitly versioned Q1-Q17 DR25 product is supported")

    products_by_id: dict[str, Mapping[str, Any]] = {}
    product_provenance: dict[str, dict[str, Any]] = {}
    for product in completeness_products:
        validated = _verify_kepler_dr25_product(product)
        product_id = validated["product_id"]
        if not product_id or product_id in products_by_id:
            raise ValueError("completeness product IDs must be non-empty and unique")
        products_by_id[product_id] = product
        product_provenance[product_id] = validated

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
        product_id = planet.get("completeness_product_id")
        if not isinstance(product_id, str) or product_id not in products_by_id:
            raise ValueError(f"{planet_id}.completeness_product_id does not resolve to a supplied product")
        product = products_by_id[product_id]
        validated = product_provenance[product_id]
        if target_id != validated["target_id"]:
            raise ValueError(
                f"{planet_id} target_id {target_id!r} does not match completeness product "
                f"target_id {validated['target_id']!r}"
            )
        target_parameters = validated["target_parameters"]
        product_stellar_radius = target_parameters["stellar_radius_solar"]
        if not math.isclose(stellar_radius, product_stellar_radius, rel_tol=1e-6, abs_tol=1e-8):
            raise ValueError(
                f"{planet_id}.stellar_radius_solar does not match the target parameters "
                "used to generate the DR25 completeness contour"
            )
        if not math.isclose(
            _finite_number(planet.get("eccentricity", 0.0), f"{planet_id}.eccentricity"),
            target_parameters["eccentricity"],
            rel_tol=0.0,
            abs_tol=1e-12,
        ):
            raise ValueError(
                f"{planet_id}.eccentricity does not match the DR25 contour generation assumption"
            )
        stellar_mass = (
            10.0 ** target_parameters["logg_cgs"]
            * product_stellar_radius ** 2
            / 10.0 ** 4.437
        )
        expected_period_days = 365.25 * math.sqrt(semimajor_axis ** 3 / stellar_mass)
        if not math.isclose(orbital_period, expected_period_days, rel_tol=0.01, abs_tol=1e-8):
            raise ValueError(
                f"{planet_id}.orbital_period_days is inconsistent with semimajor_axis_au "
                "and the DR25 target stellar mass derived from radius/logg (1% tolerance)"
            )
        pipeline_completeness = _interpolate_verified_kepler_dr25_product(
            validated,
            orbital_period_days=orbital_period,
            planet_radius_earth=planet_radius,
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
        geometric = kepler_dr25_geometric_transit_probability(
            stellar_radius_solar=stellar_radius,
            logg_cgs=target_parameters["logg_cgs"],
            orbital_period_days=orbital_period,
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
            "completeness_model_id": validated["completeness_model_id"],
            "completeness_product_id": product_id,
            "completeness_input_manifest_sha256": validated["product_manifest_sha256"],
            "completeness_contour_sha256": validated["contour_sha256"],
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
        "schema_version": "2.0",
        "operator_id": KEPLER_DR25_OPERATOR_ID,
        "operator_version": KEPLER_DR25_OPERATOR_VERSION,
        "data_release": data_release,
        "root_seed": seed,
        "planet_count": len(rows),
        "detected_candidate_count": detected_count,
        "undetected_planet_count": len(rows) - detected_count,
        "completeness_semantics": (
            "Per-target DR25 conditional recovery probability is interpolated from a hash-verified "
            "NASA KeplerPORTs contour generated from the target window-function FITS, target "
            "one-sigma-depth FITS and shared pipeline-detection-efficiency model. The contour "
            "includes window-function probability and pipeline recovery efficiency but excludes "
            "geometric transit probability."
        ),
        "reliability_semantics": (
            "candidate_reliability_probability is an external, source-declared candidate weight; "
            "it is not computed by this operator and is not included in the detection probability"
        ),
        "completeness_products": [
            {
                "product_id": value["product_id"],
                "target_id": value["target_id"],
                "product_manifest_sha256": value["product_manifest_sha256"],
                "contour_sha256": value["contour_sha256"],
                "completeness_model_id": value["completeness_model_id"],
            }
            for value in sorted(product_provenance.values(), key=lambda item: item["product_id"])
        ],
        "targets_and_planets": rows,
        "assumptions": [
            "Orbital orientations are isotropic.",
            "Circular-orbit geometric transit probability is approximated by (R_star + R_planet)/a.",
            "The target-specific DR25 conditional recovery contour is generated externally with the pinned NASA KeplerPORTs code and the verified source assets listed in each product manifest.",
            "The contour is interpolated linearly in log orbital period and log planet radius; extrapolation outside its grid is forbidden.",
            "Any candidate reliability probability is an external source-declared weight and does not change the physical detection draw.",
            "Eccentricity, grazing-transit classification, multi-planet transit interactions and transit timing variations are not modeled.",
            "False-positive candidate generation and vetting confusion are not simulated.",
        ],
        "unmodeled_selection_effects": [
            "Stellar/target sample selection and target eligibility upstream of the DR25 products.",
            "Uncertainty propagation in the published DR25 window, one-sigma-depth and injection-recovery products.",
            "The external contour-generation calculation is not re-executed or cryptographically authenticated by this adapter; hashes only verify the declared files and supplied contour after construction.",
            "Astrophysical false-positive generation and population-level reliability calibration.",
            "Multi-planet signal interactions, transit timing variations and eccentric orbital geometry.",
        ],
        "not_calibration": (
            "This adapter validates per-target asset byte hashes, the supplied contour-grid digest, "
            "and a pinned NASA KeplerPORTs source revision, then interpolates the externally supplied "
            "contour. These self-declared digests establish input integrity but do not cryptographically "
            "attest that the contour was actually generated by the pinned code. Independent contour "
            "reproduction or a separately authenticated generation attestation is still required. "
            "GenosX does not reimplement the injection-recovery model, download official products or "
            "claim an empirical occurrence-rate result."
        ),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    payload["observation_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return payload


__all__ = [
    "KEPLER_DR25_OPERATOR_ID",
    "KEPLER_DR25_OPERATOR_VERSION",
    "KEPLER_DR25_COMPLETENESS_MODEL_ID",
    "compute_kepler_dr25_contour_sha256",
    "compute_kepler_dr25_product_manifest_sha256",
    "verify_kepler_dr25_completeness_product",
    "build_kepler_dr25_completeness_product",
    "interpolate_kepler_dr25_completeness",
    "circular_geometric_transit_probability",
    "simulate_kepler_dr25_observations",
]

