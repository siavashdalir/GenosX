from __future__ import annotations

import hashlib

import pytest

from module1_world_engine.calibration.lupus_2016 import load_lupus_2016


def _fixed_line(width: int, fields: dict[tuple[int, int], str]) -> str:
    chars = [" "] * width
    for (start, end), value in fields.items():
        if len(value) > end - start + 1:
            raise ValueError(f"{value!r} does not fit bytes {start}-{end}")
        chars[start - 1:end] = list(value.rjust(end - start + 1))
    return "".join(chars)


def _write_tables(directory, *, stellar_mass="1.20", continuum_flux="-0.60"):
    source = "TestSource"
    table1 = _fixed_line(38, {
        (1, 17): source, (19, 21): "160", (23, 26): "M2.5",
        (28, 31): stellar_mass, (33, 36): "0.10", (38, 38): "1",
    })
    table2 = _fixed_line(111, {
        (1, 17): source, (19, 20): "16", (22, 23): "10",
        (25, 29): "12.34", (31, 31): "-", (32, 33): "40",
        (35, 36): "12", (38, 42): "34.56", (44, 49): continuum_flux,
        (51, 55): "0.20", (57, 62): "0.50", (64, 70): "0.300",
        (72, 78): "0.010", (80, 82): "045", (84, 86): "005",
        (88, 90): "030", (92, 94): "003", (96, 103): "-0.2400",
        (105, 111): "0.1234",
    })
    table3 = _fixed_line(51, {
        (1, 17): source, (19, 19): " ", (20, 23): "123",
        (25, 27): "012", (29, 29): "<", (30, 33): "090",
        (35, 37): " ", (39, 39): "<", (40, 42): "0.5",
        (44, 46): "0.0", (48, 51): "1.0",
    })
    contents = {
        "table1.dat": table1 + "\n",
        "table2.dat": table2 + "\n",
        "table3.dat": table3 + "\n",
    }
    for name, content in contents.items():
        (directory / name).write_text(content, encoding="utf-8")
    return contents


def test_lupus_importer_preserves_signed_flux_limits_and_source_provenance(tmp_path):
    contents = _write_tables(tmp_path)
    catalog = load_lupus_2016(tmp_path)

    target = catalog.targets[0]
    assert catalog.catalog_id == "J/ApJ/828/46"
    assert catalog.parent_sample_count == 1
    assert catalog.observed_target_count == 1
    assert target.observed_by_alma is True
    assert target.continuum["continuum_flux_890um_mjy"] == pytest.approx(-0.60)
    assert target.continuum["reported_dust_mass_mars"] == pytest.approx(-0.2400)
    assert target.continuum["reported_dust_mass_statistical_uncertainty_mars"] == pytest.approx(0.1234)
    assert "reported_dust_mass_earth" not in target.continuum
    assert target.gas["f13co_limit_flag"] is None
    assert target.gas["fc18o_limit_flag"] == "<"
    assert target.gas["gas_mass_limit_flag"] == "<"
    assert catalog.continuum_statistical_error_excludes_calibration is True
    assert catalog.absolute_flux_calibration_fraction == pytest.approx(0.10)

    for name, content in contents.items():
        assert catalog.source_table_sha256[name] == hashlib.sha256(
            content.encode("utf-8")
        ).hexdigest()
    assert dict(catalog.source_table_row_counts) == {
        "table1.dat": 1, "table2.dat": 1, "table3.dat": 1
    }
    assert dict(catalog.detection_counts) == {
        "continuum_3sigma": 0, "f13co": 1, "c18o": 0
    }
    assert dict(catalog.expected_detection_counts) == {
        "continuum_3sigma": 62, "f13co": 36, "c18o": 11
    }
    assert catalog.detection_counts_match_reference is False
    assert len(catalog.detection_count_warnings) == 3


def test_lupus_importer_reports_reference_row_count_mismatch_without_hiding_it(tmp_path):
    _write_tables(tmp_path)
    catalog = load_lupus_2016(tmp_path)

    assert dict(catalog.expected_table_row_counts) == {
        "table1.dat": 93, "table2.dat": 89, "table3.dat": 89
    }
    assert catalog.row_counts_match_reference is False
    assert len(catalog.row_count_warnings) == 3
    assert all("CDS reference lists" in warning for warning in catalog.row_count_warnings)


def test_lupus_importer_rejects_non_finite_scientific_measurements(tmp_path):
    _write_tables(tmp_path, stellar_mass=" NaN")

    with pytest.raises(ValueError, match="non-finite float value"):
        load_lupus_2016(tmp_path)


def test_lupus_importer_distinguishes_unobserved_parent_sample_targets(tmp_path):
    contents = _write_tables(tmp_path)
    source = "NotObserved"
    parent_only = _fixed_line(38, {
        (1, 17): source, (19, 21): "160", (23, 26): "M3.0",
        (28, 31): "0.80", (33, 36): "0.10", (38, 38): "2",
    })
    (tmp_path / "table1.dat").write_text(
        contents["table1.dat"] + parent_only + "\n", encoding="utf-8"
    )

    catalog = load_lupus_2016(tmp_path)
    unobserved = next(row for row in catalog.targets if row.source_name == source)
    assert unobserved.observed_by_alma is False
    assert unobserved.continuum is None
    assert unobserved.gas is None



def test_lupus_dust_mass_is_preserved_in_catalogue_martian_mass_units(tmp_path):
    _write_tables(tmp_path)
    target = load_lupus_2016(tmp_path).targets[0]

    assert target.continuum["reported_dust_mass_mars"] == pytest.approx(-0.2400)
    assert target.continuum["reported_dust_mass_statistical_uncertainty_mars"] == pytest.approx(0.1234)
    assert target.continuum["reported_dust_mass_mars"] < 0.0
