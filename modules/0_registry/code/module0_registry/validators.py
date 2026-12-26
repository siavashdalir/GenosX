"""Contract validators, NaN/Inf guards, emergent_params sanitizer, and quarantine helpers."""

from __future__ import annotations

import json
import math
from types import MappingProxyType
from typing import Any, Mapping

from .affinity import validate_affinity_vector, validate_stat_weights
from .models_0a import (
    VALID_ROLE_FLAGS,
    ElementPrimitive,
    PolymerChain,
    QuarantineEntry,
)

ELEMENTS_REQUIRED_COLUMNS: frozenset[str] = frozenset(
    {
        "id",
        "symbol_or_formula",
        "name",
        "chemical_class",
        "role_flags",
        "atomic_mass_u",
        "valence_capacity",
        "self_bond_energy",
        "bond_flexibility",
        "melt_temp_K",
        "boil_temp_K",
        "pressure_boil_slope",
        "dielectric_constant",
        "viscosity_base",
        "density_g_cm3",
        "conductivity",
        "magnetic_susceptibility",
        "cosmic_abundance",
        "electronegativity",
        "emergent_params",
    }
)


class RegistryLoadError(ValueError):
    """Raised when a registry data file is missing, corrupt, or fails validation."""


def reject_duplicate_id(seen: Any, record_id: str) -> None:
    if record_id in seen:
        raise ValueError(f"Duplicate id: {record_id}")


class ThermodynamicDomainError(ValueError):
    """Raised when thermodynamic inputs violate physical domain bounds (NaN/Inf/K<=0/P<=0)."""


def require_finite(value: float, field_name: str) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ValueError(f"{field_name} must be numeric, got {type(value).__name__}")
    val = float(value)
    if not math.isfinite(val):
        raise ThermodynamicDomainError(f"{field_name} must be finite, got {val}")
    return val


def require_unit_interval(value: float, field_name: str) -> float:
    val = require_finite(value, field_name)
    if val < 0.0 or val > 1.0:
        raise ValueError(f"{field_name} must be within [0.0, 1.0], got {val}")
    return val


def require_positive(value: float, field_name: str) -> float:
    val = require_finite(value, field_name)
    if val <= 0.0:
        raise ThermodynamicDomainError(f"{field_name} must be > 0, got {val}")
    return val


def _validate_json_depth_and_types(obj: Any, depth: int = 0, max_depth: int = 4) -> None:
    if depth > max_depth:
        raise ValueError(f"emergent_params exceeds max nesting depth {max_depth}")
    if obj is None or isinstance(obj, (bool, str, int)):
        return
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise ValueError("emergent_params contains non-finite float")
        return
    if isinstance(obj, list):
        for item in obj:
            _validate_json_depth_and_types(item, depth + 1, max_depth)
        return
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str) or not k:
                raise ValueError("emergent_params keys must be non-empty strings")
            _validate_json_depth_and_types(v, depth + 1, max_depth)
        return
    raise ValueError(f"Unsupported type in emergent_params: {type(obj).__name__}")


