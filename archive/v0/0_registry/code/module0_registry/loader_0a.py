"""Thread-safe atomic snapshot loader and deterministic fallback for Module 0A."""

from __future__ import annotations

import csv
import json
import threading
from pathlib import Path
from types import MappingProxyType

from .models_0a import (
    BiomechanicalFormulaConstants,
    ElementPrimitive,
    PolymerChain,
    QuarantineEntry,
    RegistrySnapshot0A,
)
from .validators import (
    ELEMENTS_REQUIRED_COLUMNS,
    validate_element_row,
    validate_polymer_record,
)


def build_fallback_snapshot_0a(
    quarantine_log: tuple[QuarantineEntry, ...] = (),
) -> RegistrySnapshot0A:
    """Deterministic minimal Carbon + Water fallback if primary sources fail catastrophically."""
    elements = {
        "C": ElementPrimitive(
            id="C",
            symbol_or_formula="C",
            name="Carbon",
            chemical_class="NONMETAL",
            role_flags=frozenset({"CHAIN_CANDIDATE", "STRUCTURAL_MINERAL"}),
            atomic_mass_u=12.011,
            valence_capacity=4,
            self_bond_energy=0.98,
            bond_flexibility=0.68,
            melt_temp_K=3915.0,
            boil_temp_K=4300.0,
            pressure_boil_slope=180.0,
            dielectric_constant=0.06,
            viscosity_base=0.99,
            density_g_cm3=2.267,
            conductivity=0.42,
            magnetic_susceptibility=0.02,
            cosmic_abundance=0.88,
            electronegativity=2.55,
        ),
        "H2O": ElementPrimitive(
            id="H2O",
            symbol_or_formula="H2O",
            name="Water",
            chemical_class="POLAR_SOLVENT",
            role_flags=frozenset({"SOLVENT_CANDIDATE"}),
            atomic_mass_u=18.015,
            valence_capacity=2,
            self_bond_energy=0.44,
            bond_flexibility=0.92,
            melt_temp_K=273.15,
            boil_temp_K=373.15,
            pressure_boil_slope=28.5,
            dielectric_constant=0.80,
            viscosity_base=0.18,
            density_g_cm3=1.0,
            conductivity=0.22,
            magnetic_susceptibility=0.01,
            cosmic_abundance=0.91,
            electronegativity=3.44,
        ),
    }
    polymers = {
        "FALLBACK_POLYPEPTIDE": PolymerChain(
            id="FALLBACK_POLYPEPTIDE",
            name="Fallback Carbon Chain",
            family_id="ORGANIC_CARBON",
            functional_class="STRUCTURAL_AND_CATALYTIC",
            backbone_element_ids=("C",),
            compatible_solvent_ids=("H2O",),
            catalyst_element_ids=(),
            thermal_stability_min_K=200.0,
            thermal_stability_max_K=400.0,
            chain_bond_energy=0.78,
            chain_flexibility=0.82,
            polymer_conductivity=0.28,
            polymer_magnetic_susceptibility=0.06,
            polymer_density_g_cm3=1.35,
            signal_coupling_factor=0.85,
            crosslink_affinity=0.72,
        )
    }
    return RegistrySnapshot0A(
        schema_version="0A.fallback",
        elements=MappingProxyType(elements),
        polymers=MappingProxyType(polymers),
        formula_constants=BiomechanicalFormulaConstants(),
        quarantine_log=quarantine_log,
        is_fallback=True,
    )


