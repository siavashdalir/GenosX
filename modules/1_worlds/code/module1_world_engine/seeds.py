"""Stable hierarchical seed derivation; never touches Python's global RNG."""
from __future__ import annotations
import hashlib
import json
from typing import Any


def derive_seed(root_seed: int, *path: str) -> int:
    payload = json.dumps([int(root_seed), *path], ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return int.from_bytes(hashlib.sha256(payload).digest()[:8], "big", signed=False)


def seed_tree(root_seed: int, server_id: str, world_id: str) -> dict[str, Any]:
    system = derive_seed(root_seed, server_id, "system")
    planet = derive_seed(system, world_id, "planet")
    streams = {name: derive_seed(planet, name) for name in (
        "orbit", "interior", "plates", "relief", "hydrology", "climate",
        "geochemistry", "biomes", "history", "events", "pockets",
    )}
    return {"root_seed": int(root_seed), "server_id": server_id, "system_seed": system,
            "planet_seed": planet, "streams": streams}