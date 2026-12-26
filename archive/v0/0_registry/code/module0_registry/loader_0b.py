"""Thread-safe atomic snapshot loader and validator for Module 0B."""

from __future__ import annotations

import csv
import threading
from pathlib import Path
from types import MappingProxyType

from .models_0b import (
    VALID_POOL_ARCHETYPES,
    VALID_REALM_LEVELS,
    VALID_STATE_CATEGORIES,
    RegistrySnapshot0B,
    StateOfMatterPrimitive,
)
from .validators import parse_emergent_params, require_finite, require_unit_interval

STATES_REQUIRED_COLUMNS: frozenset[str] = frozenset(
    {
        "id",
        "name",
        "state_category",
        "realm_level",
        "constituent_base_states",
        "mobility_drag_coeff",
        "buoyancy_support_factor",
        "pressure_sensitivity",
        "thermal_sensitivity",
        "em_field_coupling",
        "pool_archetype",
        "shader_refraction_index",
        "shader_specular_base",
        "shader_turbulence_rate",
        "emergent_params",
    }
)


def build_fallback_snapshot_0b(
    reasons: tuple[str, ...] = (),
) -> RegistrySnapshot0B:
    """Minimal deterministic fallback covering SOLID, LIQUID_POLAR, GAS_AEROSOL, SUPERCRITICAL."""
    states = {
        "SOLID_CRYSTAL": StateOfMatterPrimitive(
            id="SOLID_CRYSTAL",
            name="Crystalline Solid",
            state_category="BASE",
            realm_level="SOLID",
            constituent_base_states=("SOLID_CRYSTAL",),
            mobility_drag_coeff=0.96,
            buoyancy_support_factor=0.98,
            pressure_sensitivity=0.18,
            thermal_sensitivity=0.32,
            em_field_coupling=0.12,
            pool_archetype="CRYSTAL_BED",
            shader_refraction_index=1.55,
            shader_specular_base=0.65,
            shader_turbulence_rate=0.02,
        ),
        "LIQUID_POLAR": StateOfMatterPrimitive(
            id="LIQUID_POLAR",
            name="Polar Dielectric Liquid",
            state_category="BASE",
            realm_level="LIQUID",
            constituent_base_states=("LIQUID_POLAR",),
            mobility_drag_coeff=0.24,
            buoyancy_support_factor=0.72,
            pressure_sensitivity=0.35,
            thermal_sensitivity=0.78,
            em_field_coupling=0.18,
            pool_archetype="OCEAN_BASIN",
            shader_refraction_index=1.33,
            shader_specular_base=0.78,
            shader_turbulence_rate=0.45,
        ),
        "GAS_AEROSOL": StateOfMatterPrimitive(
            id="GAS_AEROSOL",
            name="Gas and Suspended Aerosol",
            state_category="BASE",
            realm_level="AIR",
            constituent_base_states=("GAS_AEROSOL",),
            mobility_drag_coeff=0.04,
            buoyancy_support_factor=0.12,
            pressure_sensitivity=0.92,
            thermal_sensitivity=0.94,
            em_field_coupling=0.08,
            pool_archetype="CLOUD_VAPOR",
            shader_refraction_index=1.0003,
            shader_specular_base=0.08,
            shader_turbulence_rate=0.92,
        ),
        "SUPERCRITICAL": StateOfMatterPrimitive(
            id="SUPERCRITICAL",
            name="Supercritical Fluid",
            state_category="BASE",
            realm_level="SUPERCRITICAL",
            constituent_base_states=("SUPERCRITICAL",),
            mobility_drag_coeff=0.14,
            buoyancy_support_factor=0.46,
            pressure_sensitivity=0.88,
            thermal_sensitivity=0.86,
            em_field_coupling=0.22,
            pool_archetype="VORTEX_PLASMA",
            shader_refraction_index=1.18,
            shader_specular_base=0.42,
            shader_turbulence_rate=0.82,
        ),
    }
    return RegistrySnapshot0B(
        states=MappingProxyType(states),
        quarantine_reasons=reasons,
        is_fallback=True,
    )