class Module0Registry0A:
    """Manages immutable 0A snapshots with staged validation and atomic swap."""

    def __init__(self, data_dir: str | Path) -> None:
        self._data_dir = Path(data_dir)
        self._swap_lock = threading.Lock()
        self._state = "uninitialized"
        self._snapshot: RegistrySnapshot0A | None = None

    @property
    def state(self) -> str:
        return self._state

    @property
    def snapshot(self) -> RegistrySnapshot0A:
        snap = self._snapshot
        if snap is None:
            raise RuntimeError("Module0Registry0A has not been loaded yet")
        return snap

    def load(self, strict: bool = False) -> RegistrySnapshot0A:
        """
        Parse, validate, quarantine malformed records, and atomically swap snapshot.
        If strict=True, raises ValueError when any critical schema failure occurs.
        """
        quarantine: list[QuarantineEntry] = []
        elements_path = self._data_dir / "elements_db.csv"
        polymers_path = self._data_dir / "polymer_chains.json"

        try:
            self._state = "parsing_sources"
            with elements_path.open("r", encoding="utf-8", newline="") as fh:
                reader = csv.DictReader(fh)
                if reader.fieldnames is None:
                    raise ValueError("elements_db.csv has no header row")
                missing_cols = ELEMENTS_REQUIRED_COLUMNS - set(reader.fieldnames)
                if missing_cols:
                    raise ValueError(
                        f"elements_db.csv missing baseline contract columns: {sorted(missing_cols)}"
                    )
                raw_element_rows = list(reader)

            with polymers_path.open("r", encoding="utf-8") as fh:
                polymer_doc = json.load(fh)

            self._state = "validating_integrity"
            elements: dict[str, ElementPrimitive] = {}
            for row in raw_element_rows:
                elem, q_entries = validate_element_row(row)
                quarantine.extend(q_entries)
                if elem is not None:
                    if elem.id in elements:
                        quarantine.append(
                            QuarantineEntry(
                                "elements_db.csv", elem.id, "Duplicate element id quarantined"
                            )
                        )
                    else:
                        elements[elem.id] = elem

            if not elements:
                raise ValueError("No valid elements survived validation")

            constants_raw = polymer_doc.get("biomechanical_formula_constants", {})
            constants = BiomechanicalFormulaConstants(
                nerve_velocity_base_m_s=float(
                    constants_raw.get("nerve_velocity_base_m_s", 140.0)
                ),
                density_shield_scale_g_cm3=float(
                    constants_raw.get("density_shield_scale_g_cm3", 4.0)
                ),
                reference_temp_K=float(constants_raw.get("reference_temp_K", 293.15)),
                drag_viscosity_floor_density=float(
                    constants_raw.get("drag_viscosity_floor_density", 0.25)
                ),
                rigidity_valence_norm=float(
                    constants_raw.get("rigidity_valence_norm", 4.0)
                ),
            )

            polymers: dict[str, PolymerChain] = {}
            valid_element_ids = set(elements.keys())
            for family_id, family_obj in polymer_doc.get("polymer_families", {}).items():
                for raw_poly in family_obj.get("polymers", []):
                    poly, q_entries = validate_polymer_record(
                        raw_poly, family_id, valid_element_ids
                    )
                    quarantine.extend(q_entries)
                    if poly is not None:
                        if poly.id in polymers:
                            quarantine.append(
                                QuarantineEntry(
                                    "polymer_chains.json",
                                    poly.id,
                                    "Duplicate polymer id quarantined",
                                )
                            )
                        else:
                            polymers[poly.id] = poly

            if not polymers:
                raise ValueError("No valid polymers survived validation")

            if strict and quarantine:
                raise ValueError(
                    f"Strict validation failed with {len(quarantine)} quarantined items"
                )

            staged = RegistrySnapshot0A(
                schema_version=str(polymer_doc.get("schema_version", "0A.1.0")),
                elements=MappingProxyType(elements),
                polymers=MappingProxyType(polymers),
                formula_constants=constants,
                quarantine_log=tuple(quarantine),
                is_fallback=False,
            )
            with self._swap_lock:
                self._snapshot = staged
                self._state = "ready_immutable"
            return staged

        except Exception as exc:
            if strict:
                self._state = "quarantined_fallback"
                raise
            quarantine.append(QuarantineEntry("registry_0a", "load", str(exc)))
            with self._swap_lock:
                if self._snapshot is None:
                    self._snapshot = build_fallback_snapshot_0a(tuple(quarantine))
                self._state = "quarantined_fallback"
                return self._snapshot
