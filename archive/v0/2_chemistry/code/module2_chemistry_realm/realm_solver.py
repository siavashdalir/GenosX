from __future__ import annotations

from types import MappingProxyType
from typing import Any

from .adapters_m0 import Module0Adapter
from .config import Module2Config
from .guardrails import clamp, sanitize_and_freeze_emergent_params
from .models import REALM_LEVEL_ORDER, Module1WorldBundle, RealmLayerSpec

REALM_COHESION_MODES: dict[str, str] = {
    "AIR": "FIELD_MEMORY",
    "LIQUID": "FLUID_RESONANCE",
    "SOLID": "LATTICE_IMPRINT",
    "PLASMA": "IONIC_FILAMENT",
    "SUPERCRITICAL": "PHASE_SUPERPOSITION",
    "COMPOUND": "HYBRID_GEL_COUPLING",
}

LAYER_COUPLING_BIASES: dict[str, float] = {
    "AIR": 0.65,
    "LIQUID": 0.90,
    "SOLID": 0.75,
    "PLASMA": 1.00,
    "SUPERCRITICAL": 0.95,
    "COMPOUND": 1.05,
}

LAYER_BLEED_BIASES: dict[str, float] = {
    "AIR": 0.70,
    "LIQUID": 0.85,
    "SOLID": 0.60,
    "PLASMA": 1.05,
    "SUPERCRITICAL": 1.00,
    "COMPOUND": 1.10,
}


