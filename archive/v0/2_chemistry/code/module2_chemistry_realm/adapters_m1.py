from __future__ import annotations

import csv
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .exceptions import GuardrailViolationError, NonFiniteValueError, SchemaContractQuarantineError
from .guardrails import assert_finite, sanitize_and_freeze_emergent_params
from .models import (
    BiomeAdjacencyEdge,
    BiomeMicroclimate,
    ChemicalViabilityPrecheck,
    CommonExoticPool,
    CycleDriver,
    Module1Biome,
    Module1WorldBundle,
    PlanetaryGlobals,
    SolventPool,
    TerrainPhysics,
    UniquePocket,
    WorldViability,
)

REQUIRED_BIOMES_SUMMARY_COLS: tuple[str, ...] = (
    "world_id",
    "biome_id",
    "relief_archetype",
    "lat_deg",
    "lon_deg",
    "elevation_m",
    "local_pressure_atm",
    "temp_night_min_K",
    "temp_day_peak_K",
    "day_length_hours",
    "mountain_shadow_factor",
    "dominant_cycle_mechanism",
    "cycle_frequency_hz_norm",
    "energy_ceiling",
    "stability_index",
    "viable_backbone_count",
)

REQUIRED_ADJACENCY_COLS: tuple[str, ...] = (
    "world_id",
    "from_biome_id",
    "to_biome_id",
    "elevation_delta_m",
    "temp_delta_K",
    "pressure_delta_atm",
    "barrier_difficulty_norm",
    "migration_corridor_type",
)

REQUIRED_UNIQUE_POCKETS_COLS: tuple[str, ...] = (
    "world_id",
    "pocket_id",
    "biome_id",
    "realm_level_hint",
    "local_temp_K",
    "local_pressure_atm",
    "em_flux",
    "trace_elements_pipe",
    "habitat_geometry_hint",
    "isolation_shield_score",
)

VALID_WORLD_VIABILITY: frozenset[str] = frozenset({"VIABLE_LIFE", "STERILE_WORLD", "NUDGED_VIABLE"})


def _reject_nonfinite_json_constant(token: str) -> Any:
    raise SchemaContractQuarantineError(f"Non-finite JSON constant rejected: {token!r}")


def _req_float(mapping: Mapping[str, Any], key: str, context: str) -> float:
    if key not in mapping:
        raise SchemaContractQuarantineError(f"Missing required float field '{key}' in {context}")
    try:
        return assert_finite(float(mapping[key]), f"{context}.{key}")
    except (TypeError, ValueError, NonFiniteValueError) as exc:
        raise SchemaContractQuarantineError(f"Invalid float '{key}' in {context}: {mapping[key]!r}") from exc


def _req_str(mapping: Mapping[str, Any], key: str, context: str) -> str:
    if key not in mapping or mapping[key] is None:
        raise SchemaContractQuarantineError(f"Missing required string field '{key}' in {context}")
    val = str(mapping[key]).strip()
    if not val:
        raise SchemaContractQuarantineError(f"Empty required string field '{key}' in {context}")
    return val


def _req_int(mapping: Mapping[str, Any], key: str, context: str) -> int:
    if key not in mapping:
        raise SchemaContractQuarantineError(f"Missing required int field '{key}' in {context}")
    try:
        return int(mapping[key])
    except (TypeError, ValueError) as exc:
        raise SchemaContractQuarantineError(f"Invalid int '{key}' in {context}: {mapping[key]!r}") from exc


def _req_mapping(mapping: Mapping[str, Any], key: str, context: str) -> Mapping[str, Any]:
    val = mapping.get(key)
    if not isinstance(val, Mapping):
        raise SchemaContractQuarantineError(f"Expected object '{key}' in {context}")
    return val


