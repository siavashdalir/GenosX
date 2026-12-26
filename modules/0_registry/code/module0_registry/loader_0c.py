"""Thread-safe atomic snapshot loader and validator for Module 0C."""

from __future__ import annotations

import csv
import json
import threading
from pathlib import Path
from types import MappingProxyType

from .models_0b import VALID_REALM_LEVELS
from .models_0c import (
    VALID_BACKLASH_TYPES,
    VALID_INFO_PRECONDITIONS,
    BiologicalBacklash,
    ExoticPrimitive,
    PhysicalPrimitive,
    PurityCooldownCurve,
    RealmMutationRule,
    RegistrySnapshot0C,
)
from .affinity import validate_affinity_vector, validate_axis_header, validate_stat_weights
from .loader_0c_backlash import load_backlash, parse_candidates
from .validators import (
    RegistryLoadError,
    parse_emergent_params,
    reject_duplicate_id,
    require_finite,
    require_positive,
    require_unit_interval,
)

PHYSICAL_REQUIRED_COLUMNS: frozenset[str] = frozenset(
    {
        "id",
        "name",
        "mechanism_category",
        "valid_realm_levels",
        "target_state_ids",
        "scaling_stat_id",
        "base_energy_cost",
        "base_cooldown_s",
        "mass_scaling_exponent",
        "emergent_params",
        "affinity_vector",
        "stat_scaling_weights",
        "survival_domain_role",
        "backlash_candidates",
    }
)