def deep_freeze_json(value: Any) -> Any:
    """Recursively freeze JSON-derived dictionaries and lists.

    Frozen dataclasses alone do not make nested JSON containers immutable; this
    helper closes that gap by converting dictionaries to MappingProxyType and
    lists to tuples at every depth.
    """
    if isinstance(value, dict):
        return MappingProxyType({key: deep_freeze_json(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(deep_freeze_json(item) for item in value)
    if isinstance(value, tuple):
        return tuple(deep_freeze_json(item) for item in value)
    return value


def parse_emergent_params(
    raw: str | dict[str, Any] | None,
    max_bytes: int = 8192,
) -> tuple[Mapping[str, Any], str | None]:
    """Parse, size-check, sanitize, and recursively freeze emergent_params.

    A malformed or oversized value is quarantined as an empty immutable mapping;
    strict loaders then turn the quarantine into a hard load error.
    """
    if raw is None or raw == "":
        return MappingProxyType({}), None
    try:
        if isinstance(raw, str):
            encoded = raw.encode("utf-8")
            if len(encoded) > max_bytes:
                raise ValueError("emergent_params exceeds byte limit")
            parsed = json.loads(
                raw,
                parse_constant=lambda token: (_ for _ in ()).throw(
                    ValueError(f"Forbidden JSON constant: {token}")
                ),
            )
        elif isinstance(raw, dict):
            parsed = raw
        else:
            raise ValueError(f"Invalid emergent_params container: {type(raw).__name__}")

        if not isinstance(parsed, dict):
            raise ValueError("emergent_params root must be a JSON object")
        _validate_json_depth_and_types(parsed)
        encoded_size = len(
            json.dumps(parsed, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
        )
        if encoded_size > max_bytes:
            raise ValueError("emergent_params exceeds byte limit")
        return deep_freeze_json(parsed), None
    except Exception as exc:
        return MappingProxyType({}), f"emergent_params quarantined: {exc}"


def validate_element_row(
    row: dict[str, str],
) -> tuple[ElementPrimitive | None, list[QuarantineEntry]]:
    """Validate and coerce one CSV row into an ElementPrimitive."""
    rec_id = (row.get("id") or "<unknown>").strip()
    entries: list[QuarantineEntry] = []

    try:
        if not rec_id or rec_id == "<unknown>":
            raise ValueError("Empty element id")
        flags_raw = [f.strip() for f in row["role_flags"].split("|") if f.strip()]
        if not flags_raw:
            raise ValueError("role_flags cannot be empty")
        invalid_flags = set(flags_raw) - VALID_ROLE_FLAGS
        if invalid_flags:
            raise ValueError(f"Unknown role_flags: {sorted(invalid_flags)}")

        melt_k = require_positive(float(row["melt_temp_K"]), "melt_temp_K")
        boil_k = require_positive(float(row["boil_temp_K"]), "boil_temp_K")
        if melt_k > boil_k:
            raise ThermodynamicDomainError(
                f"Inverted phase boundaries: melt_temp_K ({melt_k}) > boil_temp_K ({boil_k})"
            )

        valence = int(row["valence_capacity"])
        if valence < 0:
            raise ValueError(f"valence_capacity must be >= 0, got {valence}")

        emergent, warn = parse_emergent_params(row.get("emergent_params"))
        if warn:
            entries.append(QuarantineEntry("elements_db.csv", rec_id, warn))

        element = ElementPrimitive(
            id=rec_id,
            symbol_or_formula=row["symbol_or_formula"].strip(),
            name=row["name"].strip(),
            chemical_class=row["chemical_class"].strip(),
            role_flags=frozenset(flags_raw),
            atomic_mass_u=require_positive(float(row["atomic_mass_u"]), "atomic_mass_u"),
            valence_capacity=valence,
            self_bond_energy=require_unit_interval(
                float(row["self_bond_energy"]), "self_bond_energy"
            ),
            bond_flexibility=require_unit_interval(
                float(row["bond_flexibility"]), "bond_flexibility"
            ),
            melt_temp_K=melt_k,
            boil_temp_K=boil_k,
            pressure_boil_slope=require_finite(
                float(row["pressure_boil_slope"]), "pressure_boil_slope"
            ),
            dielectric_constant=require_unit_interval(
                float(row["dielectric_constant"]), "dielectric_constant"
            ),
            viscosity_base=require_unit_interval(
                float(row["viscosity_base"]), "viscosity_base"
            ),
            density_g_cm3=require_positive(float(row["density_g_cm3"]), "density_g_cm3"),
            conductivity=require_unit_interval(float(row["conductivity"]), "conductivity"),
            magnetic_susceptibility=require_unit_interval(
                float(row["magnetic_susceptibility"]), "magnetic_susceptibility"
            ),
            cosmic_abundance=require_unit_interval(
                float(row["cosmic_abundance"]), "cosmic_abundance"
            ),
            electronegativity=max(
                0.0, require_finite(float(row["electronegativity"]), "electronegativity")
            ),
            emergent_params=emergent,
        )
        return element, entries
    except Exception as exc:
        entries.append(QuarantineEntry("elements_db.csv", rec_id, str(exc)))
        return None, entries


def validate_polymer_record(
    raw: dict[str, Any],
    family_id: str,
    valid_element_ids: set[str],
) -> tuple[PolymerChain | None, list[QuarantineEntry]]:
    """Validate one polymer entry and verify foreign keys against elements_db."""
    rec_id = str(raw.get("id") or "<unknown>").strip()
    entries: list[QuarantineEntry] = []

    try:
        if not rec_id or rec_id == "<unknown>":
            raise ValueError("Empty polymer id")

        backbone_ids = tuple(raw["backbone_element_ids"])
        solvent_ids = tuple(raw["compatible_solvent_ids"])
        catalyst_ids = tuple(raw["catalyst_element_ids"])

        if not backbone_ids or not solvent_ids:
            raise ValueError("backbone_element_ids and compatible_solvent_ids must be non-empty")

        missing_fks = (set(backbone_ids) | set(solvent_ids) | set(catalyst_ids)) - valid_element_ids
        if missing_fks:
            raise ValueError(f"Unresolved element foreign keys: {sorted(missing_fks)}")

        t_min = require_positive(float(raw["thermal_stability_min_K"]), "thermal_stability_min_K")
        t_max = require_positive(float(raw["thermal_stability_max_K"]), "thermal_stability_max_K")
        if t_min >= t_max:
            raise ThermodynamicDomainError(
                f"thermal_stability_min_K ({t_min}) >= thermal_stability_max_K ({t_max})"
            )

        emergent, warn = parse_emergent_params(raw.get("emergent_params"))
        if warn:
            entries.append(QuarantineEntry("polymer_chains.json", rec_id, warn))

        polymer = PolymerChain(
            id=rec_id,
            name=str(raw["name"]).strip(),
            family_id=family_id,
            functional_class=str(raw["functional_class"]).strip(),
            backbone_element_ids=backbone_ids,
            compatible_solvent_ids=solvent_ids,
            catalyst_element_ids=catalyst_ids,
            thermal_stability_min_K=t_min,
            thermal_stability_max_K=t_max,
            chain_bond_energy=require_unit_interval(
                float(raw["chain_bond_energy"]), "chain_bond_energy"
            ),
            chain_flexibility=require_unit_interval(
                float(raw["chain_flexibility"]), "chain_flexibility"
            ),
            polymer_conductivity=require_unit_interval(
                float(raw["polymer_conductivity"]), "polymer_conductivity"
            ),
            polymer_magnetic_susceptibility=require_unit_interval(
                float(raw["polymer_magnetic_susceptibility"]),
                "polymer_magnetic_susceptibility",
            ),
            polymer_density_g_cm3=require_positive(
                float(raw["polymer_density_g_cm3"]), "polymer_density_g_cm3"
            ),
            signal_coupling_factor=require_unit_interval(
                float(raw["signal_coupling_factor"]), "signal_coupling_factor"
            ),
            crosslink_affinity=require_unit_interval(
                float(raw["crosslink_affinity"]), "crosslink_affinity"
            ),
            emergent_params=emergent,
            affinity_vector=validate_affinity_vector(raw["affinity_vector"], rec_id),
            stat_scaling_weights=validate_stat_weights(raw["stat_scaling_weights"], rec_id),
            survival_domain_role=str(raw["survival_domain_role"]).strip(),
        )
        return polymer, entries
    except Exception as exc:
        entries.append(QuarantineEntry("polymer_chains.json", rec_id, str(exc)))
        return None, entries
