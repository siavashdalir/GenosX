"""Pytest verification suite for Module 0A."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from module0_registry import (
    Module0Registry0A,
    RegistryLoadError,
    ThermodynamicDomainError,
    determine_matter_state,
    discover_viable_chemical_backbones,
    effective_phase_temps,
    evaluate_polymer_biomechanics,
)

DATA_0A_DIR = Path(__file__).resolve().parents[2] / "modules" / "0_registry" / "data" / "0a"


def test_load_production_0a_databases_cleanly() -> None:
    registry = Module0Registry0A(DATA_0A_DIR)
    snap = registry.load(strict=True)

    assert registry.state == "ready_immutable"
    assert not snap.is_fallback
    assert len(snap.elements) == 26
    assert len(snap.polymers) == 12
    assert snap.quarantine_log == ()
    assert "H2O" in snap.elements
    assert "SILOXANE_POLYMER" in snap.polymers


def test_clausius_clapeyron_and_co2_triple_point() -> None:
    snap = Module0Registry0A(DATA_0A_DIR).load(strict=True)
    h2o = snap.elements["H2O"]
    co2 = snap.elements["CO2"]

    melt_1, boil_1 = effective_phase_temps(h2o, atm_pressure=1.0)
    assert melt_1 == pytest.approx(273.15)
    assert boil_1 == pytest.approx(373.15)

    _, boil_high = effective_phase_temps(h2o, atm_pressure=10.0)
    assert boil_high > boil_1

    # CO2 sublimates at 1 atm (GAS at 250 K), liquefies at 10 atm (250 K), supercritical at 80 atm & 320 K
    assert determine_matter_state(co2, temp_K=250.0, atm_pressure=1.0) == "GAS"
    assert determine_matter_state(co2, temp_K=250.0, atm_pressure=10.0) == "LIQUID"
    assert determine_matter_state(co2, temp_K=320.0, atm_pressure=80.0) == "SUPERCRITICAL"


def test_organic_discovery_earth_vs_titan_vs_mercury_world() -> None:
    snap = Module0Registry0A(DATA_0A_DIR).load(strict=True)

    # Earth-like (288 K, 1 atm): Carbon + Water dominates
    earth_viables = discover_viable_chemical_backbones(snap, temp_K=288.0, atm_pressure=1.0)
    assert any(r.polymer_id == "POLYPEPTIDE" and r.solvent_id == "H2O" for r in earth_viables)

    # Titan-like (95 K, 1.5 atm): Cryogenic Silane + Methane discovered organically
    titan_viables = discover_viable_chemical_backbones(snap, temp_K=95.0, atm_pressure=1.5)
    assert any(r.polymer_id == "SILANE_POLYMER" and r.solvent_id == "CH4" for r in titan_viables)

    # Hot high-pressure Mercury/Ga world (450 K, 5 atm): Liquid metal amalgam & siloxane emerge
    hot_metal_viables = discover_viable_chemical_backbones(snap, temp_K=450.0, atm_pressure=5.0)
    assert any(
        r.polymer_id == "LIQUID_METAL_AMALGAM_NETWORK" and r.solvent_id == "Hg"
        for r in hot_metal_viables
    )
    assert any(
        r.polymer_id == "SILOXANE_POLYMER" and r.solvent_id == "H2SO4"
        for r in hot_metal_viables
    )


def test_polymer_biomechanics_differentiation() -> None:
    snap = Module0Registry0A(DATA_0A_DIR).load(strict=True)

    pep = snap.polymers["POLYPEPTIDE"]
    h2o = snap.elements["H2O"]
    pep_metrics = evaluate_polymer_biomechanics(
        pep, h2o, tuple(snap.elements[i] for i in pep.backbone_element_ids), temp_K=300.0
    )

    amalgam = snap.polymers["LIQUID_METAL_AMALGAM_NETWORK"]
    hg = snap.elements["Hg"]
    amalgam_metrics = evaluate_polymer_biomechanics(
        amalgam, hg, tuple(snap.elements[i] for i in amalgam.backbone_element_ids), temp_K=300.0
    )

    assert amalgam_metrics.nerve_signal_velocity_m_s > pep_metrics.nerve_signal_velocity_m_s
    assert amalgam_metrics.em_shielding_index > pep_metrics.em_shielding_index
    assert amalgam_metrics.em_sensing_index > pep_metrics.em_sensing_index


def test_corrupt_csv_nan_and_emergent_params_quarantine(tmp_path: Path) -> None:
    # Copy valid 0A files and inject one NaN element row + one bad emergent_params row
    elements_csv = tmp_path / "elements_db.csv"
    polymers_json = tmp_path / "polymer_chains.json"

    with (DATA_0A_DIR / "elements_db.csv").open("r", encoding="utf-8", newline="") as src:
        rows = list(csv.DictReader(src))
        fieldnames = list(rows[0].keys())

    bad_row = dict(rows[0])
    bad_row["id"] = "BAD_NAN"
    bad_row["density_g_cm3"] = "NaN"
    rows.append(bad_row)

    bad_emergent = dict(rows[1])
    bad_emergent["id"] = "BAD_EMERGENT"
    bad_emergent["emergent_params"] = "{not_valid_json"
    rows.append(bad_emergent)

    with elements_csv.open("w", encoding="utf-8", newline="") as dst:
        writer = csv.DictWriter(dst, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    polymers_json.write_text((DATA_0A_DIR / "polymer_chains.json").read_text(encoding="utf-8"))

    snap = Module0Registry0A(tmp_path).load(strict=False)
    assert not snap.is_fallback
    assert "BAD_NAN" not in snap.elements
    assert "BAD_EMERGENT" in snap.elements
    assert dict(snap.elements["BAD_EMERGENT"].emergent_params) == {}
    assert len(snap.quarantine_log) == 2


def test_negative_kelvin_rejected_in_evaluators() -> None:
    snap = Module0Registry0A(DATA_0A_DIR).load(strict=True)
    with pytest.raises(ThermodynamicDomainError):
        determine_matter_state(snap.elements["H2O"], temp_K=-10.0, atm_pressure=1.0)


def test_missing_columns_raises_without_fallback(tmp_path: Path) -> None:
    (tmp_path / "elements_db.csv").write_text("id,name\nC,Carbon\n", encoding="utf-8")
    (tmp_path / "polymer_chains.json").write_text(json.dumps({}), encoding="utf-8")

    reg = Module0Registry0A(tmp_path)
    with pytest.raises(RegistryLoadError):
        reg.load(strict=False)
    assert reg.state == "load_failed"
    with pytest.raises(RuntimeError):
        _ = reg.snapshot
