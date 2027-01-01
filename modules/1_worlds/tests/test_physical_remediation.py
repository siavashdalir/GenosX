from __future__ import annotations

from types import SimpleNamespace
import math
import numpy as np
import pytest

from module1_world_engine._shared import WorldGenerationConfig
from module1_world_engine.climate import _climate
from module1_world_engine.geological_history import detect_geological_boundaries
from module1_world_engine.planet_config_builder import _module0_relative_inventory
from module1_world_engine.thermal_evolution import evolve_thermal_history


def test_earth_reference_thermal_history_cools_and_matches_heat_flow_envelope():
    result = evolve_thermal_history(
        mass_kg=5.9722e24, radius_m=6.371e6, age_myr=4500.0,
        initial_mantle_temperature_K=2200.0, initial_core_temperature_K=4800.0,
        radiogenic_power_w=6.0e13, radiogenic_half_life_myr=3000.0,
        reference_surface_heat_flux_w_m2=0.08,
        core_mantle_conductance_w_m2_k=1.0e-6, step_myr=10.0,
    )
    assert result[-1].mantle_temperature_K < result[0].mantle_temperature_K
    assert 1400.0 <= result[-1].mantle_temperature_K <= 1900.0
    assert 0.04 <= result[-1].surface_heat_flux_w_m2 <= 0.12
    assert all(np.isfinite(state.energy_budget_residual_w) for state in result)
    max_audit_residual = max(abs(state.energy_budget_residual_w) for state in result)
    characteristic_power = max(
        max(state.radiogenic_power_w, state.secular_cooling_power_w)
        for state in result
    )
    assert 0.0 < max_audit_residual / characteristic_power < 2.0e-4
    assert result[-1].radiogenic_power_w / 1.0e12 == pytest.approx(21.2132, abs=0.01)
    assert result[-1].secular_cooling_power_w / 1.0e12 == pytest.approx(38.912, abs=0.02)


def test_thermal_integration_converges_under_step_halving():
    common = dict(
        mass_kg=5.9722e24, radius_m=6.371e6, age_myr=4500.0,
        radiogenic_power_w=6.0e13, radiogenic_half_life_myr=3000.0,
        reference_surface_heat_flux_w_m2=0.08, core_mantle_conductance_w_m2_k=1.0e-6,
    )
    coarse = evolve_thermal_history(**common, step_myr=10.0)[-1]
    fine = evolve_thermal_history(**common, step_myr=5.0)[-1]
    assert abs(coarse.mantle_temperature_K - fine.mantle_temperature_K) < 5.0
    assert abs(coarse.core_temperature_K - fine.core_temperature_K) < 5.0


def _rk4_thermal_reference(*, step_myr: float = 2.0):
    """Independent fourth-order integration of the declared two-reservoir ODE."""
    mass_kg = 5.9722e24
    radius_m = 6.371e6
    age_myr = 4500.0
    radiogenic_power_w = 6.0e13
    radiogenic_half_life_myr = 3000.0
    mantle_capacity = mass_kg * 0.67 * 1200.0
    core_capacity = mass_kg * 0.33 * 800.0
    surface_area = 4.0 * math.pi * radius_m**2
    boundary_area = 4.0 * math.pi * (radius_m * 0.55) ** 2
    seconds_per_myr = 1.0e6 * 365.25 * 86400.0

    def derivative(time_myr, mantle_temperature, core_temperature):
        radiogenic = radiogenic_power_w * 0.5 ** (
            time_myr / radiogenic_half_life_myr
        )
        excess = max(0.0, mantle_temperature - 250.0)
        cooling = 0.08 * (excess / (1600.0 - 250.0)) ** 2 * surface_area
        exchange = (core_temperature - mantle_temperature) * boundary_area * 1.0e-6
        return (
            (radiogenic + exchange - cooling) * seconds_per_myr / mantle_capacity,
            (-exchange) * seconds_per_myr / core_capacity,
        )

    steps = round(age_myr / step_myr)
    dt = age_myr / steps
    mantle_temperature, core_temperature = 2200.0, 4800.0
    time_myr = 0.0
    for _ in range(steps):
        k1 = derivative(time_myr, mantle_temperature, core_temperature)
        k2 = derivative(
            time_myr + dt / 2,
            mantle_temperature + dt * k1[0] / 2,
            core_temperature + dt * k1[1] / 2,
        )
        k3 = derivative(
            time_myr + dt / 2,
            mantle_temperature + dt * k2[0] / 2,
            core_temperature + dt * k2[1] / 2,
        )
        k4 = derivative(
            time_myr + dt,
            mantle_temperature + dt * k3[0],
            core_temperature + dt * k3[1],
        )
        mantle_temperature += dt * (k1[0] + 2*k2[0] + 2*k3[0] + k4[0]) / 6
        core_temperature += dt * (k1[1] + 2*k2[1] + 2*k3[1] + k4[1]) / 6
        time_myr += dt
    return mantle_temperature, core_temperature


