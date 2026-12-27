"""Reproducible descriptive statistics for synthetic planetary-system ensembles.

EV-03 diagnoses the current formation model. It does not compare to observed
exoplanet catalogues or claim occurrence-rate calibration; those are EV-04/EV-05.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import statistics
from pathlib import Path
from typing import Any, Iterable, Mapping


GENERATOR_VERSION = "ev03-ensemble-statistics-1.2"


def _as_dict(system: Any) -> dict[str, Any]:
    return system.to_dict() if hasattr(system, "to_dict") else dict(system)


def _number(value: Any, field: str) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be numeric") from exc
    if not math.isfinite(result):
        raise ValueError(f"{field} must be finite")
    return result


def _quantile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    if not 0.0 <= q <= 1.0:
        raise ValueError("quantile probability must be in [0, 1]")
    ordered = sorted(values)
    position = (len(ordered) - 1) * q
    low = int(math.floor(position))
    high = int(math.ceil(position))
    if low == high:
        return ordered[low]
    fraction = position - low
    return ordered[low] * (1.0 - fraction) + ordered[high] * fraction


def _histogram(values: list[float], bins: int = 16) -> dict[str, Any]:
    if bins < 1:
        raise ValueError("histogram bins must be positive")
    if not values:
        return {"edges": [], "counts": []}
    low, high = min(values), max(values)
    if math.isclose(low, high):
        width = max(abs(low) * 0.05, 0.5)
        low, high = low - width, high + width
    width = (high - low) / bins
    edges = [low + i * width for i in range(bins + 1)]
    counts = [0] * bins
    for value in values:
        index = min(bins - 1, max(0, int((value - low) / width)))
        counts[index] += 1
    return {"edges": edges, "counts": counts}


def _distribution(values: list[float], *, bins: int = 16) -> dict[str, Any]:
    if not values:
        return {
            "sample_count": 0, "missing_count": 0, "excluded_count": 0,
            "mean": None, "std_population": None,
            "min": None, "max": None, "quantiles": {},
            "histogram": {"edges": [], "counts": []},
        }
    return {
        "sample_count": len(values),
        "missing_count": 0,
        "excluded_count": 0,
        "mean": statistics.fmean(values),
        "std_population": statistics.pstdev(values),
        "min": min(values),
        "max": max(values),
        "quantiles": {
            "p05": _quantile(values, 0.05),
            "p25": _quantile(values, 0.25),
            "p50": _quantile(values, 0.50),
            "p75": _quantile(values, 0.75),
            "p95": _quantile(values, 0.95),
        },
        "histogram": _histogram(values, bins),
    }


def _pearson(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) != len(ys) or len(xs) < 3:
        return None
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    dx, dy = [x - mx for x in xs], [y - my for y in ys]
    denom = math.sqrt(sum(x*x for x in dx) * sum(y*y for y in dy))
    if denom <= 0:
        return None
    return sum(x*y for x, y in zip(dx, dy)) / denom


def _average_ranks(values: list[float]) -> list[float]:
    """Return 1-based average ranks, preserving tied-value groups."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    start = 0
    while start < len(order):
        end = start + 1
        while end < len(order) and values[order[end]] == values[order[start]]:
            end += 1
        average = ((start + 1) + end) / 2.0
        for position in range(start, end):
            ranks[order[position]] = average
        start = end
    return ranks


def _spearman(xs: list[float], ys: list[float]) -> float | None:
    """Spearman rank correlation with average ranks for ties."""
    if len(xs) != len(ys) or len(xs) < 3:
        return None
    return _pearson(_average_ranks(xs), _average_ranks(ys))


def _wilson_interval(successes: int, total: int, z: float = 1.959963984540054) -> list[float] | None:
    if total <= 0:
        return None
    p = successes / total
    z2 = z * z
    denom = 1.0 + z2 / total
    center = (p + z2 / (2.0 * total)) / denom
    half = z * math.sqrt((p * (1.0 - p) / total) + z2 / (4.0 * total * total)) / denom
    return [max(0.0, center - half), min(1.0, center + half)]


