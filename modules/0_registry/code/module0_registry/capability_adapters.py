"""Standard GenosX capability adapters owned by Module 0."""
from __future__ import annotations
from typing import Any
from .registry import Module0Registry

def load_live_snapshot(*, inputs: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """Load Module 0 using its strict, immutable, no-fallback bootstrap."""
    return {"snapshot": Module0Registry.require_live_snapshot(inputs["data_root"])}
