"""Parser and validator for the unified 0C backlash compatibility contract."""

from __future__ import annotations

import json
import math
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping

from .models_0b import VALID_REALM_LEVELS
from .models_0c import BacklashFamily
from .validators import deep_freeze_json, reject_duplicate_id, require_positive, require_unit_interval

BACKLASH_FAMILY_COUNT = 10


def parse_candidates(
    raw: Any, families: Mapping[str, BacklashFamily], label: str
) -> Mapping[str, float]:
    if not isinstance(raw, dict) or not raw:
        raise ValueError(f"{label}: backlash_candidates must be a non-empty object")
    unknown = set(raw) - set(families)
    if unknown:
        raise ValueError(f"{label}: unknown backlash families {sorted(unknown)}")
    values = {str(k): require_positive(v, f"{label}.{k}") for k, v in raw.items()}
    total = sum(values.values())
    return MappingProxyType({k: v / total for k, v in sorted(values.items())})


def load_backlash(path: Path):
    """Load both dense baseline modifiers and Gemini's sparse compatibility maps.

    Each sparse modifier defaults to neutral (1.0). The two independently authored
    layers are reconciled with a geometric mean, avoiding either source dominating
    while preserving the invariant that all effective multipliers stay positive.
    """
    doc = json.loads(path.read_text(encoding="utf-8"))
    families: dict[str, BacklashFamily] = {}
    for raw in doc["families"]:
        fid = raw["id"]
        reject_duplicate_id(families, fid)
        families[fid] = BacklashFamily(
            id=fid,
            base_severity=require_unit_interval(raw["base_severity"], fid),
            recovery_time_s=require_positive(raw["recovery_time_s"], fid),
            recovery_energy_cost=require_positive(raw["recovery_energy_cost"], fid),
            description=str(raw["description"]),
            name=str(raw.get("name", raw["id"])),
            legacy_category=str(raw.get("legacy_category", "")),
            recovery_cooldown_s=require_positive(raw.get("recovery_cooldown_s", 1.0), fid),
            emergent_params=deep_freeze_json(raw.get("emergent_params", {})),
        )
    order = tuple(doc["family_order"])
    if len(families) != BACKLASH_FAMILY_COUNT or sorted(order) != sorted(families):
        raise ValueError("backlash_families must define 10 families matching family_order")

    def table(key: str, compatibility_key: str | None = None) -> Mapping[str, tuple[float, ...]]:
        out: dict[str, tuple[float, ...]] = {}
        raw_table = doc[key]
        compatibility = doc.get(compatibility_key, {}) if compatibility_key else {}
        if not isinstance(compatibility, dict):
            raise ValueError(f"{compatibility_key}: expected an object")
        for record_id, values in raw_table.items():
            if len(values) != len(order):
                raise ValueError(f"{key}.{record_id}: expected {len(order)} multipliers")
            extra = compatibility.get(record_id, {})
            if not isinstance(extra, dict):
                raise ValueError(f"{compatibility_key}.{record_id}: expected an object")
            unknown = set(extra) - set(order)
            if unknown:
                raise ValueError(f"{compatibility_key}.{record_id}: unknown families {sorted(unknown)}")
            fused = []
            for family_id, value in zip(order, values):
                base = require_positive(value, f"{key}.{record_id}.{family_id}")
                modifier = require_positive(extra.get(family_id, 1.0), f"{compatibility_key}.{record_id}.{family_id}")
                fused.append(math.sqrt(base * modifier))
            out[record_id] = tuple(fused)
        if set(compatibility) - set(raw_table):
            raise ValueError(f"{compatibility_key}: contains unknown record IDs")
        return MappingProxyType(out)

    media = table("medium_modifiers", "gemini_medium_modifiers")
    if set(media) != VALID_REALM_LEVELS:
        raise ValueError("medium_modifiers must cover every realm level")
    return (
        MappingProxyType(families),
        order,
        table("polymer_modifiers", "polymer_susceptibility"),
        table("solvent_modifiers", "gemini_solvent_modifiers"),
        media,
    )