def test_explicit_thermal_integrator_converges_to_independent_rk4_reference():
    common = dict(
        mass_kg=5.9722e24, radius_m=6.371e6, age_myr=4500.0,
        radiogenic_power_w=6.0e13, radiogenic_half_life_myr=3000.0,
        reference_surface_heat_flux_w_m2=0.08,
        core_mantle_conductance_w_m2_k=1.0e-6,
    )
    reference_mantle, reference_core = _rk4_thermal_reference(step_myr=2.0)
    coarse = evolve_thermal_history(**common, step_myr=10.0)[-1]
    fine = evolve_thermal_history(**common, step_myr=5.0)[-1]
    coarse_error = math.hypot(
        coarse.mantle_temperature_K - reference_mantle,
        coarse.core_temperature_K - reference_core,
    )
    fine_error = math.hypot(
        fine.mantle_temperature_K - reference_mantle,
        fine.core_temperature_K - reference_core,
    )
    assert coarse_error > 0.0
    assert 1.8 < coarse_error / fine_error < 2.2
    assert fine_error < 0.07


def test_thermal_energy_audit_is_independent_and_converges_under_step_halving():
    common = dict(
        mass_kg=5.9722e24, radius_m=6.371e6, age_myr=4500.0,
        radiogenic_power_w=6.0e13, radiogenic_half_life_myr=3000.0,
        reference_surface_heat_flux_w_m2=0.08,
        core_mantle_conductance_w_m2_k=1.0e-6,
    )
    coarse = evolve_thermal_history(**common, step_myr=10.0)
    fine = evolve_thermal_history(**common, step_myr=5.0)
    coarse_residual = max(abs(state.energy_budget_residual_w) for state in coarse)
    fine_residual = max(abs(state.energy_budget_residual_w) for state in fine)
    assert coarse_residual > 0.0
    assert fine_residual < coarse_residual * 0.6
    assert fine_residual > 0.0


def test_stellar_uv_flux_dilutes_with_inverse_square_orbit():
    physics = {
        "gravity_g": 1.0, "base_surface_pressure_atm": 1.0,
        "equilibrium_temp_greenhouse_K": 288.0, "axial_tilt_deg": 23.4,
        "rotation_hours": 24.0, "magnetosphere_strength": 0.0, "tidally_locked": False,
    }
    grid = {
        "elevation_m": np.zeros((8, 16)), "lat_deg": np.zeros((8, 16)),
        "lon_deg": np.zeros((8, 16)),
    }
    base = {
        "star": {"uv_radiation": 1.0, "uv_radiation_reference_au": 1.0, "flare_activity": 0.1},
        "planet": {"orbital_au": 1.0, "atm_pressure_atm": 1.0},
    }
    one = _climate(WorldGenerationConfig.from_dict(base), physics, grid)["radiation_flux_map"]
    farther = dict(base, planet=dict(base["planet"], orbital_au=2.0))
    two = _climate(WorldGenerationConfig.from_dict(farther), physics, grid)["radiation_flux_map"]
    assert np.allclose(two, one / 4.0)


