"""Tests for emergent_params guardrails, epsilon math clamps, and defensive Module 0 adapter."""

from __future__ import annotations

import math
from types import MappingProxyType

import pytest

from module3_evolution_engine.guards import (
    EmergentParamsError,
    ensure_finite,
    freeze_emergent_params,
    safe_div,
    validate_emergent_params,
)
from module3_evolution_engine.m0_adapter import Module0Adapter
from legacy_test_fixtures import MockOutcomeDataclass


def test_emergent_params_frozen_depth_bytes_and_nan() -> None:
    frozen = validate_emergent_params({"a": {"b": {"c": {"d": 1.5}}}})
    assert isinstance(frozen, MappingProxyType)
    assert isinstance(frozen["a"], MappingProxyType)

    with pytest.raises(TypeError):
        frozen["new_key"] = 1  # type: ignore[index]

    # Exceeds max_depth=4
    with pytest.raises(EmergentParamsError):
        validate_emergent_params({"a": {"b": {"c": {"d": {"e": 1}}}}})

    # Rejects NaN and Inf
    with pytest.raises(EmergentParamsError):
        validate_emergent_params({"bad": float("nan")})
    with pytest.raises(EmergentParamsError):
        validate_emergent_params({"bad": float("inf")})

    # Exceeds max_bytes=8192 unless optional telemetry key is pruned
    oversized = {"core": 1, "telemetry_blob": "x" * 9000}
    with pytest.raises(EmergentParamsError):
        validate_emergent_params(oversized)

    pruned = freeze_emergent_params(oversized, prune_optional_keys=("telemetry_blob",))
    assert "telemetry_blob" not in pruned
    assert pruned["core"] == 1


def test_epsilon_division_and_nan_sanitization() -> None:
    assert safe_div(10.0, 0.0) > 0.0
    assert math.isfinite(safe_div(0.0, -0.0))
    assert ensure_finite(float("nan"), "stat", default=0.25) == 0.25
    with pytest.raises(ValueError):
        ensure_finite(float("inf"), "stat")


def test_defensive_m0_adapter_handles_varied_dataclass_attributes() -> None:
    def mock_eco(s0d, rule, init_stats, targ_stats, atk_vec, targ_vuln, init_purity):
        return MockOutcomeDataclass(
            success_probability=0.82,
            initiator_wins=True,
            mass_transfer=0.31,
            purity_gain=0.04,
        )

    def mock_comp(s0d, stat_values, metabolic_surplus, cluster_counts=None):
        return {
            "scaled_stats": {k: v * 1.1 for k, v in stat_values.items()},
            "effective_tier": 3,
            "cost_weight": 0.09,
        }

    adapter = Module0Adapter(
        evaluators={
            "evaluate_ecological_interaction": mock_eco,
            "evaluate_tier_compounding": mock_comp,
        }
    )

    eco_res = adapter.evaluate_ecological_interaction(
        rule_id="PREDATION",
        init_stats={"strength": 0.6},
        targ_stats={"evasion": 0.3},
        atk_vec={"Strength": 0.7},
        targ_vuln={"Strength": 0.6},
        init_purity=0.3,
    )
    assert eco_res["success"] is True
    assert eco_res["score"] == pytest.approx(0.82)
    assert eco_res["energy_delta"] == pytest.approx(0.31)
    assert eco_res["purity_delta"] == pytest.approx(0.04)

    comp_res = adapter.evaluate_tier_compounding({"strength": 0.5}, 0.4, {"CORE_REACTOR": 2})
    assert comp_res["complexity_tier"] == 3
    assert comp_res["metabolic_tax"] == pytest.approx(0.09)
    assert comp_res["compounded_stats"]["strength"] == pytest.approx(0.55)