class Module0Registry0B:
    """Manages immutable 0B state_of_matter_primitives snapshots."""

    def __init__(self, data_dir: str | Path) -> None:
        self._data_dir = Path(data_dir)
        self._swap_lock = threading.Lock()
        self._snapshot: RegistrySnapshot0B | None = None

    @property
    def snapshot(self) -> RegistrySnapshot0B:
        if self._snapshot is None:
            raise RuntimeError("Module0Registry0B has not been loaded yet")
        return self._snapshot

    def load(self, strict: bool = False) -> RegistrySnapshot0B:
        csv_path = self._data_dir / "state_of_matter_primitives.csv"
        quarantine: list[str] = []

        try:
            with csv_path.open("r", encoding="utf-8", newline="") as fh:
                reader = csv.DictReader(fh)
                if reader.fieldnames is None:
                    raise ValueError("state_of_matter_primitives.csv has no header row")
                missing = STATES_REQUIRED_COLUMNS - set(reader.fieldnames)
                if missing:
                    raise ValueError(f"Missing required columns: {sorted(missing)}")
                rows = list(reader)

            parsed: dict[str, StateOfMatterPrimitive] = {}
            for row in rows:
                sid = (row.get("id") or "<unknown>").strip()
                try:
                    cat = row["state_category"].strip()
                    if cat not in VALID_STATE_CATEGORIES:
                        raise ValueError(f"Invalid state_category: {cat}")
                    realm = row["realm_level"].strip()
                    if realm not in VALID_REALM_LEVELS:
                        raise ValueError(f"Invalid realm_level: {realm}")
                    pool = row["pool_archetype"].strip()
                    if pool not in VALID_POOL_ARCHETYPES:
                        raise ValueError(f"Invalid pool_archetype: {pool}")

                    constituents = tuple(
                        c.strip() for c in row["constituent_base_states"].split("|") if c.strip()
                    )
                    if not constituents:
                        raise ValueError("constituent_base_states cannot be empty")

                    refraction = require_finite(
                        float(row["shader_refraction_index"]), "shader_refraction_index"
                    )
                    if refraction < 1.0:
                        raise ValueError(f"shader_refraction_index must be >= 1.0, got {refraction}")

                    emergent, warn = parse_emergent_params(row.get("emergent_params"))
                    if warn:
                        quarantine.append(f"{sid}: {warn}")

                    parsed[sid] = StateOfMatterPrimitive(
                        id=sid,
                        name=row["name"].strip(),
                        state_category=cat,
                        realm_level=realm,
                        constituent_base_states=constituents,
                        mobility_drag_coeff=require_unit_interval(
                            float(row["mobility_drag_coeff"]), "mobility_drag_coeff"
                        ),
                        buoyancy_support_factor=require_unit_interval(
                            float(row["buoyancy_support_factor"]), "buoyancy_support_factor"
                        ),
                        pressure_sensitivity=require_unit_interval(
                            float(row["pressure_sensitivity"]), "pressure_sensitivity"
                        ),
                        thermal_sensitivity=require_unit_interval(
                            float(row["thermal_sensitivity"]), "thermal_sensitivity"
                        ),
                        em_field_coupling=require_unit_interval(
                            float(row["em_field_coupling"]), "em_field_coupling"
                        ),
                        pool_archetype=pool,
                        shader_refraction_index=refraction,
                        shader_specular_base=require_unit_interval(
                            float(row["shader_specular_base"]), "shader_specular_base"
                        ),
                        shader_turbulence_rate=require_unit_interval(
                            float(row["shader_turbulence_rate"]), "shader_turbulence_rate"
                        ),
                        emergent_params=emergent,
                    )
                except Exception as exc:
                    quarantine.append(f"{sid}: {exc}")

            # Verify compound state constituent FKs
            base_ids = {k for k, v in parsed.items() if v.state_category == "BASE"}
            for sid in list(parsed.keys()):
                st = parsed[sid]
                if st.state_category == "COMPOUND":
                    missing_fks = set(st.constituent_base_states) - base_ids
                    if missing_fks:
                        quarantine.append(
                            f"{sid}: unresolved constituent_base_states {sorted(missing_fks)}"
                        )
                        del parsed[sid]

            if not parsed:
                raise ValueError("No valid states survived validation")
            if strict and quarantine:
                raise ValueError(f"Strict validation failed: {quarantine}")

            staged = RegistrySnapshot0B(
                states=MappingProxyType(parsed),
                quarantine_reasons=tuple(quarantine),
                is_fallback=False,
            )
            with self._swap_lock:
                self._snapshot = staged
            return staged

        except Exception as exc:
            if strict:
                raise
            quarantine.append(f"load: {exc}")
            with self._swap_lock:
                if self._snapshot is None:
                    self._snapshot = build_fallback_snapshot_0b(tuple(quarantine))
                return self._snapshot
