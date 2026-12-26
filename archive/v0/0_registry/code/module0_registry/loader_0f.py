"""Thread-safe atomic snapshot loader and validator for Module 0F."""

from __future__ import annotations

import csv
import json
import threading
from pathlib import Path
from types import MappingProxyType

from .models_0f import (
    VALID_FUR_GROOMING_STATES,
    FurGroomingProfile,
    RegistrySnapshot0F,
    TailoringComponent,
    TailoringMaterial,
)
from .validators import parse_emergent_params, require_positive, require_unit_interval

MATERIALS_REQUIRED_COLUMNS: frozenset[str] = frozenset(
    {
        "id",
        "name",
        "material_class",
        "source_polymer_id",
        "armor_rating",
        "flexibility_retention",
        "thermal_insulation",
        "mass_density_kg_m2",
        "shader_roughness",
        "shader_metallic",
        "emergent_params",
    }
)


def build_fallback_snapshot_0f(reasons: tuple[str, ...] = ()) -> RegistrySnapshot0F:
    """Minimal deterministic fallback for 0F."""
    mats = {
        "BIO_HIDE": TailoringMaterial(
            "BIO_HIDE", "Fallback Bio-Hide", "BIO_HIDE_SILK", "POLYPEPTIDE", 0.42, 0.84, 0.68, 1.8, 0.62, 0.02
        )
    }
    comps = {
        "TORSO_SHELL_PANEL": TailoringComponent(
            "TORSO_SHELL_PANEL", "SHELL_PANEL", "Fallback Panel", ("Humanoid",), 0, 0.45
        )
    }
    groom = {
        "PUFFED": FurGroomingProfile("PUFFED", "Lofted coat", 1.38, 0.42, 0.55, 1.40, 1.28),
        "OILED_SLICK": FurGroomingProfile("OILED_SLICK", "Hydrophobic coat", 0.68, 0.90, 1.65, 0.85, 0.68),
    }
    return RegistrySnapshot0F(
        schema_version="0F.fallback",
        materials=MappingProxyType(mats),
        components=MappingProxyType(comps),
        fur_grooming_profiles=MappingProxyType(groom),
        quarantine_reasons=reasons,
        is_fallback=True,
    )


