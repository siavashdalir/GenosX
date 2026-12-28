from __future__ import annotations

import json
import math
from pathlib import Path

from module1_world_engine.sky_catalogue import build_sky_catalogue


def test_ev01_generates_real_138_entry_lightweight_catalogue_without_worlds():
    repository = Path(__file__).resolve().parents[3]
    default = json.loads(
        (repository / "fixtures" / "generation" / "default.json").read_text(
            encoding="utf-8"
        )
    )
    result = build_sky_catalogue(
        count=138,
        root_seed=default["seed"],
        formation_settings=default["formation"],
    )

    assert result["system_count"] == 138
    assert result["full_world_generation_count"] == 0
    assert result["production_generation"] is False
    assert len({row["system_id"] for row in result["systems"]}) == 138
    for row in result["systems"]:
        assert row["full_world_generated"] is False
        observables = row["sky_observables"]
        assert observables["distance_pc"] > 0.0
        assert observables["parallax_mas"] > 0.0
        assert all(
            math.isfinite(observables[key])
            for key in (
                "distance_pc", "parallax_mas",
                "effective_temperature_K_proxy",
                "absolute_magnitude_v_proxy",
                "apparent_magnitude_v_proxy",
                "color_index_bv_proxy",
                "visual_extinction_mag_proxy",
            )
        )
        position = observables["sky_position_pc"]
        assert all(math.isfinite(position[axis]) for axis in ("x", "y", "z"))
        assert row["catalogue_role"] == "lightweight_observable_sky_system"
        assert "world_state.json" not in row