def _read_csv_checked(path: Path, required_cols: tuple[str, ...]) -> list[dict[str, str]]:
    if not path.is_file():
        raise SchemaContractQuarantineError(f"Missing required Module 1 CSV file: {path}")
    try:
        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None:
                raise SchemaContractQuarantineError(f"CSV file lacks header row: {path}")
            missing = [col for col in required_cols if col not in reader.fieldnames]
            if missing:
                raise SchemaContractQuarantineError(
                    f"CSV file {path.name} missing required columns: {missing}"
                )
            rows: list[dict[str, str]] = []
            for idx, row in enumerate(reader, start=2):
                if None in row:
                    raise SchemaContractQuarantineError(
                        f"Malformed extra CSV columns at {path.name} line {idx}"
                    )
                if any(row.get(col) is None for col in required_cols):
                    raise SchemaContractQuarantineError(
                        f"Truncated CSV row at {path.name} line {idx}"
                    )
                rows.append({k: (v or "").strip() for k, v in row.items()})
            return rows
    except SchemaContractQuarantineError:
        raise
    except Exception as exc:
        raise SchemaContractQuarantineError(f"Failed reading CSV {path}: {exc}") from exc


class Module1BundleAdapter:
    """
    Loads and strictly validates an outputs/module1/<world_id>/ bundle.
    Applies schema_contract_quarantine on malformed JSON, CSV, or cross-file inconsistencies.
    """

    def __init__(self, *, max_depth: int = 4, max_bytes: int = 8192) -> None:
        self.max_depth = max_depth
        self.max_bytes = max_bytes

    def load_bundle(self, bundle_dir: str | Path) -> Module1WorldBundle:
        root = Path(bundle_dir)
        if not root.is_dir():
            raise SchemaContractQuarantineError(f"Module 1 bundle directory not found: {root}")

        world_state_path = root / "world_state.json"
        if not world_state_path.is_file():
            raise SchemaContractQuarantineError(f"Missing world_state.json in {root}")

        try:
            raw_json = world_state_path.read_text(encoding="utf-8")
            ws = json.loads(raw_json, parse_constant=_reject_nonfinite_json_constant)
        except SchemaContractQuarantineError:
            raise
        except Exception as exc:
            raise SchemaContractQuarantineError(f"Corrupt world_state.json in {root}: {exc}") from exc

        if not isinstance(ws, Mapping):
            raise SchemaContractQuarantineError("world_state.json root must be a JSON object")

        schema_version = _req_str(ws, "schema_version", "world_state")
        world_id = _req_str(ws, "world_id", "world_state")
        seed = _req_int(ws, "seed", "world_state")
        viability_str = _req_str(ws, "world_viability", "world_state")
        if viability_str not in VALID_WORLD_VIABILITY:
            raise SchemaContractQuarantineError(f"Invalid world_viability: {viability_str!r}")
        world_viability: WorldViability = viability_str  # type: ignore[assignment]
        module0_fallback_active = bool(ws.get("module0_fallback_active", False))

        pg_raw = _req_mapping(ws, "planetary_globals", "world_state")
        planetary_globals = PlanetaryGlobals(
            gravity_g=_req_float(pg_raw, "gravity_g", "planetary_globals"),
            escape_velocity_factor=_req_float(pg_raw, "escape_velocity_factor", "planetary_globals"),
            base_surface_pressure_atm=_req_float(pg_raw, "base_surface_pressure_atm", "planetary_globals"),
            magnetosphere_strength=_req_float(pg_raw, "magnetosphere_strength", "planetary_globals"),
            radiative_eq_temp_K=_req_float(pg_raw, "radiative_eq_temp_K", "planetary_globals"),
            axial_tilt_deg=_req_float(pg_raw, "axial_tilt_deg", "planetary_globals"),
            rotation_hours=_req_float(pg_raw, "rotation_hours", "planetary_globals"),
            orbital_au=_req_float(pg_raw, "orbital_au", "planetary_globals"),
        )

        try:
            top_emergent = sanitize_and_freeze_emergent_params(
                ws.get("emergent_params", {}),
                max_depth=self.max_depth,
                max_bytes=self.max_bytes,
                prune_on_overflow=False,
            )
        except GuardrailViolationError as exc:
            raise SchemaContractQuarantineError(f"Invalid world emergent_params: {exc}") from exc

        biomes_raw = ws.get("biomes")
        if not isinstance(biomes_raw, list) or not biomes_raw:
            raise SchemaContractQuarantineError("world_state.json 'biomes' must be a non-empty list")

        biomes: list[Module1Biome] = []
        biome_ids: set[str] = set()
        for idx, b_raw in enumerate(biomes_raw):
            ctx = f"biomes[{idx}]"
            if not isinstance(b_raw, Mapping):
                raise SchemaContractQuarantineError(f"{ctx} must be an object")
            biome_id = _req_str(b_raw, "biome_id", ctx)
            if biome_id in biome_ids:
                raise SchemaContractQuarantineError(f"Duplicate biome_id in world_state.json: {biome_id}")
            biome_ids.add(biome_id)

            coords = _req_mapping(b_raw, "coordinates", ctx)
            mc = _req_mapping(b_raw, "microclimate", ctx)
            cd = _req_mapping(b_raw, "cycle_driver", ctx)
            tp = _req_mapping(b_raw, "terrain_physics", ctx)
            pre = _req_mapping(b_raw, "chemical_viability_precheck", ctx)

            pools_raw = b_raw.get("solvent_pools", [])
            if not isinstance(pools_raw, list):
                raise SchemaContractQuarantineError(f"{ctx}.solvent_pools must be a list")
            solvent_pools = tuple(
                SolventPool(
                    element_id=_req_str(sp, "element_id", f"{ctx}.solvent_pools[{sp_i}]"),
                    phase_window=str(sp.get("phase_window", "CONTINUOUS")),
                    raw_phase=str(sp.get("raw_phase", "LIQUID")),
                    state_primitive_id=str(sp.get("state_primitive_id", "")),
                    pool_abundance=_req_float(sp, "pool_abundance", f"{ctx}.solvent_pools[{sp_i}]"),
                    special_flags=tuple(str(f) for f in (sp.get("special_flags") or ())),
                    visual_baseline_ref=str(sp.get("visual_baseline_ref", "")),
                )
                for sp_i, sp in enumerate(pools_raw)
            )

            ex_pools_raw = b_raw.get("common_exotic_pools", [])
            if not isinstance(ex_pools_raw, list):
                raise SchemaContractQuarantineError(f"{ctx}.common_exotic_pools must be a list")
            common_exotic_pools = tuple(
                CommonExoticPool(
                    pool_id=_req_str(ep, "pool_id", f"{ctx}.common_exotic_pools[{ep_i}]"),
                    realm_level=_req_str(ep, "realm_level", f"{ctx}.common_exotic_pools[{ep_i}]").upper(),
                    energy_leak_flux=_req_float(ep, "energy_leak_flux", f"{ctx}.common_exotic_pools[{ep_i}]"),
                    trace_catalysts=tuple(str(t) for t in (ep.get("trace_catalysts") or ())),
                )
                for ep_i, ep in enumerate(ex_pools_raw)
            )

            try:
                b_emergent = sanitize_and_freeze_emergent_params(
                    b_raw.get("emergent_params", {}),
                    max_depth=self.max_depth,
                    max_bytes=self.max_bytes,
                    prune_on_overflow=False,
                )
            except GuardrailViolationError as exc:
                raise SchemaContractQuarantineError(f"Invalid emergent_params in {ctx}: {exc}") from exc

            biomes.append(
                Module1Biome(
                    biome_id=biome_id,
                    relief_archetype=_req_str(b_raw, "relief_archetype", ctx),
                    lat_deg=_req_float(coords, "lat_deg", f"{ctx}.coordinates"),
                    lon_deg=_req_float(coords, "lon_deg", f"{ctx}.coordinates"),
                    elevation_m=_req_float(coords, "elevation_m", f"{ctx}.coordinates"),
                    microclimate=BiomeMicroclimate(
                        local_pressure_atm=_req_float(mc, "local_pressure_atm", f"{ctx}.microclimate"),
                        day_length_hours=_req_float(mc, "day_length_hours", f"{ctx}.microclimate"),
                        night_length_hours=_req_float(mc, "night_length_hours", f"{ctx}.microclimate"),
                        temp_day_peak_K=_req_float(mc, "temp_day_peak_K", f"{ctx}.microclimate"),
                        temp_night_min_K=_req_float(mc, "temp_night_min_K", f"{ctx}.microclimate"),
                        temp_seasonal_swing_K=_req_float(mc, "temp_seasonal_swing_K", f"{ctx}.microclimate"),
                        mountain_shadow_factor=_req_float(mc, "mountain_shadow_factor", f"{ctx}.microclimate"),
                        uv_shielding_factor=_req_float(mc, "uv_shielding_factor", f"{ctx}.microclimate"),
                        cloud_condensation_index=_req_float(mc, "cloud_condensation_index", f"{ctx}.microclimate"),
                    ),
                    cycle_driver=CycleDriver(
                        dominant_mechanism=_req_str(cd, "dominant_mechanism", f"{ctx}.cycle_driver"),
                        tidal_amplitude=_req_float(cd, "tidal_amplitude", f"{ctx}.cycle_driver"),
                        thermal_swing_amplitude=_req_float(cd, "thermal_swing_amplitude", f"{ctx}.cycle_driver"),
                        geothermal_pulse=_req_float(cd, "geothermal_pulse", f"{ctx}.cycle_driver"),
                        em_pulse_flux=_req_float(cd, "em_pulse_flux", f"{ctx}.cycle_driver"),
                        cycle_frequency_hz_norm=_req_float(cd, "cycle_frequency_hz_norm", f"{ctx}.cycle_driver"),
                        energy_ceiling=_req_float(cd, "energy_ceiling", f"{ctx}.cycle_driver"),
                        stability_index=_req_float(cd, "stability_index", f"{ctx}.cycle_driver"),
                    ),
                    terrain_physics=TerrainPhysics(
                        erosion_rate=_req_float(tp, "erosion_rate", f"{ctx}.terrain_physics"),
                        wind_shear=_req_float(tp, "wind_shear", f"{ctx}.terrain_physics"),
                        dominant_surface_fluid_density=_req_float(
                            tp, "dominant_surface_fluid_density", f"{ctx}.terrain_physics"
                        ),
                        spire_formation_index=_req_float(tp, "spire_formation_index", f"{ctx}.terrain_physics"),
                    ),
                    solvent_pools=solvent_pools,
                    common_exotic_pools=common_exotic_pools,
                    chemical_viability_precheck=ChemicalViabilityPrecheck(
                        viable_backbone_count=_req_int(pre, "viable_backbone_count", f"{ctx}.precheck"),
                        top_backbone_hint=str(pre.get("top_backbone_hint", "")),
                    ),
                    emergent_params=b_emergent,
                )
            )

        # Cross-validate biomes_summary.csv
        summary_rows = _read_csv_checked(root / "biomes_summary.csv", REQUIRED_BIOMES_SUMMARY_COLS)
        for idx, row in enumerate(summary_rows):
            if row["world_id"] != world_id:
                raise SchemaContractQuarantineError(
                    f"biomes_summary.csv row {idx} world_id {row['world_id']!r} != {world_id!r}"
                )
            if row["biome_id"] not in biome_ids:
                raise SchemaContractQuarantineError(
                    f"biomes_summary.csv references unknown biome_id {row['biome_id']!r}"
                )
            for num_col in (
                "lat_deg",
                "lon_deg",
                "elevation_m",
                "local_pressure_atm",
                "temp_night_min_K",
                "temp_day_peak_K",
                "day_length_hours",
                "mountain_shadow_factor",
                "cycle_frequency_hz_norm",
                "energy_ceiling",
                "stability_index",
            ):
                _req_float(row, num_col, f"biomes_summary.csv[{idx}]")

        # Parse biome_adjacency.csv
        adj_rows = _read_csv_checked(root / "biome_adjacency.csv", REQUIRED_ADJACENCY_COLS)
        adjacency_edges: list[BiomeAdjacencyEdge] = []
        for idx, row in enumerate(adj_rows):
            ctx = f"biome_adjacency.csv[{idx}]"
            if row["world_id"] != world_id:
                raise SchemaContractQuarantineError(f"{ctx} world_id {row['world_id']!r} != {world_id!r}")
            from_id = _req_str(row, "from_biome_id", ctx)
            to_id = _req_str(row, "to_biome_id", ctx)
            if from_id not in biome_ids or to_id not in biome_ids:
                raise SchemaContractQuarantineError(f"{ctx} references unknown biome edge {from_id!r} -> {to_id!r}")
            adjacency_edges.append(
                BiomeAdjacencyEdge(
                    world_id=world_id,
                    from_biome_id=from_id,
                    to_biome_id=to_id,
                    elevation_delta_m=_req_float(row, "elevation_delta_m", ctx),
                    temp_delta_K=_req_float(row, "temp_delta_K", ctx),
                    pressure_delta_atm=_req_float(row, "pressure_delta_atm", ctx),
                    barrier_difficulty_norm=_req_float(row, "barrier_difficulty_norm", ctx),
                    migration_corridor_type=_req_str(row, "migration_corridor_type", ctx),
                )
            )

        # Parse unique_pockets.csv (empty rows permitted, invalid columns/types quarantined)
        pocket_rows = _read_csv_checked(root / "unique_pockets.csv", REQUIRED_UNIQUE_POCKETS_COLS)
        unique_pockets: list[UniquePocket] = []
        seen_pocket_ids: set[str] = set()
        for idx, row in enumerate(pocket_rows):
            ctx = f"unique_pockets.csv[{idx}]"
            if row["world_id"] != world_id:
                raise SchemaContractQuarantineError(f"{ctx} world_id {row['world_id']!r} != {world_id!r}")
            pocket_id = _req_str(row, "pocket_id", ctx)
            if pocket_id in seen_pocket_ids:
                raise SchemaContractQuarantineError(f"{ctx} duplicate pocket_id {pocket_id!r}")
            seen_pocket_ids.add(pocket_id)
            biome_id = _req_str(row, "biome_id", ctx)
            if biome_id not in biome_ids:
                raise SchemaContractQuarantineError(f"{ctx} references unknown biome_id {biome_id!r}")
            traces = tuple(t.strip() for t in row["trace_elements_pipe"].split("|") if t.strip())
            unique_pockets.append(
                UniquePocket(
                    world_id=world_id,
                    pocket_id=pocket_id,
                    biome_id=biome_id,
                    realm_level_hint=_req_str(row, "realm_level_hint", ctx).upper(),
                    local_temp_K=_req_float(row, "local_temp_K", ctx),
                    local_pressure_atm=_req_float(row, "local_pressure_atm", ctx),
                    em_flux=_req_float(row, "em_flux", ctx),
                    trace_elements=traces,
                    habitat_geometry_hint=row["habitat_geometry_hint"] or "ISOLATED_NICHE",
                    isolation_shield_score=_req_float(row, "isolation_shield_score", ctx),
                )
            )

        return Module1WorldBundle(
            schema_version=schema_version,
            world_id=world_id,
            seed=seed,
            world_viability=world_viability,
            module0_fallback_active=module0_fallback_active,
            planetary_globals=planetary_globals,
            biomes=tuple(biomes),
            adjacency_edges=tuple(adjacency_edges),
            unique_pockets=tuple(unique_pockets),
            emergent_params=top_emergent,
        )