class Module0Registry0F:
    """Manages immutable 0F snapshots with cross-validation against 0A polymers and 0E heroes."""

    def __init__(
        self,
        data_dir: str | Path,
        valid_0a_polymer_ids: set[str] | None = None,
        valid_0e_hero_ids: set[str] | None = None,
    ) -> None:
        self._data_dir = Path(data_dir)
        self._valid_0a_polymer_ids = valid_0a_polymer_ids
        self._valid_0e_hero_ids = valid_0e_hero_ids
        self._swap_lock = threading.Lock()
        self._snapshot: RegistrySnapshot0F | None = None

    @property
    def snapshot(self) -> RegistrySnapshot0F:
        if self._snapshot is None:
            raise RuntimeError("Module0Registry0F has not been loaded yet")
        return self._snapshot

    def load(self, strict: bool = False) -> RegistrySnapshot0F:
        quarantine: list[str] = []
        try:
            with (self._data_dir / "tailoring_materials.csv").open(
                "r", encoding="utf-8", newline=""
            ) as fh:
                reader = csv.DictReader(fh)
                if reader.fieldnames is None:
                    raise ValueError("tailoring_materials.csv has no header row")
                missing = MATERIALS_REQUIRED_COLUMNS - set(reader.fieldnames)
                if missing:
                    raise ValueError(f"Missing required columns: {sorted(missing)}")
                mat_rows = list(reader)

            comp_doc = json.loads(
                (self._data_dir / "tailoring_components_and_grooming.json").read_text(
                    encoding="utf-8"
                )
            )

            materials: dict[str, TailoringMaterial] = {}
            for row in mat_rows:
                mid = (row.get("id") or "<unknown>").strip()
                try:
                    poly_id = row["source_polymer_id"].strip()
                    if (
                        self._valid_0a_polymer_ids is not None
                        and poly_id not in self._valid_0a_polymer_ids
                    ):
                        raise ValueError(f"Unknown 0A source_polymer_id: {poly_id}")

                    emergent, warn = parse_emergent_params(row.get("emergent_params"))
                    if warn:
                        quarantine.append(f"material:{mid}: {warn}")

                    materials[mid] = TailoringMaterial(
                        id=mid,
                        name=row["name"].strip(),
                        material_class=row["material_class"].strip(),
                        source_polymer_id=poly_id,
                        armor_rating=require_unit_interval(
                            float(row["armor_rating"]), "armor_rating"
                        ),
                        flexibility_retention=require_unit_interval(
                            float(row["flexibility_retention"]), "flexibility_retention"
                        ),
                        thermal_insulation=require_unit_interval(
                            float(row["thermal_insulation"]), "thermal_insulation"
                        ),
                        mass_density_kg_m2=require_positive(
                            float(row["mass_density_kg_m2"]), "mass_density_kg_m2"
                        ),
                        shader_roughness=require_unit_interval(
                            float(row["shader_roughness"]), "shader_roughness"
                        ),
                        shader_metallic=require_unit_interval(
                            float(row["shader_metallic"]), "shader_metallic"
                        ),
                        emergent_params=emergent,
                    )
                except Exception as exc:
                    quarantine.append(f"material:{mid}: {exc}")

            components: dict[str, TailoringComponent] = {}
            for raw_c in comp_doc["tailoring_components"]:
                cid = str(raw_c["id"]).strip()
                heroes = tuple(raw_c["compatible_hero_archetypes"])
                if self._valid_0e_hero_ids is not None:
                    bad_h = set(heroes) - self._valid_0e_hero_ids
                    if bad_h:
                        raise ValueError(f"Component {cid} unknown 0E heroes: {sorted(bad_h)}")
                ep, warn = parse_emergent_params(raw_c.get("emergent_params"))
                if warn:
                    quarantine.append(f"component:{cid}: {warn}")
                components[cid] = TailoringComponent(
                    id=cid,
                    component_category=str(raw_c["component_category"]),
                    name=str(raw_c["name"]),
                    compatible_hero_archetypes=heroes,
                    cutout_priority=int(raw_c["cutout_priority"]),
                    coverage_fraction=require_unit_interval(
                        float(raw_c["coverage_fraction"]), "coverage_fraction"
                    ),
                    emergent_params=ep,
                )

            groom_profiles: dict[str, FurGroomingProfile] = {}
            for gstate, raw_g in comp_doc["fur_grooming_states"].items():
                if gstate not in VALID_FUR_GROOMING_STATES:
                    raise ValueError(f"Invalid fur grooming state: {gstate}")
                ep, warn = parse_emergent_params(raw_g.get("emergent_params"))
                if warn:
                    quarantine.append(f"groom:{gstate}: {warn}")
                groom_profiles[gstate] = FurGroomingProfile(
                    state=gstate,
                    description=str(raw_g["description"]),
                    fur_volume_scale=require_positive(
                        float(raw_g["fur_volume_scale"]), "fur_volume_scale"
                    ),
                    armor_compression_factor=require_unit_interval(
                        float(raw_g["armor_compression_factor"]), "armor_compression_factor"
                    ),
                    specular_multiplier=require_positive(
                        float(raw_g["specular_multiplier"]), "specular_multiplier"
                    ),
                    insulation_multiplier=require_positive(
                        float(raw_g["insulation_multiplier"]), "insulation_multiplier"
                    ),
                    hydrodynamic_drag_multiplier=require_positive(
                        float(raw_g["hydrodynamic_drag_multiplier"]),
                        "hydrodynamic_drag_multiplier",
                    ),
                    emergent_params=ep,
                )

            if set(groom_profiles.keys()) != VALID_FUR_GROOMING_STATES:
                raise ValueError("Must define both PUFFED and OILED_SLICK fur grooming states")
            if not materials or not components:
                raise ValueError("0F materials and components cannot be empty")
            if strict and quarantine:
                raise ValueError(f"Strict validation failed: {quarantine}")

            staged = RegistrySnapshot0F(
                schema_version=str(comp_doc.get("schema_version", "0F.1.0")),
                materials=MappingProxyType(materials),
                components=MappingProxyType(components),
                fur_grooming_profiles=MappingProxyType(groom_profiles),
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
                    self._snapshot = build_fallback_snapshot_0f(tuple(quarantine))
                return self._snapshot
