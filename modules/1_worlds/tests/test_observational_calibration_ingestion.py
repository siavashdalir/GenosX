from __future__ import annotations

from pathlib import Path

import pytest

from module1_world_engine.calibration import load_lupus_2016


def _fixed_row(width: int, values: list[tuple[int, int, str]]) -> str:
    chars = [" "] * width
    for start, end, value in values:
        field_width = end - start + 1
        if len(value) > field_width:
            raise ValueError((start, end, value))
        padded = value.ljust(field_width) if start == 1 else value.rjust(field_width)
        chars[start - 1 : end] = list(padded)
    return "".join(chars)


def _write_catalog(root: Path, *, mismatch: bool = False, duplicate: bool = False) -> None:
    root.mkdir(parents=True, exist_ok=True)
    star_rows = [
        _fixed_row(38, [(1, 17, "Sz 65"), (19, 21, "150"), (23, 26, "M4"),
                        (28, 31, "0.50"), (33, 36, "0.05"), (38, 38, "1")]),
        _fixed_row(38, [(1, 17, "Sz 66"), (19, 21, "150"), (23, 26, "M5"),
                        (28, 31, "0.30"), (33, 36, "0.03"), (38, 38, "1")]),
        _fixed_row(38, [(1, 17, "Sz 67"), (19, 21, "200"), (23, 26, "M3"),
                        (28, 31, "0.80"), (33, 36, "0.08"), (38, 38, "2")]),
    ]
    continuum_rows = [
        _fixed_row(111, [
            (1, 17, "Sz 65"), (19, 20, "15"), (22, 23, "42"), (25, 29, "12.34"),
            (31, 31, "-"), (32, 33, "34"), (35, 36, "56"), (38, 42, "12.3"),
            (44, 49, "-0.60"), (51, 55, "0.25"), (57, 62, "0.30"),
            (64, 70, "0.100"), (72, 78, "0.005"), (80, 82, "45"),
            (84, 86, "2"), (88, 90, "30"), (92, 94, "3"),
            (96, 103, "-0.240"), (105, 111, "0.040"),
        ]),
        _fixed_row(111, [
            (1, 17, "Sz 66"), (19, 20, "15"), (22, 23, "42"), (25, 29, "13.34"),
            (31, 31, "-"), (32, 33, "34"), (35, 36, "56"), (38, 42, "12.3"),
            (44, 49, "12.50"), (51, 55, "0.30"), (57, 62, "0.30"),
            (64, 70, "0.200"), (72, 78, "0.010"), (80, 82, "45"),
            (84, 86, "2"), (88, 90, "30"), (92, 94, "3"),
            (96, 103, "4.200"), (105, 111, "0.400"),
        ]),
    ]
    gas_rows = [
        _fixed_row(51, [
            (1, 17, "Sz 65"), (20, 23, "66"), (25, 27, "42"),
            (29, 29, "<"), (30, 33, "90"), (35, 37, "45"),
            (39, 39, "<"), (40, 42, "0.1"), (44, 46, "0.0"), (48, 51, "1.0"),
        ]),
        _fixed_row(51, [
            (1, 17, "Sz 66"), (19, 19, "<"), (20, 23, "153"), (25, 27, "45"),
            (30, 33, "120"), (35, 37, "50"), (40, 42, "0.2"),
            (44, 46, "0.0"), (48, 51, "3.1"),
        ]),
    ]
    if duplicate:
        continuum_rows.append(continuum_rows[0])
    if mismatch:
        gas_rows[1] = _fixed_row(51, [(1, 17, "Unknown"), (20, 23, "100"), (25, 27, "20")])
    (root / "table1.dat").write_text("\n".join(star_rows) + "\n", encoding="utf-8")
    (root / "table2.dat").write_text("\n".join(continuum_rows) + "\n", encoding="utf-8")
    (root / "table3.dat").write_text("\n".join(gas_rows) + "\n", encoding="utf-8")


def test_lupus_2016_import_preserves_parent_sample_limits_and_signed_flux(tmp_path: Path) -> None:
    _write_catalog(tmp_path)
    catalog = load_lupus_2016(tmp_path)
    assert catalog.catalog_id == "J/ApJ/828/46"
    assert catalog.parent_sample_count == 3
    assert catalog.observed_target_count == 2
    assert catalog.absolute_flux_calibration_fraction == pytest.approx(0.10)
    assert catalog.continuum_statistical_error_excludes_calibration is True

    by_name = {target.source_name: target for target in catalog.targets}
    assert by_name["Sz 67"].observed_by_alma is False
    assert by_name["Sz 67"].continuum is None
    assert by_name["Sz 65"].observed_by_alma is True
    assert by_name["Sz 65"].continuum["continuum_flux_890um_mjy"] == pytest.approx(-0.60)
    assert by_name["Sz 65"].continuum["reported_dust_mass_mars"] == pytest.approx(-0.240)
    assert by_name["Sz 65"].continuum["reported_dust_mass_statistical_uncertainty_mars"] == pytest.approx(0.040)
    assert by_name["Sz 65"].gas["fc18o_limit_flag"] == "<"
    assert by_name["Sz 65"].gas["gas_mass_limit_flag"] == "<"
    assert by_name["Sz 65"].gas["reported_gas_mass_lower_jupiter"] == pytest.approx(0.0)


def test_lupus_2016_import_rejects_duplicate_source_rows(tmp_path: Path) -> None:
    _write_catalog(tmp_path, duplicate=True)
    with pytest.raises(ValueError, match="duplicate source identifier"):
        load_lupus_2016(tmp_path)


def test_lupus_2016_import_rejects_mismatched_observation_tables(tmp_path: Path) -> None:
    _write_catalog(tmp_path, mismatch=True)
    with pytest.raises(ValueError, match="continuum/gas source sets differ"):
        load_lupus_2016(tmp_path)


def test_lupus_2016_import_requires_all_published_tables(tmp_path: Path) -> None:
    (tmp_path / "table1.dat").write_text("Sz 65\n", encoding="utf-8")
    with pytest.raises(FileNotFoundError):
        load_lupus_2016(tmp_path)
