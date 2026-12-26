"""Sample world scenarios: Earth-like, Mercury/Metal-Tidal, Sterile, and Nudged-Viable."""

from __future__ import annotations

from pathlib import Path

from module1_world_engine import (
    CycleTriggerInput,
    PlanetInput,
    StarInput,
    WorldEngine,
    WorldInput,
)


def build_sample_scenarios() -> dict[str, WorldInput]:
    return {
        "earth_like": WorldInput(
            seed=42,
            world_id="earth_prime",
            star=StarInput(luminosity_solar=1.0, uv_radiation=1.0, flare_activity=0.08),
            planet=PlanetInput(
                mass_earth=1.0,
                radius_earth=1.0,
                orbital_au=1.0,
                axial_tilt_deg=23.4,
                core_heat_index=1.0,
                atm_pressure_atm=1.0,
                element_abundances={
                    "C": 0.08, "H": 0.35, "N": 0.20, "O": 0.30,
                    "H2O": 0.65, "N2": 0.25, "O2": 0.08, "CO2": 0.02,
                },
            ),
            cycle_triggers=CycleTriggerInput(
                has_moon=True,
                moon_mass_ratio=0.0123,
                moon_orbit_dist=1.0,
                rotation_hours=24.0,
                geothermal_vent_density=0.45,
            ),
            unique_quota=4,
            require_life=False,
        ),
        "mercury_metal_tidal": WorldInput(
            seed=108,
            world_id="hermes_tidal",
            star=StarInput(luminosity_solar=1.15, uv_radiation=3.5, flare_activity=0.85),
            planet=PlanetInput(
                mass_earth=0.55,
                radius_earth=0.72,
                orbital_au=0.39,
                axial_tilt_deg=2.1,
                core_heat_index=1.6,
                atm_pressure_atm=0.18,
                element_abundances={"Hg": 0.40, "Ga": 0.25, "S": 0.20, "CO2": 0.15},
            ),
            cycle_triggers=CycleTriggerInput(
                has_moon=True,
                moon_mass_ratio=0.035,
                moon_orbit_dist=0.55,
                rotation_hours=140.0,
                geothermal_vent_density=0.9,
            ),
            unique_quota=6,
            require_life=False,
        ),
        "sterile_void": WorldInput(
            seed=999,
            world_id="nyx_sterile",
            star=StarInput(luminosity_solar=0.2, uv_radiation=6.0, flare_activity=2.8),
            planet=PlanetInput(
                mass_earth=0.08,
                radius_earth=0.42,
                orbital_au=12.0,
                axial_tilt_deg=0.5,
                core_heat_index=0.02,
                atm_pressure_atm=1e-6,
                element_abundances={"He": 0.80, "Ne": 0.20},
            ),
            cycle_triggers=CycleTriggerInput(
                has_moon=False,
                moon_mass_ratio=0.0,
                moon_orbit_dist=0.0,
                rotation_hours=480.0,
                geothermal_vent_density=0.0,
            ),
            unique_quota=2,
            require_life=False,
        ),
    }


def run_all_scenarios(
    data_root: str | Path = "data",
    output_root: str | Path = "outputs/module1",
) -> None:
    engine = WorldEngine(data_root=data_root)
    for name, world_in in build_sample_scenarios().items():
        target = Path(output_root) / name
        bundle = engine.generate(world_in, output_dir=target)
        print(
            f"[{name}] viability={bundle.world_state.world_viability} "
            f"biomes={len(bundle.world_state.biomes)} "
            f"pockets={len(bundle.unique_pockets)} -> {target}"
        )


if __name__ == "__main__":
    run_all_scenarios()
