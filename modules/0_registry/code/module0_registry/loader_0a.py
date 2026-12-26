"""Thread-safe atomic snapshot loader for Module 0A. No fallback data: failures raise."""

from __future__ import annotations

import csv
import json
import threading
from pathlib import Path
from types import MappingProxyType

from .affinity import validate_axis_header
from .models_0a import (
    BiomechanicalFormulaConstants,
    ElementPrimitive,
    PolymerChain,
    QuarantineEntry,
    RegistrySnapshot0A,
)
from .validators import (
    ELEMENTS_REQUIRED_COLUMNS,
    RegistryLoadError,
    validate_element_row,
    require_positive,
    validate_polymer_record,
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

    def load(self, strict: bool = True) -> RegistrySnapshot0A:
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

            constants_raw = polymer_doc["biomechanical_formula_constants"]
            constants = BiomechanicalFormulaConstants(
                **{
                    name: require_positive(constants_raw[name], name)
                    for name in (
                        "nerve_velocity_base_m_s",
                        "density_shield_scale_g_cm3",
                        "reference_temp_K",
                        "drag_viscosity_floor_density",
                        "rigidity_valence_norm",
                    )
                }
            )
            validate_axis_header(polymer_doc["affinity_axes"], "polymer_chains.json")

            polymers: dict[str, PolymerChain] = {}
            valid_element_ids = set(elements.keys())
            for family_id, family_obj in polymer_doc["polymer_families"].items():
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
            self._state = "load_failed"
            raise RegistryLoadError(f"0A load failed: {exc}") from exc