def _bootstrap_mean_interval(
    values: list[float], *, seed: int, replicates: int = 500, confidence: float = 0.95
) -> list[float] | None:
    if not values:
        return None
    if replicates < 1 or not 0.0 < confidence < 1.0:
        raise ValueError("bootstrap replicates/confidence are invalid")
    rng = random.Random(seed)
    n = len(values)
    means = [
        statistics.fmean(values[rng.randrange(n)] for _ in range(n))
        for _ in range(replicates)
    ]
    alpha = (1.0 - confidence) / 2.0
    return [_quantile(means, alpha), _quantile(means, 1.0 - alpha)]


def _normalise_systems(systems: Iterable[Any]) -> list[dict[str, Any]]:
    rows = []
    seen_ids: set[str] = set()
    for source in systems:
        system = _as_dict(source)
        system_id = str(system.get("system_id", ""))
        if not system_id or system_id in seen_ids:
            raise ValueError(f"system_id is missing or duplicated: {system_id!r}")
        seen_ids.add(system_id)
        star = dict(system.get("star", {}))
        disk = dict(system.get("disk", {}))
        planets = list(system.get("planets", []))
        star_mass = _number(star.get("mass_solar"), f"{system_id}.star.mass_solar")
        metallicity = _number(disk.get("metallicity_dex", star.get("metallicity_dex", 0.0)),
                              f"{system_id}.metallicity_dex")
        disk_mass = _number(disk.get("initial_mass_solar"), f"{system_id}.disk.initial_mass_solar")
        disk_solids = _number(disk.get("solid_mass_earth"), f"{system_id}.disk.solid_mass_earth")
        lifetime = _number(disk.get("lifetime_myr"), f"{system_id}.disk.lifetime_myr")
        characteristic_radius = _number(
            disk.get("characteristic_radius_au"), f"{system_id}.disk.characteristic_radius_au"
        )
        if star_mass <= 0 or disk_mass < 0 or disk_solids < 0 or lifetime < 0 or characteristic_radius <= 0:
            raise ValueError(f"{system_id} has negative or non-positive stellar/disk properties")
        normalised_planets = []
        for index, planet in enumerate(planets):
            mass = _number(planet.get("mass_earth"), f"{system_id}.planet[{index}].mass_earth")
            radius = _number(planet.get("radius_earth"), f"{system_id}.planet[{index}].radius_earth")
            orbit = _number(planet.get("orbital_au"), f"{system_id}.planet[{index}].orbital_au")
            if min(mass, radius, orbit) <= 0:
                raise ValueError(f"{system_id}.planet[{index}] has non-positive mass/radius/orbit")
            period = math.sqrt(orbit**3 / star_mass) * 365.256
            normalised_planets.append({
                "planet_id": str(planet.get("planet_id", f"{system_id}_planet_{index+1:02d}")),
                "mass_earth": mass, "radius_earth": radius,
                "orbital_au": orbit, "orbital_period_days": period,
            })
        normalised_planets.sort(key=lambda row: row["orbital_au"])
        period_ratios = [
            normalised_planets[i+1]["orbital_period_days"] / normalised_planets[i]["orbital_period_days"]
            for i in range(len(normalised_planets) - 1)
        ]
        star_mass_earth = star_mass * 332946.0
        hill_spacings = []
        for inner, outer in zip(normalised_planets, normalised_planets[1:]):
            mean_a = (inner["orbital_au"] + outer["orbital_au"]) / 2.0
            mutual_hill = mean_a * (
                (inner["mass_earth"] + outer["mass_earth"]) / (3.0 * star_mass_earth)
            ) ** (1.0 / 3.0)
            hill_spacings.append((outer["orbital_au"] - inner["orbital_au"]) / mutual_hill)
        events = list(system.get("formation_events", []))
        capped = any(e.get("event_type") == "EMBRYO_RESOLUTION_CAP_REACHED" for e in events)
        budget = next((e for e in events if e.get("event_type") == "SOLID_MASS_BUDGET"), {})
        bias_names = sorted({
            "earth_familiar_target"
            for event in events
            if event.get("event_type") == "EARTH_FAMILIAR_CONDITIONAL_FORMATION_PRIOR"
        })
        rows.append({
            "system_id": system_id,
            "population_biases": bias_names,
            "population_stratum": "conditioned:" + ",".join(bias_names) if bias_names else "unconditioned",
            "seed": int(system.get("seed", 0)),
            "star_mass_solar": star_mass,
            "star_age_myr": _number(star.get("age_myr", 0.0), f"{system_id}.star.age_myr"),
            "metallicity_dex": metallicity,
            "disk_mass_solar": disk_mass,
            "disk_solid_mass_earth": disk_solids,
            "disk_lifetime_myr": lifetime,
            "disk_characteristic_radius_au": characteristic_radius,
            "planet_count": len(normalised_planets),
            "zero_planet_system": len(normalised_planets) == 0,
            "total_planet_mass_earth": sum(p["mass_earth"] for p in normalised_planets),
            "planets": normalised_planets,
            "adjacent_period_ratios": period_ratios,
            "mutual_hill_spacing": hill_spacings,
            "resolution_capped": capped,
            "mass_accounting_complete": bool(budget.get("mass_accounting_complete", not capped)),
        })
    if not rows:
        raise ValueError("EV-03 requires at least one system")
    return rows