def test_module0_volatile_inventory_uses_chemical_class_and_snow_line():
    elements = {
        "H": SimpleNamespace(cosmic_abundance=1.0, role_flags="EXOTIC_CARRIER", chemical_class="NONMETAL"),
        "Fe": SimpleNamespace(cosmic_abundance=0.7, role_flags="CATALYST", chemical_class="TRANSITION_METAL"),
        "H2O": SimpleNamespace(cosmic_abundance=0.9, role_flags="SOLVENT_CANDIDATE", chemical_class="POLAR_SOLVENT"),
    }
    snapshot = SimpleNamespace(s0a=SimpleNamespace(elements=elements))
    inner = _module0_relative_inventory(snapshot, metallicity_dex=0.0, orbital_au=0.5, snow_line_au=2.7)
    outer = _module0_relative_inventory(snapshot, metallicity_dex=0.0, orbital_au=8.0, snow_line_au=2.7)
    assert outer["H2O"] > inner["H2O"]
    assert outer["Fe"] == pytest.approx(inner["Fe"])
    assert outer["H"] == pytest.approx(inner["H"])


def test_geological_boundaries_detect_persistent_cumulative_change():
    states = [
        {"age_myr": float(age), "mantle_temperature_K": float(temp),
         "surface_temperature_K": 288.0, "surface_pressure_atm": 1.0,
         "solvent_coverage": 0.4, "redox_score": 0.2,
         "tectonic_activity": 0.7, "magnetic_field_strength": 0.8}
        for age, temp in zip(range(1000, -1, -100),
                             [2200, 2150, 2080, 2000, 1920, 1840, 1760, 1680, 1600, 1520, 1440])
    ]
    boundaries = detect_geological_boundaries([], states, minimum_persistence_myr=5.0,
                                               minimum_boundary_spacing_myr=100.0)
    assert len(boundaries) >= 3
    assert [x.age_myr for x in boundaries] == sorted([x.age_myr for x in boundaries], reverse=True)
    assert all(x.state_changes for x in boundaries)


def test_constant_geological_state_has_no_fabricated_boundaries():
    state = {"mantle_temperature_K": 1800.0, "surface_temperature_K": 288.0,
             "surface_pressure_atm": 1.0, "solvent_coverage": 0.4,
             "redox_score": 0.2, "tectonic_activity": 0.7, "magnetic_field_strength": 0.8}
    rows = [dict(state, age_myr=float(age)) for age in (1000, 900, 800, 700, 600, 500, 400)]
    assert detect_geological_boundaries([], rows) == []


def test_spherical_noise_smoothing_does_not_wrap_across_poles():
    from module1_world_engine.surface_grid import _smooth_spherical_noise
    noise = np.zeros((6, 8), dtype=float)
    noise[0, :] = 1.0
    smoothed = _smooth_spherical_noise(noise, iterations=1)
    assert np.all(smoothed[-1, :] == 0.0)
    assert np.all(smoothed[0, :] > 0.0)


def test_geothermal_vent_density_is_consumed_by_planetary_physics():
    from module1_world_engine.planetary import _physics
    low = WorldGenerationConfig.from_dict({"cycle_triggers": {"geothermal_vent_density": 0.0}})
    high = WorldGenerationConfig.from_dict({"cycle_triggers": {"geothermal_vent_density": 4.0}})
    assert _physics(high)["geothermal_vent_density"] > _physics(low)["geothermal_vent_density"]


def test_core_mantle_exchange_uses_declared_boundary_area_and_allows_reverse_flow():
    common = {
        "mass_kg": 5.9722e24,
        "radius_m": 6.371e6,
        "age_myr": 0.0,
        "initial_mantle_temperature_K": 1500.0,
        "initial_core_temperature_K": 4000.0,
        "core_mantle_conductance_w_m2_k": 1e-6,
    }
    large_core = evolve_thermal_history(**common, core_radius_fraction=0.8)[0]
    small_core = evolve_thermal_history(**common, core_radius_fraction=0.4)[0]
    assert large_core.core_mantle_exchange_power_w == pytest.approx(
        4.0 * small_core.core_mantle_exchange_power_w
    )
    reverse = evolve_thermal_history(
        **{**common, "initial_mantle_temperature_K": 4000.0,
           "initial_core_temperature_K": 1500.0},
        core_radius_fraction=0.8,
    )[0]
    assert reverse.core_mantle_exchange_power_w < 0
    with pytest.raises(ValueError, match="core_radius_fraction"):
        evolve_thermal_history(**common, core_radius_fraction=1.0)
