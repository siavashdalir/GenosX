from __future__ import annotations

from pathlib import Path
from types import MappingProxyType

from module0_registry.loader_0b import Module0Registry0B

ROOT_DATA = Path(__file__).resolve().parents[2] / "modules" / "0_registry" / "data"


def test_planetary_science_priors_are_loaded_and_deeply_immutable() -> None:
    snapshot = Module0Registry0B(ROOT_DATA / "0b").load(strict=True)
    priors = snapshot.planetary_priors
    assert priors["schema_version"] == "0B.PLANETARY.1.0"
    assert "earth_neo_impact_intervals" in priors
    assert "formation_timeline" in priors
    assert isinstance(priors, MappingProxyType)
    assert isinstance(priors["sources"], tuple)
    try:
        priors["new_key"] = "not allowed"
        assert False, "snapshot must be immutable"
    except TypeError:
        pass