def _stratified_system_summary(
    rows: list[dict[str, Any]], predictor: str, *, groups: int = 4
) -> list[dict[str, Any]]:
    """Create deterministic rank-based quantile strata without dropping ties."""
    ordered = sorted(rows, key=lambda row: (float(row[predictor]), row["system_id"]))
    group_count = min(max(1, int(groups)), len(ordered))
    output = []
    for index in range(group_count):
        start = index * len(ordered) // group_count
        end = (index + 1) * len(ordered) // group_count
        subset = ordered[start:end]
        values = [float(row[predictor]) for row in subset]
        output.append({
            "stratum": f"q{index + 1}",
            "sample_count": len(subset),
            "predictor_min": min(values),
            "predictor_max": max(values),
            "mean_planets_per_system": statistics.fmean(row["planet_count"] for row in subset),
            "zero_planet_fraction": sum(row["zero_planet_system"] for row in subset) / len(subset),
            "mean_total_planet_mass_earth": statistics.fmean(row["total_planet_mass_earth"] for row in subset),
            "system_ids": [row["system_id"] for row in subset],
        })
    return output


def summarize_ensemble(
    systems: Iterable[Any], *, root_seed: int, configuration_sha256: str,
    bootstrap_seed: int | None = None, bootstrap_replicates: int = 500,
    histogram_bins: int = 16,
    audit_results: Iterable[Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build deterministic EV-03 descriptive statistics from generated systems."""
    rows = _normalise_systems(systems)
    n = len(rows)
    audits = list(audit_results or [])
    audit_by_id = {}
    for audit in audits:
        system_id = str(audit.get("system_id", ""))
        if not system_id or system_id in audit_by_id:
            raise ValueError(f"audit system_id is missing or duplicated: {system_id!r}")
        audit_by_id[system_id] = dict(audit)
    unknown_audits = sorted(set(audit_by_id) - {row["system_id"] for row in rows})
    if unknown_audits:
        raise ValueError(f"audit results reference unknown systems: {unknown_audits}")
    for row in rows:
        audit = audit_by_id.get(row["system_id"])
        if audit is None:
            row["audit_status"] = "not_run"
        elif audit.get("status") == "failed" or audit.get("error"):
            row["audit_status"] = "failed"
        elif audit.get("status") == "incomplete" or not audit.get("embryo_mass_ledger_complete"):
            row["audit_status"] = "incomplete"
        elif audit.get("status") == "passed" and audit.get("embryo_mass_ledger_complete") is True:
            row["audit_status"] = "passed"
        else:
            row["audit_status"] = "invalid_result"
        row["audit_error"] = None if audit is None else audit.get("error")
    input_system_count = len(rows)
    unconditioned_rows = [row for row in rows if not row["population_biases"]]
    conditioned_rows = [row for row in rows if row["population_biases"]]
    # Primary population statistics must not mix intentionally conditioned
    # design-bias systems into an unconditioned synthetic population.
    stats_rows = unconditioned_rows if unconditioned_rows else rows
    primary_stratum = "unconditioned" if unconditioned_rows else "conditioned_only_no_unconditioned_baseline"
    n = len(stats_rows)
    all_planet_rows = [planet for system in rows for planet in system["planets"]]
    planet_rows = [planet for system in stats_rows for planet in system["planets"]]
    zero_count = sum(system["zero_planet_system"] for system in stats_rows)
    count_values = [float(system["planet_count"]) for system in stats_rows]
    multiplicity: dict[str, int] = {}
    for system in stats_rows:
        key = str(system["planet_count"])
        multiplicity[key] = multiplicity.get(key, 0) + 1
    mass_values = [p["mass_earth"] for p in planet_rows]
    radius_values = [p["radius_earth"] for p in planet_rows]
    orbit_values = [p["orbital_au"] for p in planet_rows]
    period_values = [p["orbital_period_days"] for p in planet_rows]
    period_ratios = [x for system in stats_rows for x in system["adjacent_period_ratios"]]
    hill_spacings = [x for system in stats_rows for x in system["mutual_hill_spacing"]]
    seed = int(root_seed if bootstrap_seed is None else bootstrap_seed)
    correlations = {}
    predictors = ("star_mass_solar", "metallicity_dex", "disk_mass_solar", "disk_solid_mass_earth", "disk_lifetime_myr")
    outcomes = ("planet_count", "total_planet_mass_earth")
    for predictor in predictors:
        correlations[predictor] = {}
        for outcome in outcomes:
            xs = [float(r[predictor]) for r in stats_rows]
            ys = [float(r[outcome]) for r in stats_rows]
            correlations[predictor][outcome] = {
                "coefficient": _pearson(xs, ys),
                "pearson": _pearson(xs, ys),
                "spearman": _spearman(xs, ys),
                "sample_count": len(xs),
                "missing_count": 0,
                "excluded_count": input_system_count - n,
            }
    return {
        "schema_version": "1.2",
        "milestone": "EV-03",
        "status": "synthetic_model_diagnostics_not_observational_calibration",
        "generator_version": GENERATOR_VERSION,
        "root_seed": int(root_seed),
        "bootstrap_seed": seed,
        "bootstrap_replicates": int(bootstrap_replicates),
        "configuration_sha256": str(configuration_sha256),
        "sample_size_interpretation": "exploratory_small_sample" if n < 30 else "descriptive_synthetic_sample",
        "statistical_methods": {
            "quantiles": "linear_interpolation_type_7",
            "histograms": "equal_width_bins_over_observed_range; edges_are_included_per_distribution",
            "zero_planet_fraction_interval": "wilson_score_95_percent",
            "bootstrap_interval": "percentile_bootstrap_mean_95_percent",
            "bootstrap_unit": "whole_systems",
            "correlation": "pearson_and_spearman_descriptive_not_causal; spearman_uses_average_ranks_for_ties",
            "stratification": "rank_based_quartiles_with_system_id_tiebreak",
        },
        "system_count": n,
        "input_system_count": input_system_count,
        "planet_count": len(planet_rows),
        "input_planet_count": len(all_planet_rows),
        "population_bias_policy": {
            "primary_statistics_stratum": primary_stratum,
            "conditioned_records_excluded_from_unconditioned_primary_statistics": bool(unconditioned_rows),
            "conditioned_records_are_reported_separately": True,
        },
        "population_bias_strata": {
            "unconditioned": {
                "sample_count": len(unconditioned_rows),
                "system_ids": [row["system_id"] for row in unconditioned_rows],
                "planet_count": sum(row["planet_count"] for row in unconditioned_rows),
            },
            "conditioned": {
                "sample_count": len(conditioned_rows),
                "system_ids": [row["system_id"] for row in conditioned_rows],
                "planet_count": sum(row["planet_count"] for row in conditioned_rows),
                "biases": sorted({bias for row in conditioned_rows for bias in row["population_biases"]}),
            },
        },
        "sample_accounting": {
            "systems": {"input_count": input_system_count, "included_count": n, "missing_count": 0, "excluded_count": input_system_count - n},
            "planets": {"input_count": len(all_planet_rows), "included_count": len(planet_rows), "missing_count": 0, "excluded_count": len(all_planet_rows) - len(planet_rows)},
        },
        "zero_planet_fraction_sample_count": n,
        "zero_planet_fraction_missing_count": 0,
        "zero_planet_fraction_excluded_count": input_system_count - n,
        "zero_planet_systems": zero_count,
        "zero_planet_fraction": zero_count / n,
        "zero_planet_fraction_wilson_95": _wilson_interval(zero_count, n),
        "zero_planet_fraction_bootstrap_mean_95": _bootstrap_mean_interval(
            [1.0 if r["zero_planet_system"] else 0.0 for r in stats_rows],
            seed=seed, replicates=bootstrap_replicates,
        ),
        "multiplicity_distribution_system_weighted": dict(sorted(multiplicity.items(), key=lambda x: int(x[0]))),
        "multiplicity_probability_distribution_system_weighted": {
            key: count / n for key, count in sorted(multiplicity.items(), key=lambda x: int(x[0]))
        },
        "system_weighted": {
            "planets_per_system": _distribution(count_values, bins=histogram_bins),
            "total_planet_mass_earth": _distribution([r["total_planet_mass_earth"] for r in stats_rows], bins=histogram_bins),
            "stellar_mass_solar": _distribution([r["star_mass_solar"] for r in stats_rows], bins=histogram_bins),
            "stellar_age_myr": _distribution([r["star_age_myr"] for r in stats_rows], bins=histogram_bins),
            "metallicity_dex": _distribution([r["metallicity_dex"] for r in stats_rows], bins=histogram_bins),
            "disk_mass_solar": _distribution([r["disk_mass_solar"] for r in stats_rows], bins=histogram_bins),
            "disk_solid_mass_earth": _distribution([r["disk_solid_mass_earth"] for r in stats_rows], bins=histogram_bins),
            "disk_lifetime_myr": _distribution([r["disk_lifetime_myr"] for r in stats_rows], bins=histogram_bins),
            "disk_characteristic_radius_au": _distribution(
                [r["disk_characteristic_radius_au"] for r in stats_rows], bins=histogram_bins
            ),
        },
        "planet_weighted": {
            "planet_mass_earth": _distribution(mass_values, bins=histogram_bins),
            "planet_radius_earth": _distribution(radius_values, bins=histogram_bins),
            "orbital_distance_au": _distribution(orbit_values, bins=histogram_bins),
            "orbital_period_days": _distribution(period_values, bins=histogram_bins),
            "adjacent_period_ratio": _distribution(period_ratios, bins=histogram_bins),
            "mutual_hill_spacing": _distribution(hill_spacings, bins=histogram_bins),
        },
        "system_level_correlations": correlations,
        "system_level_correlations_pearson": correlations,  # compatibility alias
        "stratified_system_summaries": {
            predictor: _stratified_system_summary(stats_rows, predictor)
            for predictor in predictors
        },
        "audit_results": audits,
        "quality": {
            "audited_system_count": len(audit_by_id),
            "audit_passed_count": sum(row["audit_status"] == "passed" for row in rows),
            "audit_failed_count": sum(row["audit_status"] == "failed" for row in rows),
            "audit_incomplete_count": sum(row["audit_status"] == "incomplete" for row in rows),
            "audit_invalid_result_count": sum(row["audit_status"] == "invalid_result" for row in rows),
            "audit_failure_or_incomplete_count": sum(
                row["audit_status"] in {"failed", "incomplete", "invalid_result"} for row in rows
            ),
            "audit_not_run_count": sum(row["audit_status"] == "not_run" for row in rows),
            "excluded_system_count": input_system_count - n,
            "statistics_population": "unconditioned_generated_systems_only_when_available_otherwise_conditioned_only",
            "input_system_count": input_system_count,
            "conditioned_system_count": len(conditioned_rows),
            "unconditioned_system_count": len(unconditioned_rows),
            "statistics_are_not_conditioned_on_audit_success": True,
            "systems_with_zero_planets_in_denominator": True,
            "conditioned_design_bias_records_excluded_from_unconditioned_primary_statistics": bool(unconditioned_rows),
            "planet_weighted_and_system_weighted_statistics_separated": True,
            "resolution_capped_system_count": sum(r["resolution_capped"] for r in rows),
            "mass_accounting_incomplete_system_count": sum(not r["mass_accounting_complete"] for r in rows),
            "systems_with_no_adjacent_pairs": sum(not r["adjacent_period_ratios"] for r in rows),
            "observational_comparison_performed": False,
            "detection_bias_correction_performed": False,
            "calibrated_occurrence_claim_permitted": False,
        },
        "system_records": rows,
        "limitations": [
            "EV-03 summarizes synthetic output from the current reduced-order generator only.",
            "No observed exoplanet catalogue is ingested or compared in EV-03.",
            "No transit, radial-velocity, microlensing or imaging selection function is applied.",
            "Pearson and Spearman correlations are descriptive and do not establish causal relationships.",
            "Spearman uses average ranks for tied observations.",
            "Population distributions are not calibrated occurrence-rate predictions.",
        ],
    }


def write_ensemble_artifacts(summary: Mapping[str, Any], output_dir: str | Path) -> dict[str, Any]:
    """Write the compact EV-03 summary, JSONL system table and provenance manifest."""
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    records = list(summary.get("system_records", []))
    summary_payload = {k: v for k, v in summary.items() if k != "system_records"}
    systems_path = root / "systems.jsonl"
    with systems_path.open("w", encoding="utf-8") as stream:
        for record in records:
            stream.write(json.dumps(record, sort_keys=True, allow_nan=False) + "\n")
    summary_path = root / "ensemble_summary.json"
    summary_path.write_text(json.dumps(summary_payload, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    diagnostics = {
        "system_count": len(records),
        "analysis_system_count": summary.get("system_count", len(records)),
        "conditioned_system_ids": [
            r["system_id"] for r in records if r.get("population_biases")
        ],
        "zero_planet_system_ids": [r["system_id"] for r in records if r["zero_planet_system"]],
        "resolution_capped_system_ids": [r["system_id"] for r in records if r["resolution_capped"]],
        "mass_accounting_incomplete_system_ids": [r["system_id"] for r in records if not r["mass_accounting_complete"]],
        "audit_failed_system_ids": [r["system_id"] for r in records if r["audit_status"] == "failed"],
        "audit_incomplete_system_ids": [r["system_id"] for r in records if r["audit_status"] == "incomplete"],
        "audit_invalid_result_system_ids": [r["system_id"] for r in records if r["audit_status"] == "invalid_result"],
        "audit_not_run_system_ids": [r["system_id"] for r in records if r["audit_status"] == "not_run"],
    }
    diagnostics_path = root / "ensemble_diagnostics.json"
    diagnostics_path.write_text(json.dumps(diagnostics, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    manifest = {
        "schema_version": "1.2",
        "milestone": "EV-03",
        "status": summary["status"],
        "generator_version": summary["generator_version"],
        "root_seed": summary["root_seed"],
        "configuration_sha256": summary["configuration_sha256"],
        "system_count": summary["system_count"],
        "input_system_count": summary.get("input_system_count", len(records)),
        "planet_count": summary["planet_count"],
        "input_planet_count": summary.get("input_planet_count", summary["planet_count"]),
        "population_bias_policy": summary.get("population_bias_policy", {}),
        "population_bias_strata": summary.get("population_bias_strata", {}),
        "artifacts": {},
    }
    for name, path in (
        ("systems.jsonl", systems_path),
        ("ensemble_summary.json", summary_path),
        ("ensemble_diagnostics.json", diagnostics_path),
    ):
        manifest["artifacts"][name] = {
            "path": name,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "size_bytes": path.stat().st_size,
        }
    manifest_path = root / "ensemble_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    verification = verify_ensemble_artifacts(output_dir)
    manifest["artifact_verification"] = verification
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    return manifest


def verify_ensemble_artifacts(output_dir: str | Path) -> dict[str, Any]:
    """Independently verify manifest paths, sizes and SHA-256 digests."""
    root = Path(output_dir).expanduser().resolve()
    manifest_path = root / "ensemble_manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"EV-03 manifest not found: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, dict) or not artifacts:
        raise ValueError("EV-03 manifest has no artifact declarations")
    verified = []
    for name, metadata in sorted(artifacts.items()):
        relative = Path(str(metadata.get("path", "")))
        if relative.is_absolute() or not relative.parts or ".." in relative.parts:
            raise ValueError(f"unsafe artifact path for {name!r}: {relative}")
        target = (root / relative).resolve()
        if not target.is_relative_to(root):
            raise ValueError(f"artifact path escapes output root: {name!r}")
        if not target.is_file():
            raise FileNotFoundError(f"declared EV-03 artifact is missing: {name}")
        payload = target.read_bytes()
        actual_hash = hashlib.sha256(payload).hexdigest()
        if actual_hash != metadata.get("sha256"):
            raise ValueError(f"SHA-256 mismatch for EV-03 artifact: {name}")
        if len(payload) != metadata.get("size_bytes"):
            raise ValueError(f"size mismatch for EV-03 artifact: {name}")
        verified.append(name)
    return {"status": "verified", "verified_artifact_count": len(verified), "artifacts": verified}


def run_ensemble_experiment(
    *, count: int, root_seed: int, formation_settings: dict[str, Any],
    output_dir: str | Path, bootstrap_replicates: int = 500,
    bootstrap_seed: int | None = None,
) -> dict[str, Any]:
    """Run the EV-03 generator and summarize it; callers choose the ensemble size."""
    from .system_generation import generate_system_population
    from .ensemble_audit import audit_system

    if not isinstance(count, int) or isinstance(count, bool) or count < 1:
        raise ValueError("EV-03 count must be a positive integer")
    limits = formation_settings.get("limits", {})
    maximum = limits.get("max_systems")
    if maximum is not None and count > int(maximum):
        raise ValueError(f"requested system count {count} exceeds formation limit {maximum}")
    if not isinstance(bootstrap_replicates, int) or isinstance(bootstrap_replicates, bool) or bootstrap_replicates < 1:
        raise ValueError("bootstrap_replicates must be a positive integer")
    try:
        systems = generate_system_population(count=count, root_seed=root_seed, settings=formation_settings)
    except Exception as exc:
        failure_root = Path(output_dir).expanduser()
        failure_root.mkdir(parents=True, exist_ok=True)
        failure_record = {
            "milestone": "EV-03",
            "status": "population_generation_failed",
            "requested_system_count": count,
            "generated_system_count": None,
            "failed_generation_count": count,
            "root_seed": int(root_seed),
            "configuration_sha256": hashlib.sha256(
                json.dumps(formation_settings, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest(),
            "error_type": type(exc).__name__,
            "error": str(exc),
            "statistics_emitted": False,
        }
        (failure_root / "ev03_generation_failure.json").write_text(
            json.dumps(failure_record, indent=2, sort_keys=True, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        raise RuntimeError(
            f"EV-03 population generation failed before system records were available "
            f"(requested_system_count={count}, root_seed={root_seed}); "
            f"failure details: {failure_root / 'ev03_generation_failure.json'}: "
            f"{type(exc).__name__}: {exc}"
        ) from exc
    if len(systems) != count:
        raise RuntimeError(
            f"EV-03 generator returned {len(systems)} systems for {count} requested; "
            "refusing to report a complete population"
        )
    audits = []
    for system in systems:
        try:
            audit = audit_system(system)
            audit["status"] = "passed" if audit["embryo_mass_ledger_complete"] else "incomplete"
        except Exception as exc:
            audit = {
                "system_id": system.system_id,
                "status": "failed",
                "embryo_mass_ledger_complete": False,
                "error_type": type(exc).__name__,
                "error": str(exc),
            }
        audits.append(audit)
    if any(not audit["embryo_mass_ledger_complete"] for audit in audits):
        status = "completed_with_audit_warnings"
    else:
        status = "completed"
    config_hash = hashlib.sha256(
        json.dumps(formation_settings, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    summary = summarize_ensemble(
        systems, root_seed=root_seed, configuration_sha256=config_hash,
        bootstrap_seed=bootstrap_seed, bootstrap_replicates=bootstrap_replicates,
        audit_results=audits,
    )
    summary["status"] = status
    manifest = write_ensemble_artifacts(summary, output_dir)
    manifest["requested_system_count"] = count
    manifest["generated_system_count"] = len(systems)
    manifest["failed_generation_count"] = 0
    manifest["formation_settings"] = formation_settings
    manifest["bootstrap_seed"] = int(root_seed if bootstrap_seed is None else bootstrap_seed)
    manifest["bootstrap_replicates"] = int(bootstrap_replicates)
    manifest["system_seeds"] = [
        {"system_id": row["system_id"], "seed": row["seed"]}
        for row in summary["system_records"]
    ]
    manifest_path = Path(output_dir) / "ensemble_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, required=True)
    parser.add_argument("--seed", type=int, default=12345)
    parser.add_argument("--bootstrap-seed", type=int)
    parser.add_argument("--bootstrap-replicates", type=int, default=500)
    parser.add_argument("--formation-json", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    settings = json.loads(args.formation_json.read_text(encoding="utf-8"))
    manifest = run_ensemble_experiment(
        count=args.count, root_seed=args.seed, formation_settings=settings,
        output_dir=args.output, bootstrap_seed=args.bootstrap_seed,
        bootstrap_replicates=args.bootstrap_replicates,
    )
    print(json.dumps(manifest, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
