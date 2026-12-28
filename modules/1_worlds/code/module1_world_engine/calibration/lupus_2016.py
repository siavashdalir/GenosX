"""Importer for CDS/VizieR Lupus ALMA Survey I fixed-width tables.

This offline importer preserves published values, limit flags, and the
distinction between the parent sample and targets actually observed. It does
not infer detections, replace reported uncertainties, or fit model priors.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import math
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping


@dataclass(frozen=True, slots=True)
class _Field:
    name: str
    start: int
    end: int
    kind: str = "str"


@dataclass(frozen=True, slots=True)
class Lupus2016Target:
    source_name: str
    stellar: Mapping[str, Any]
    continuum: Mapping[str, Any] | None
    gas: Mapping[str, Any] | None

    @property
    def observed_by_alma(self) -> bool:
        return self.continuum is not None


@dataclass(frozen=True, slots=True)
class Lupus2016Catalog:
    catalog_id: str
    paper_doi: str
    parent_sample_count: int
    observed_target_count: int
    absolute_flux_calibration_fraction: float
    continuum_statistical_error_excludes_calibration: bool
    source_table_row_counts: Mapping[str, int]
    expected_table_row_counts: Mapping[str, int]
    source_table_sha256: Mapping[str, str]
    row_counts_match_reference: bool
    row_count_warnings: tuple[str, ...]
    detection_counts: Mapping[str, int]
    expected_detection_counts: Mapping[str, int]
    detection_counts_match_reference: bool
    detection_count_warnings: tuple[str, ...]
    targets: tuple[Lupus2016Target, ...]


_REFERENCE_TABLE_ROW_COUNTS = MappingProxyType({
    "table1.dat": 93,
    "table2.dat": 89,
    "table3.dat": 89,
})
_REFERENCE_DETECTION_COUNTS = MappingProxyType({
    "continuum_3sigma": 62,
    "f13co": 36,
    "c18o": 11,
})


_STELLAR_FIELDS = (
    _Field("source_name", 1, 17),
    _Field("distance_pc", 19, 21, "int"),
    _Field("spectral_type", 23, 26),
    _Field("stellar_mass_solar", 28, 31, "float"),
    _Field("stellar_mass_statistical_uncertainty_solar", 33, 36, "float"),
    _Field("stellar_mass_reference_code", 38, 38, "int"),
)

_CONTINUUM_FIELDS = (
    _Field("source_name", 1, 17),
    _Field("ra_hour", 19, 20, "int"),
    _Field("ra_minute", 22, 23, "int"),
    _Field("ra_second", 25, 29, "float"),
    _Field("dec_sign", 31, 31),
    _Field("dec_degree", 32, 33, "int"),
    _Field("dec_arcminute", 35, 36, "int"),
    _Field("dec_arcsecond", 38, 42, "float"),
    _Field("continuum_flux_890um_mjy", 44, 49, "float"),
    _Field("continuum_flux_statistical_uncertainty_mjy", 51, 55, "float"),
    _Field("image_rms_mjy_per_beam", 57, 62, "float"),
    _Field("gaussian_semimajor_axis_arcsec", 64, 70, "float"),
    _Field("gaussian_semimajor_axis_uncertainty_arcsec", 72, 78, "float"),
    _Field("position_angle_deg", 80, 82, "float"),
    _Field("position_angle_uncertainty_deg", 84, 86, "float"),
    _Field("inclination_deg", 88, 90, "float"),
    _Field("inclination_uncertainty_deg", 92, 94, "float"),
    _Field("reported_dust_mass_mars", 96, 103, "float"),
    _Field("reported_dust_mass_statistical_uncertainty_mars", 105, 111, "float"),
)

_GAS_FIELDS = (
    _Field("source_name", 1, 17),
    _Field("f13co_limit_flag", 19, 19),
    _Field("f13co_integrated_flux_mjy_km_s", 20, 23, "float"),
    _Field("f13co_statistical_uncertainty_mjy_km_s", 25, 27, "float"),
    _Field("fc18o_limit_flag", 29, 29),
    _Field("fc18o_integrated_flux_mjy_km_s", 30, 33, "float"),
    _Field("fc18o_statistical_uncertainty_mjy_km_s", 35, 37, "float"),
    _Field("gas_mass_limit_flag", 39, 39),
    _Field("reported_gas_mass_mean_jupiter", 40, 42, "float"),
    _Field("reported_gas_mass_lower_jupiter", 44, 46, "float"),
    _Field("reported_gas_mass_upper_jupiter", 48, 51, "float"),
)


def _parse_value(raw: str, kind: str, *, path: Path, line_number: int, field: str) -> Any:
    value = raw.strip()
    if not value:
        return None
    if kind == "str":
        return value
    try:
        if kind == "int":
            return int(value)
        if kind == "float":
            parsed = float(value.replace("D", "E").replace("d", "e"))
        else:
            raise ValueError(f"Unsupported field kind {kind!r} for {field}")
    except ValueError as exc:
        raise ValueError(
            f"{path}:{line_number}: invalid {kind} value {value!r} for {field}"
        ) from exc
    if not math.isfinite(parsed):
        raise ValueError(
            f"{path}:{line_number}: non-finite float value {value!r} for {field}"
        )
    return parsed


def _read_fixed_width_table(path: Path, fields: tuple[_Field, ...]) -> tuple[Mapping[str, Any], ...]:
    if not path.is_file():
        raise FileNotFoundError(path)
    rows: list[Mapping[str, Any]] = []
    seen: set[str] = set()
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        stripped = line.strip()
        if not stripped or line.lstrip().startswith("#") or set(stripped) <= {"-", "="}:
            continue
        source_name = line[:17].strip()
        if not source_name or source_name.lower() in {"name", "source"}:
            continue
        row: dict[str, Any] = {"_line_number": line_number, "_raw_line": line}
        for field in fields:
            row[field.name] = _parse_value(
                line[field.start - 1 : field.end],
                field.kind,
                path=path,
                line_number=line_number,
                field=field.name,
            )
        if row.get("source_name") != source_name:
            raise ValueError(f"{path}:{line_number}: source-name field is inconsistent")
        if source_name in seen:
            raise ValueError(f"{path}:{line_number}: duplicate source identifier {source_name!r}")
        seen.add(source_name)
        rows.append(MappingProxyType(row))
    if not rows:
        raise ValueError(f"{path}: no fixed-width data records found")
    return tuple(rows)


def _index(rows: tuple[Mapping[str, Any], ...], table_name: str) -> dict[str, Mapping[str, Any]]:
    indexed: dict[str, Mapping[str, Any]] = {}
    for row in rows:
        name = row["source_name"]
        if name in indexed:
            raise ValueError(f"{table_name}: duplicate source identifier {name!r}")
        indexed[name] = row
    return indexed


def load_lupus_2016(directory: str | Path) -> Lupus2016Catalog:
    """Load table1.dat, table2.dat and table3.dat from CDS/VizieR J/ApJ/828/46.

    The 93-object parent selection (table 1) is retained in full. The 89
    objects in tables 2 and 3 have ALMA measurements in the paper; five were
    not observed by the Cycle-2 program, but existing ALMA data were used for
    Sz 82. The four parent-sample objects absent from tables 2 and 3 therefore
    remain unobserved in this catalog and are not treated as nondetections.
    Nondetections among measured targets retain signed fluxes and explicit
    limit flags. MDust and e_MDust are preserved in Martian masses (Mgeo).
    """
    root = Path(directory)
    table_paths = {
        "table1.dat": root / "table1.dat",
        "table2.dat": root / "table2.dat",
        "table3.dat": root / "table3.dat",
    }
    stellar_rows = _read_fixed_width_table(table_paths["table1.dat"], _STELLAR_FIELDS)
    continuum_rows = _read_fixed_width_table(table_paths["table2.dat"], _CONTINUUM_FIELDS)
    gas_rows = _read_fixed_width_table(table_paths["table3.dat"], _GAS_FIELDS)
    stellar = _index(stellar_rows, "table1.dat")
    continuum = _index(continuum_rows, "table2.dat")
    gas = _index(gas_rows, "table3.dat")

    if set(continuum) != set(gas):
        raise ValueError("Lupus 2016 continuum/gas source sets differ")
    unknown = (set(continuum) | set(gas)) - set(stellar)
    if unknown:
        raise ValueError(f"Observation tables contain unknown stellar targets: {sorted(unknown)}")

    targets = tuple(
        Lupus2016Target(
            source_name=name,
            stellar=stellar_row,
            continuum=continuum.get(name),
            gas=gas.get(name),
        )
        for name, stellar_row in stellar.items()
    )
    row_counts = {
        "table1.dat": len(stellar_rows),
        "table2.dat": len(continuum_rows),
        "table3.dat": len(gas_rows),
    }
    row_count_warnings = tuple(
        f"{name}: found {row_counts[name]} rows; CDS reference lists {expected}."
        for name, expected in _REFERENCE_TABLE_ROW_COUNTS.items()
        if row_counts[name] != expected
    )
    source_hashes = {
        name: hashlib.sha256(path.read_bytes()).hexdigest()
        for name, path in table_paths.items()
    }
    detection_counts = {
        "continuum_3sigma": sum(
            row["continuum_flux_890um_mjy"] is not None
            and row["continuum_flux_statistical_uncertainty_mjy"] is not None
            and row["continuum_flux_890um_mjy"]
            > 3.0 * row["continuum_flux_statistical_uncertainty_mjy"]
            for row in continuum_rows
        ),
        "f13co": sum(
            row["f13co_limit_flag"] is None
            and row["f13co_integrated_flux_mjy_km_s"] is not None
            for row in gas_rows
        ),
        "c18o": sum(
            row["fc18o_limit_flag"] is None
            and row["fc18o_integrated_flux_mjy_km_s"] is not None
            for row in gas_rows
        ),
    }
    detection_count_warnings = tuple(
        f"{name}: computed {detection_counts[name]} detections; paper reports {expected}."
        for name, expected in _REFERENCE_DETECTION_COUNTS.items()
        if detection_counts[name] != expected
    )

    return Lupus2016Catalog(
        catalog_id="J/ApJ/828/46",
        paper_doi="10.3847/0004-637X/828/1/46",
        parent_sample_count=len(stellar),
        observed_target_count=len(continuum),
        absolute_flux_calibration_fraction=0.10,
        continuum_statistical_error_excludes_calibration=True,
        source_table_row_counts=MappingProxyType(row_counts),
        expected_table_row_counts=_REFERENCE_TABLE_ROW_COUNTS,
        source_table_sha256=MappingProxyType(source_hashes),
        row_counts_match_reference=not row_count_warnings,
        row_count_warnings=row_count_warnings,
        detection_counts=MappingProxyType(detection_counts),
        expected_detection_counts=_REFERENCE_DETECTION_COUNTS,
        detection_counts_match_reference=not detection_count_warnings,
        detection_count_warnings=detection_count_warnings,
        targets=targets,
    )