class StratifiedCoupledRealmSolver:
    """
    Section 2.2 Solver:
      - Resolves all 6 stratified realm layers: AIR, LIQUID, SOLID, PLASMA, SUPERCRITICAL, COMPOUND
      - Explicitly surfaces 0B COMPOUND primitives alongside BASE primitives
      - Aggregates common_exotic_pools[] + cycle_driver energy leaks into energy_leak_budget
      - Filters 0C exotic_primitives where valid_realm_levels matches & energy_leak_budget >= energy_floor
      - Respects sterile worlds: abiotic resolution when EM/geothermal/pockets exist, inert otherwise
    """

    def __init__(self, m0: Module0Adapter, config: Module2Config) -> None:
        self.m0 = m0
        self.cfg = config

    def solve_realm_layers(self, bundle: Module1WorldBundle) -> MappingProxyType[str, RealmLayerSpec]:
        all_states = self.m0.list_state_primitives()
        all_exotics = self.m0.list_exotic_primitives()

        n_biomes = max(1, len(bundle.biomes))
        avg_em_flux = sum(b.cycle_driver.em_pulse_flux for b in bundle.biomes) / n_biomes
        avg_geo_pulse = sum(b.cycle_driver.geothermal_pulse for b in bundle.biomes) / n_biomes
        avg_tidal = sum(b.cycle_driver.tidal_amplitude for b in bundle.biomes) / n_biomes
        mag_strength = clamp(bundle.planetary_globals.magnetosphere_strength, 0.0, 5.0)
        base_pressure = max(0.0, bundle.planetary_globals.base_surface_pressure_atm)

        total_common_pools = sum(len(b.common_exotic_pools) for b in bundle.biomes)
        has_abiotic_activity = (
            avg_em_flux > 0.0
            or avg_geo_pulse > 0.0
            or total_common_pools > 0
            or len(bundle.unique_pockets) > 0
        )
        completely_inert_sterile = bundle.world_viability == "STERILE_WORLD" and not has_abiotic_activity

        # Map biome solvent pool state primitives to their 0B realm_level
        pool_states_by_realm: dict[str, set[str]] = {r: set() for r in REALM_LEVEL_ORDER}
        state_lookup = {s.id: s for s in all_states}
        for b in bundle.biomes:
            for sp in b.solvent_pools:
                if sp.state_primitive_id and sp.state_primitive_id in state_lookup:
                    pool_states_by_realm[state_lookup[sp.state_primitive_id].realm_level].add(sp.state_primitive_id)

        layers: dict[str, RealmLayerSpec] = {}
        for realm in REALM_LEVEL_ORDER:
            matching_pools: list[MappingProxyType[str, Any]] = []
            pool_flux_sum = 0.0
            for b in bundle.biomes:
                for ep in b.common_exotic_pools:
                    ep_realm = "AIR" if ep.realm_level == "GAS" else ep.realm_level
                    if ep_realm == realm:
                        pool_flux_sum += max(0.0, ep.energy_leak_flux)
                        matching_pools.append(
                            sanitize_and_freeze_emergent_params(
                                {
                                    "biome_id": b.biome_id,
                                    "pool_id": ep.pool_id,
                                    "realm_level": realm,
                                    "energy_leak_flux": round(ep.energy_leak_flux, 6),
                                    "trace_catalysts": list(ep.trace_catalysts),
                                },
                                max_depth=self.cfg.emergent_max_depth,
                                max_bytes=self.cfg.emergent_max_bytes,
                            )
                        )

            matching_pockets = [
                p
                for p in bundle.unique_pockets
                if ("AIR" if p.realm_level_hint == "GAS" else p.realm_level_hint) == realm
            ]
            pocket_flux = sum(max(0.0, p.em_flux) for p in matching_pockets) * 0.15

            # Compute physical state primitives for this realm (including explicit COMPOUND inclusion)
            state_ids: set[str] = set(pool_states_by_realm[realm])
            for st in all_states:
                if st.realm_level == realm or (realm == "COMPOUND" and st.state_category == "COMPOUND"):
                    state_ids.add(st.id)
            available_state_primitives = tuple(sorted(state_ids))

            if completely_inert_sterile:
                layers[realm] = RealmLayerSpec(
                    cohesion_mode=REALM_COHESION_MODES[realm],
                    coupling_to_physical=0.0,
                    cross_level_bleed=0.0,
                    energy_leak_budget=0.0,
                    available_state_primitives=available_state_primitives,
                    allowed_exotic_primitive_ids=(),
                    common_pools=tuple(matching_pools),
                )
                continue

            # Compute realm-specific energy leak budget
            env_leak = self._realm_environmental_leak(
                realm=realm,
                avg_em_flux=avg_em_flux,
                avg_geo_pulse=avg_geo_pulse,
                avg_tidal=avg_tidal,
                mag_strength=mag_strength,
                base_pressure=base_pressure,
            )
            energy_leak_budget = round(max(0.0, pool_flux_sum + env_leak + pocket_flux), 6)

            # Subtle coupling_to_physical (0.005 - 0.05) and cross_level_bleed (0.01 - 0.08)
            flux_intensity = clamp(
                0.45 * avg_em_flux
                + 0.30 * avg_geo_pulse
                + 0.15 * min(1.0, mag_strength)
                + 0.10 * min(1.0, pool_flux_sum / max(1.0, float(n_biomes))),
                0.0,
                1.0,
            )
            coupling_raw = self.cfg.coupling_min + (self.cfg.coupling_max - self.cfg.coupling_min) * flux_intensity * LAYER_COUPLING_BIASES[realm]
            bleed_raw = self.cfg.bleed_min + (self.cfg.bleed_max - self.cfg.bleed_min) * flux_intensity * LAYER_BLEED_BIASES[realm]

            coupling = round(clamp(coupling_raw, self.cfg.coupling_min, self.cfg.coupling_max), 6)
            bleed = round(clamp(bleed_raw, self.cfg.bleed_min, self.cfg.bleed_max), 6)

            # Filter Module 0C exotic primitives by valid_realm_levels and energy_floor
            allowed_exotics = tuple(
                sorted(
                    ex.id
                    for ex in all_exotics
                    if realm in ex.valid_realm_levels and energy_leak_budget >= ex.energy_floor
                )
            )

            layers[realm] = RealmLayerSpec(
                cohesion_mode=REALM_COHESION_MODES[realm],
                coupling_to_physical=coupling,
                cross_level_bleed=bleed,
                energy_leak_budget=energy_leak_budget,
                available_state_primitives=available_state_primitives,
                allowed_exotic_primitive_ids=allowed_exotics,
                common_pools=tuple(matching_pools),
            )

        return MappingProxyType(layers)

    @staticmethod
    def _realm_environmental_leak(
        *,
        realm: str,
        avg_em_flux: float,
        avg_geo_pulse: float,
        avg_tidal: float,
        mag_strength: float,
        base_pressure: float,
    ) -> float:
        pressure_boost = min(1.5, base_pressure / 25.0)
        if realm == "AIR":
            return 0.65 * avg_em_flux + 0.20 * min(1.0, mag_strength) + 0.10 * avg_tidal
        if realm == "LIQUID":
            return 0.50 * avg_tidal + 0.35 * avg_geo_pulse + 0.15 * avg_em_flux
        if realm == "SOLID":
            return 0.65 * avg_geo_pulse + 0.20 * avg_tidal + 0.10 * avg_em_flux
        if realm == "PLASMA":
            return 0.80 * avg_em_flux * (0.6 + 0.4 * min(1.0, mag_strength)) + 0.15 * avg_geo_pulse
        if realm == "SUPERCRITICAL":
            return (0.45 * avg_geo_pulse + 0.35 * avg_em_flux) * (0.5 + 0.5 * pressure_boost)
        # COMPOUND
        return 0.40 * avg_em_flux + 0.35 * avg_geo_pulse + 0.25 * avg_tidal