class Module0Registry0C:
    """Manages immutable 0C snapshots with cross-validation against 0B realm/state IDs."""

    def __init__(
        self,
        data_dir: str | Path,
        valid_0b_state_ids: set[str] | None = None,
    ) -> None:
        self._data_dir = Path(data_dir)
        self._valid_0b_state_ids = valid_0b_state_ids
        self._swap_lock = threading.Lock()
        self._snapshot: RegistrySnapshot0C | None = None

    @property
    def snapshot(self) -> RegistrySnapshot0C:
        if self._snapshot is None:
            raise RuntimeError("Module0Registry0C has not been loaded yet")
        return self._snapshot

    def load(self, strict: bool = True) -> RegistrySnapshot0C:
        phys_path = self._data_dir / "physical_primitives.csv"
        exotic_path = self._data_dir / "exotic_primitives_matrix.json"
        quarantine: list[str] = []

        try:
            with phys_path.open("r", encoding="utf-8", newline="") as fh:
                reader = csv.DictReader(fh)
                if reader.fieldnames is None:
                    raise ValueError("physical_primitives.csv has no header row")
                missing = PHYSICAL_REQUIRED_COLUMNS - set(reader.fieldnames)
                if missing:
                    raise ValueError(f"Missing required columns: {sorted(missing)}")
                phys_rows = list(reader)

            with exotic_path.open("r", encoding="utf-8") as fh:
                exotic_doc = json.load(fh)
            validate_axis_header(exotic_doc["affinity_axes"], "exotic_primitives_matrix.json")
            families, family_order, poly_mod, solv_mod, med_mod = load_backlash(
                self._data_dir / "backlash_families.json"
            )

            physical: dict[str, PhysicalPrimitive] = {}
            for row in phys_rows:
                pid = (row.get("id") or "<unknown>").strip()
                try:
                    reject_duplicate_id(physical, pid)
                    realms = frozenset(
                        r.strip() for r in row["valid_realm_levels"].split("|") if r.strip()
                    )
                    if not realms or (realms - VALID_REALM_LEVELS):
                        raise ValueError(f"Invalid valid_realm_levels: {realms}")

                    targets = tuple(
                        t.strip() for t in row["target_state_ids"].split("|") if t.strip()
                    )
                    if not targets:
                        raise ValueError("target_state_ids cannot be empty")
                    if self._valid_0b_state_ids is not None and targets != ("ALL",):
                        bad_targets = set(targets) - self._valid_0b_state_ids
                        if bad_targets:
                            raise ValueError(f"Unresolved 0B state FKs: {sorted(bad_targets)}")

                    emergent, warn = parse_emergent_params(row.get("emergent_params"))
                    if warn:
                        quarantine.append(f"{pid}: {warn}")

                    physical[pid] = PhysicalPrimitive(
                        id=pid,
                        name=row["name"].strip(),
                        mechanism_category=row["mechanism_category"].strip(),
                        valid_realm_levels=realms,
                        target_state_ids=targets,
                        scaling_stat_id=row["scaling_stat_id"].strip(),
                        base_energy_cost=require_positive(
                            float(row["base_energy_cost"]), "base_energy_cost"
                        ),
                        base_cooldown_s=max(
                            0.0, require_finite(float(row["base_cooldown_s"]), "base_cooldown_s")
                        ),
                        mass_scaling_exponent=require_finite(
                            float(row["mass_scaling_exponent"]), "mass_scaling_exponent"
                        ),
                        emergent_params=emergent,
                        affinity_vector=validate_affinity_vector(
                            row["affinity_vector"].split("|"), pid
                        ),
                        stat_scaling_weights=validate_stat_weights(
                            json.loads(row["stat_scaling_weights"]), pid
                        ),
                        survival_domain_role=row["survival_domain_role"].strip(),
                        backlash_candidates=parse_candidates(
                            json.loads(row["backlash_candidates"]), families, pid
                        ),
                    )
                except Exception as exc:
                    quarantine.append(f"physical:{pid}: {exc}")

            mass_ref = require_positive(
                float(exotic_doc["mass_reference_kg"]), "mass_reference_kg"
            )
            exotic_map: dict[str, ExoticPrimitive] = {}
            for raw in exotic_doc["exotic_primitives"]:
                eid = str(raw.get("id") or "<unknown>").strip()
                try:
                    reject_duplicate_id(exotic_map, eid)
                    valid_realms = tuple(raw["valid_realm_levels"])
                    if not valid_realms or (set(valid_realms) - VALID_REALM_LEVELS):
                        raise ValueError(f"Invalid realm_levels: {valid_realms}")

                    mutations_raw = raw["realm_state_mutations"]
                    if set(mutations_raw.keys()) != set(valid_realms):
                        raise ValueError(
                            "realm_state_mutations keys must match valid_realm_levels exactly"
                        )
                    mutations = {
                        r: RealmMutationRule(
                            realm_level=r,
                            mutation_mode=str(m["mutation_mode"]),
                            range_multiplier=require_positive(
                                float(m["range_multiplier"]), "range_multiplier"
                            ),
                            energy_multiplier=require_positive(
                                float(m["energy_multiplier"]), "energy_multiplier"
                            ),
                            mechanical_effect=str(m["mechanical_effect"]),
                        )
                        for r, m in mutations_raw.items()
                    }

                    info_pre = str(raw["information_precondition"]).strip()
                    if info_pre not in VALID_INFO_PRECONDITIONS:
                        raise ValueError(f"Invalid information_precondition: {info_pre}")

                    cd_raw = raw["purity_cooldown_curve"]
                    base_cd = require_positive(float(cd_raw["base_cooldown_s"]), "base_cooldown_s")
                    min_cd = require_positive(float(cd_raw["min_cooldown_s"]), "min_cooldown_s")
                    if min_cd > base_cd:
                        raise ValueError("min_cooldown_s cannot exceed base_cooldown_s")

                    bl_raw = raw["biological_backlash"]
                    bl_type = str(bl_raw["type"]).strip()
                    if bl_type not in VALID_BACKLASH_TYPES:
                        raise ValueError(f"Invalid backlash type: {bl_type}")

                    emergent, warn = parse_emergent_params(raw.get("emergent_params"))
                    if warn:
                        quarantine.append(f"{eid}: {warn}")

                    exotic_map[eid] = ExoticPrimitive(
                        id=eid,
                        name=str(raw["name"]).strip(),
                        valid_realm_levels=valid_realms,
                        realm_state_mutations=MappingProxyType(mutations),
                        energy_floor=require_positive(float(raw["energy_floor"]), "energy_floor"),
                        entropy_tax=require_positive(float(raw["entropy_tax"]), "entropy_tax"),
                        mass_to_range_exponent=require_finite(
                            float(raw["mass_to_range_exponent"]), "mass_to_range_exponent"
                        ),
                        base_range_m=require_positive(float(raw["base_range_m"]), "base_range_m"),
                        purity_cooldown_curve=PurityCooldownCurve(
                            base_cooldown_s=base_cd,
                            min_cooldown_s=min_cd,
                            purity_decay_rate=require_positive(
                                float(cd_raw["purity_decay_rate"]), "purity_decay_rate"
                            ),
                        ),
                        information_precondition=info_pre,
                        biological_backlash=BiologicalBacklash(
                            backlash_type=bl_type,
                            severity_base=require_unit_interval(
                                float(bl_raw["severity_base"]), "severity_base"
                            ),
                            overload_penalty_slope=require_unit_interval(
                                float(bl_raw["overload_penalty_slope"]), "overload_penalty_slope"
                            ),
                        ),
                        emergent_params=emergent,
                        affinity_vector=validate_affinity_vector(raw["affinity_vector"], eid),
                        stat_scaling_weights=validate_stat_weights(
                            raw["stat_scaling_weights"], eid
                        ),
                        survival_domain_role=str(raw["survival_domain_role"]).strip(),
                        backlash_candidates=parse_candidates(
                            raw["backlash_candidates"], families, eid
                        ),
                    )
                except Exception as exc:
                    quarantine.append(f"exotic:{eid}: {exc}")

            if not physical or not exotic_map:
                raise ValueError("0C physical or exotic primitive sets cannot be empty")
            if strict and quarantine:
                raise ValueError(f"Strict validation failed: {quarantine}")

            staged = RegistrySnapshot0C(
                backlash_families=families,
                family_order=family_order,
                polymer_modifiers=poly_mod,
                solvent_modifiers=solv_mod,
                medium_modifiers=med_mod,
                affinity_axes=tuple(exotic_doc["affinity_axes"]),
                schema_version=str(exotic_doc.get("schema_version", "0C.1.0")),
                mass_reference_kg=mass_ref,
                physical_primitives=MappingProxyType(physical),
                exotic_primitives=MappingProxyType(exotic_map),
                quarantine_reasons=tuple(quarantine),
                is_fallback=False,
            )
            with self._swap_lock:
                self._snapshot = staged
            return staged

        except Exception as exc:
            raise RegistryLoadError(f"0C load failed: {exc}") from exc
