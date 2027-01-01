"""Independent, tamper-evident conservation and invariant audit for EV-02."""
from __future__ import annotations

from typing import Any
import hashlib
import json
import math

SOLAR_TO_EARTH_MASS = 332946.0
EARTH_PER_AU2_TO_G_CM2 = 0.0267


def _number(value: Any, field: str, *, minimum: float | None = None,
            maximum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be a JSON number, not {type(value).__name__}")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{field} must be finite")
    if minimum is not None and number < minimum:
        raise ValueError(f"{field} must be >= {minimum}")
    if maximum is not None and number > maximum:
        raise ValueError(f"{field} must be <= {maximum}")
    return number


def _integer(value: Any, field: str, *, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{field} must be an integer >= {minimum}")
    return value


def _boolean(value: Any, field: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{field} must be a boolean")
    return value


def _identifier(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value


def _close(actual: float, expected: float, tolerance: float, field: str) -> None:
    if not math.isclose(
        actual, expected, rel_tol=tolerance,
        abs_tol=max(1e-10, max(abs(actual), abs(expected)) * tolerance),
    ):
        raise ValueError(f"{field} does not match independently recomputed value: "
                         f"{actual} != {expected}")


def _annulus_weights(edges: list[float], exponent: float,
                     characteristic_radius: float) -> list[float]:
    weights = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        midpoint = math.sqrt(lo * hi)
        radial = (hi ** (2.0 - exponent) - lo ** (2.0 - exponent)) / (2.0 - exponent)
        weights.append(max(0.0, radial * math.exp(-midpoint / characteristic_radius)))
    total = sum(weights)
    if not math.isfinite(total) or total <= 0:
        raise ValueError("disk surface-density profile has no positive finite mass")
    return [weight / total for weight in weights]


def _verify_deterministic_replay(
    system: Any,
    trusted_generation_context: dict[str, Any],
) -> dict[str, Any]:
    """Regenerate from caller-held inputs, not fields copied from the system record."""
    if not isinstance(trusted_generation_context, dict):
        raise ValueError("trusted_generation_context must be an object")
    root_seed = trusted_generation_context.get("root_seed")
    system_index = trusted_generation_context.get("system_index")
    formation_settings = trusted_generation_context.get("formation_settings")
    if isinstance(root_seed, bool) or not isinstance(root_seed, int) or root_seed < 0:
        raise ValueError("trusted generation root_seed must be a non-negative integer")
    if isinstance(system_index, bool) or not isinstance(system_index, int) or system_index < 0:
        raise ValueError("trusted generation system_index must be a non-negative integer")
    if not isinstance(formation_settings, dict):
        raise ValueError("trusted generation formation_settings must be an object")
    try:
        settings_payload = json.dumps(
            formation_settings, sort_keys=True, separators=(",", ":"),
            allow_nan=False,
        )
        actual_payload = json.dumps(
            system.to_dict(), sort_keys=True, separators=(",", ":"),
            allow_nan=False,
        )
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError(f"system or trusted settings cannot be canonically serialized: {exc}") from exc
    settings_sha256 = hashlib.sha256(settings_payload.encode("utf-8")).hexdigest()

    # The replay generator is the source of the expected star, disk, formation
    # ledger, merger ancestry and final planet records. Do not derive its seed
    # or parameters from the record under audit.
    from .system_generation import generate_planetary_system

    expected = generate_planetary_system(
        root_seed=root_seed,
        system_index=system_index,
        settings=formation_settings,
    )
    expected_payload = json.dumps(
        expected.to_dict(), sort_keys=True, separators=(",", ":"),
        allow_nan=False,
    )
    if actual_payload != expected_payload:
        raise ValueError(
            "system record differs from deterministic regeneration using the caller-supplied "
            f"root seed, system index and formation settings (settings_sha256={settings_sha256})"
        )
    return {
        "status": "verified",
        "root_seed": root_seed,
        "system_index": system_index,
        "formation_settings_sha256": settings_sha256,
        "regenerated_system_id": expected.system_id,
        "canonical_system_sha256": hashlib.sha256(
            expected_payload.encode("utf-8")
        ).hexdigest(),
        "production_eligible": True,
    }


def audit_system(
    system: Any,
    *,
    relative_tolerance: float = 1e-9,
    trusted_generation_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Recompute internal ledgers and optionally verify a trusted deterministic replay.

    Internal conservation checks alone are not production provenance. A production
    caller must pass root_seed, system_index and formation_settings from outside the
    system record; the audit regenerates the full system and compares canonical bytes.
    """
    tolerance = _number(relative_tolerance, "relative_tolerance", minimum=0.0, maximum=0.01)
    system_id = _identifier(system.system_id, "system_id")
    _integer(system.seed, "system.seed")
    star = system.star
    disk = system.disk
    if not isinstance(star, dict) or not isinstance(disk, dict):
        raise ValueError("star and disk must be objects")

    stellar_mass = _number(star["mass_solar"], "star.mass_solar", minimum=1e-12)
    luminosity = _number(star["luminosity_solar"], "star.luminosity_solar", minimum=1e-12)
    _number(star["age_myr"], "star.age_myr", minimum=0.0)
    star_metallicity = _number(star["metallicity_dex"], "star.metallicity_dex", minimum=-5.0, maximum=5.0)
    disk_mass_solar = _number(disk["initial_mass_solar"], "disk.initial_mass_solar", minimum=1e-12)
    dust_to_gas = _number(disk["dust_to_gas_ratio"], "disk.dust_to_gas_ratio", minimum=1e-12, maximum=0.199999999)
    metallicity = _number(disk["metallicity_dex"], "disk.metallicity_dex", minimum=-5.0, maximum=5.0)
    _close(star_metallicity, metallicity, 0.0, "star/disk metallicity")
    characteristic_radius = _number(
        disk["characteristic_radius_au"], "disk.characteristic_radius_au", minimum=1e-12
    )
    inner = _number(disk["inner_edge_au"], "disk.inner_edge_au", minimum=1e-12)
    outer = _number(disk["outer_edge_au"], "disk.outer_edge_au", minimum=1e-12)
    exponent = _number(disk["surface_density_exponent"], "disk.surface_density_exponent", minimum=1e-12, maximum=1.999999999)
    resolution = _number(disk["radial_resolution_log"], "disk.radial_resolution_log", minimum=1e-12)
    snow_line = _number(disk["snow_line_au"], "disk.snow_line_au", minimum=1e-12)
    snow_enhancement = _number(
        disk["snow_line_solid_enhancement"], "disk.snow_line_solid_enhancement", minimum=1e-12
    )
    disk_lifetime = _number(disk["lifetime_myr"], "disk.lifetime_myr", minimum=1e-12)
    minimum_embryo = _number(
        disk["minimum_embryo_mass_earth"], "disk.minimum_embryo_mass_earth", minimum=1e-12
    )
    maximum_embryos = _integer(disk["max_embryos"], "disk.max_embryos", minimum=1)
    migration_log_sigma = _number(
        disk["migration_log_sigma"], "disk.migration_log_sigma", minimum=0.0
    )
    if maximum_embryos > 512:
        raise ValueError("disk.max_embryos exceeds the registered model limit")
    if outer <= inner:
        raise ValueError("disk outer edge must be greater than its inner edge")
    if not 0.0 < dust_to_gas < 0.2 or not 0.0 < exponent < 2.0:
        raise ValueError("disk dust ratio or surface-density exponent is outside its physical domain")

    derived_solid_mass = (
        disk_mass_solar * SOLAR_TO_EARTH_MASS * dust_to_gas * (10.0 ** metallicity)
    )
    recorded_solid_mass = _number(disk["solid_mass_earth"], "disk.solid_mass_earth", minimum=0.0)
    if derived_solid_mass <= 0:
        raise ValueError("derived disk solid inventory must be positive")
    _close(recorded_solid_mass, derived_solid_mass, tolerance, "disk solid inventory")
    _close(snow_line, 2.7 * math.sqrt(max(luminosity, 1e-8)),
           tolerance, "disk snow line")

    formation_resolution = _number(
        disk["formation_resolution_log"], "disk.formation_resolution_log", minimum=1e-12
    )
    inventory_step = _number(
        disk["inventory_quadrature_log_step"], "disk.inventory_quadrature_log_step", minimum=1e-12
    )
    if not math.isclose(inventory_step, 0.002, rel_tol=0.0, abs_tol=1e-15):
        raise ValueError("inventory quadrature step differs from the registered fixed value")
    log_span = math.log(outer / inner)
    expected_annuli = max(12, min(256, math.ceil(log_span / resolution)))
    expected_formation_bins = max(
        12, min(256, math.ceil(log_span / formation_resolution))
    )
    recorded_annuli = _integer(disk["annulus_count"], "disk.annulus_count", minimum=1)
    recorded_formation_bins = _integer(
        disk["formation_bin_count"], "disk.formation_bin_count", minimum=1
    )
    if recorded_annuli != expected_annuli:
        raise ValueError("disk annulus_count does not match radial geometry and radial_resolution_log")
    if recorded_formation_bins != expected_formation_bins:
        raise ValueError("disk formation_bin_count does not match formation_resolution_log")

    micro_count = max(4096, math.ceil(log_span / inventory_step))
    if micro_count > 20000:
        raise ValueError("disk radial domain exceeds the bounded inventory quadrature limit")
    micro_edges = [
        inner * math.exp(log_span * index / micro_count)
        for index in range(micro_count + 1)
    ]
    base_weights = _annulus_weights(micro_edges, exponent, characteristic_radius)
    enhanced_weights = [
        weight * (snow_enhancement if math.sqrt(lo * hi) >= snow_line else 1.0)
        for weight, lo, hi in zip(base_weights, micro_edges[:-1], micro_edges[1:])
    ]
    weight_total = sum(enhanced_weights)
    micro_weights = [weight / weight_total for weight in enhanced_weights]
    micro_masses = [derived_solid_mass * weight for weight in micro_weights]

    def _grid_boundaries(bin_count: int) -> list[int]:
        return [round(index * micro_count / bin_count) for index in range(bin_count + 1)]

    ledger_boundaries = _grid_boundaries(expected_annuli)
    formation_boundaries = _grid_boundaries(expected_formation_bins)
    edges = [micro_edges[index] for index in ledger_boundaries]
    formation_edges = [micro_edges[index] for index in formation_boundaries]

    micro_embryo_masses = [0.0] * micro_count
    micro_unaccreted_masses = [0.0] * micro_count
    micro_unresolved_masses = [0.0] * micro_count
    expected_embryos: list[dict[str, float | int]] = []
    expected_cap_first_unprocessed: int | None = None
    for formation_index, (atom_start, atom_stop) in enumerate(
        zip(formation_boundaries[:-1], formation_boundaries[1:])
    ):
        source_mass = sum(micro_masses[atom_start:atom_stop])
        lo, hi = formation_edges[formation_index:formation_index + 2]
        midpoint = math.sqrt(lo * hi)
        area_au2 = math.pi * (hi * hi - lo * lo)
        sigma_solid = source_mass / max(area_au2, 1e-12) * EARTH_PER_AU2_TO_G_CM2
        growth_time = (
            0.10 * (midpoint ** 1.5) / math.sqrt(stellar_mass)
            * math.sqrt(10.0 / max(sigma_solid, 1e-4))
        )
        efficiency = 1.0 - math.exp(-disk_lifetime / max(growth_time, 1e-6))
        embryo_mass = source_mass * efficiency
        if embryo_mass < minimum_embryo:
            for atom_index in range(atom_start, atom_stop):
                micro_unaccreted_masses[atom_index] = micro_masses[atom_index]
            continue
        expected_embryos.append({
            "formation_bin_index": formation_index,
            "source_mass": source_mass,
            "embryo_mass": embryo_mass,
            "unaccreted": source_mass - embryo_mass,
            "initial_orbit": midpoint,
            "growth_efficiency": efficiency,
        })
        for atom_index in range(atom_start, atom_stop):
            local_embryo = micro_masses[atom_index] * efficiency
            micro_embryo_masses[atom_index] = local_embryo
            micro_unaccreted_masses[atom_index] = micro_masses[atom_index] - local_embryo
        if len(expected_embryos) >= maximum_embryos and formation_index < expected_formation_bins - 1:
            expected_cap_first_unprocessed = formation_index + 1
            for remaining_start, remaining_stop in zip(
                formation_boundaries[expected_cap_first_unprocessed:-1],
                formation_boundaries[expected_cap_first_unprocessed + 1:],
            ):
                for atom_index in range(remaining_start, remaining_stop):
                    micro_unresolved_masses[atom_index] = micro_masses[atom_index]
            break

    expected_rows: list[dict[str, float | str]] = []
    expected_annulus_masses: list[float] = []
    for ledger_index, (atom_start, atom_stop) in enumerate(
        zip(ledger_boundaries[:-1], ledger_boundaries[1:])
    ):
        source_mass = sum(micro_masses[atom_start:atom_stop])
        embryo_mass = sum(micro_embryo_masses[atom_start:atom_stop])
        unaccreted_mass = sum(micro_unaccreted_masses[atom_start:atom_stop])
        unresolved_mass = sum(micro_unresolved_masses[atom_start:atom_stop])
        expected_annulus_masses.append(source_mass)
        if unresolved_mass > max(1e-12, source_mass * 1e-12):
            status = (
                "MIXED_WITH_RESOLUTION_CAP"
                if embryo_mass > 0.0 or unaccreted_mass > 0.0
                else "UNPROCESSED_AFTER_RESOLUTION_CAP"
            )
        elif embryo_mass > 0.0:
            status = "EMBRYO_GROWN"
        else:
            status = "BELOW_EMBRYO_THRESHOLD"
        expected_rows.append({
            "status": status,
            "embryo": embryo_mass,
            "unaccreted": unaccreted_mass,
            "unresolved": unresolved_mass,
            "source": source_mass,
            "midpoint": math.sqrt(edges[ledger_index] * edges[ledger_index + 1]),
        })

    events = list(system.formation_events)
    if any(not isinstance(event, dict) for event in events):
        raise ValueError("every formation event must be an object")
    event_ids = [_identifier(event.get("event_id"), "formation event_id") for event in events]
    if len(event_ids) != len(set(event_ids)):
        raise ValueError("formation event IDs must be unique")
    events_by_type: dict[str, list[dict[str, Any]]] = {}
    allowed_event_types = {
        "SOLID_MASS_BUDGET",
        "DISK_INITIAL_CONDITIONS",
        "LOCAL_ANNULUS_EMBRYO_GROWTH",
        "REDUCED_ORDER_DISK_MIGRATION",
        "EMBRYO_MERGER_SCREEN",
        "EMBRYO_RESOLUTION_CAP_REACHED",
        "ANNULUS_MASS_ACCOUNTING",
    }
    for event in events:
        event_type = _identifier(event.get("event_type"), "formation event_type")
        if event_type not in allowed_event_types:
            raise ValueError(f"unknown formation event type {event_type!r}")
        events_by_type.setdefault(event_type, []).append(event)

    budget_events = events_by_type.get("SOLID_MASS_BUDGET", [])
    if len(budget_events) != 1:
        raise ValueError("exactly one SOLID_MASS_BUDGET event is required")
    budget = budget_events[0]
    if budget["event_id"] != f"{system_id}_mass_budget":
        raise ValueError("SOLID_MASS_BUDGET event ID is not the canonical system budget ID")
    disk_events = events_by_type.get("DISK_INITIAL_CONDITIONS", [])
    if len(disk_events) != 1:
        raise ValueError("exactly one DISK_INITIAL_CONDITIONS event is required")
    disk_event = disk_events[0]
    if disk_event["event_id"] != f"{system_id}_disk_initial_conditions":
        raise ValueError("DISK_INITIAL_CONDITIONS event ID is not canonical")
    for field, actual in (
        ("stellar_mass_solar", stellar_mass),
        ("disk_mass_solar", disk_mass_solar),
        ("disk_solid_mass_earth", derived_solid_mass),
        ("characteristic_radius_au", characteristic_radius),
        ("snow_line_au", snow_line),
        ("snow_line_solid_enhancement", snow_enhancement),
        ("inner_edge_au", inner),
        ("outer_edge_au", outer),
        ("surface_density_exponent", exponent),
        ("radial_resolution_log", resolution),
        ("formation_resolution_log", formation_resolution),
        ("inventory_quadrature_log_step", inventory_step),
        ("formation_bin_count", float(expected_formation_bins)),
        ("migration_log_sigma", migration_log_sigma),
        ("minimum_embryo_mass_earth", minimum_embryo),
        ("max_embryos", float(maximum_embryos)),
        ("migration_log_sigma", migration_log_sigma),
        ("disk_lifetime_myr", disk_lifetime),
    ):
        _close(_number(disk_event[field], f"DISK_INITIAL_CONDITIONS.{field}"),
               actual, tolerance, f"DISK_INITIAL_CONDITIONS.{field}")

    if _integer(disk_event["formation_bin_count"], "DISK_INITIAL_CONDITIONS.formation_bin_count", minimum=1) != expected_formation_bins:
        raise ValueError("disk initial-conditions event formation bin count is inconsistent")
    expected_budget_annuli = _integer(budget["annulus_count"], "budget.annulus_count", minimum=1)
    ledger_count = _integer(budget["ledger_annulus_count"], "budget.ledger_annulus_count", minimum=0)
    if expected_budget_annuli != expected_annuli or ledger_count != expected_annuli:
        raise ValueError("budget annulus count disagrees with independently reconstructed disk geometry")
    ledger = events_by_type.get("ANNULUS_MASS_ACCOUNTING", [])
    if len(ledger) != expected_annuli:
        raise ValueError("per-annulus mass ledger is incomplete")
    indices = [_integer(row["annulus_index"], "annulus_index") for row in ledger]
    if sorted(indices) != list(range(expected_annuli)) or len(set(indices)) != len(indices):
        raise ValueError("per-annulus mass ledger indices are missing or duplicated")
    rows_by_index = {row["annulus_index"]: row for row in ledger}

    embryo_total = 0.0
    unaccreted_total = 0.0
    unresolved_total = 0.0
    ledger_input = 0.0
    grown_indices: set[int] = {
        int(row["formation_bin_index"]) for row in expected_embryos
    }
    unprocessed_indices: list[int] = []
    for index in range(expected_annuli):
        row = rows_by_index[index]
        if row.get("event_id") != f"{system_id}_annulus_ledger_{index:03d}":
            raise ValueError(f"annulus {index} event ID is not canonical")
        source = _number(row["annulus_solid_mass_earth"], f"annulus[{index}].source", minimum=0.0)
        embryo = _number(row["embryo_mass_earth"], f"annulus[{index}].embryo_mass", minimum=0.0)
        leftover = _number(row["unaccreted_local_solids_earth"], f"annulus[{index}].unaccreted", minimum=0.0)
        unresolved = _number(
            row["unprocessed_or_unresolved_solids_earth"],
            f"annulus[{index}].unresolved", minimum=0.0,
        )
        midpoint = _number(row["annulus_midpoint_au"], f"annulus[{index}].midpoint", minimum=1e-12)
        _close(source, float(expected_rows[index]["source"]), tolerance, f"annulus[{index}] source mass")
        _close(midpoint, float(expected_rows[index]["midpoint"]),
               tolerance, f"annulus[{index}] midpoint")
        _close(source, embryo + leftover + unresolved, tolerance, f"annulus[{index}] mass ledger")
        status = _identifier(row["accounting_status"], f"annulus[{index}].accounting_status")
        expected_row = expected_rows[index]
        if status != expected_row["status"]:
            raise ValueError(f"annulus {index} accounting status disagrees with independently recomputed growth and cap")
        _close(embryo, float(expected_row["embryo"]), tolerance, f"annulus[{index}] independently recomputed embryo mass")
        _close(leftover, float(expected_row["unaccreted"]), tolerance, f"annulus[{index}] independently recomputed unaccreted mass")
        _close(unresolved, float(expected_row["unresolved"]), tolerance, f"annulus[{index}] independently recomputed unresolved mass")
        if status == "EMBRYO_GROWN":
            if embryo <= 0 or unresolved > max(1e-10, source * tolerance):
                raise ValueError(f"annulus {index} has invalid EMBRYO_GROWN accounting")
        elif status == "MIXED_WITH_RESOLUTION_CAP":
            if (embryo <= 0 and leftover <= 0) or unresolved <= 0:
                raise ValueError(f"annulus {index} has invalid mixed cap accounting")
            unprocessed_indices.append(index)
        elif status == "BELOW_EMBRYO_THRESHOLD":
            if embryo != 0.0 or unresolved != 0.0:
                raise ValueError(f"annulus {index} has invalid BELOW_EMBRYO_THRESHOLD accounting")
            _close(leftover, source, tolerance, f"annulus[{index}] below-threshold remainder")
        elif status == "UNPROCESSED_AFTER_RESOLUTION_CAP":
            if embryo != 0.0 or leftover != 0.0 or unresolved <= 0.0:
                raise ValueError(f"annulus {index} has invalid unprocessed-cap accounting")
            unprocessed_indices.append(index)
        else:
            raise ValueError(f"annulus {index} has unknown accounting_status {status!r}")
        ledger_input += source
        embryo_total += embryo
        unaccreted_total += leftover
        unresolved_total += unresolved

    _close(ledger_input, derived_solid_mass, tolerance, "disk-to-annulus total")
    _close(_number(budget["initial_solid_mass_earth"], "budget.initial_solid_mass_earth", minimum=0.0),
           derived_solid_mass, tolerance, "budget initial solid mass")
    _close(_number(budget["annulus_input_mass_earth"], "budget.annulus_input_mass_earth", minimum=0.0),
           ledger_input, tolerance, "budget annulus input")
    _close(_number(budget["annulus_ledger_residual_earth"], "budget.annulus_ledger_residual_earth"),
           derived_solid_mass - ledger_input, tolerance, "budget annulus ledger residual")
    for key, actual in (
        ("embryo_mass_before_mergers_earth", embryo_total),
        ("unaccreted_local_solids_earth", unaccreted_total),
        ("unprocessed_or_unresolved_solids_earth", unresolved_total),
    ):
        _close(_number(budget[key], f"budget.{key}", minimum=0.0), actual, tolerance, f"budget {key}")

    cap_events = events_by_type.get("EMBRYO_RESOLUTION_CAP_REACHED", [])
    cap_flag = _boolean(budget["resolution_cap_reached"], "budget.resolution_cap_reached")
    expected_cap_flag = expected_cap_first_unprocessed is not None
    if cap_flag != expected_cap_flag:
        raise ValueError("resolution-cap flag disagrees with independently recomputed embryo-resolution limit")
    if len(cap_events) != (1 if cap_flag else 0):
        raise ValueError("resolution-cap budget flag and cap event disagree")
    if cap_flag:
        cap = cap_events[0]
        if cap.get("event_id") != f"{system_id}_resolution_cap":
            raise ValueError("resolution-cap event ID is not canonical")
        if cap.get("note") != "Numerical formation-bin cap; remaining disk inventory is recorded as unresolved.":
            raise ValueError("resolution-cap event note does not match the registered explanation")
        first_unprocessed = _integer(
            cap["first_unprocessed_formation_bin_index"],
            "cap.first_unprocessed_formation_bin_index",
        )
        maximum = _integer(cap["max_embryos"], "cap.max_embryos", minimum=1)
        if maximum != maximum_embryos or first_unprocessed != expected_cap_first_unprocessed:
            raise ValueError("resolution-cap event disagrees with the independently recomputed cap boundary")
        if not unprocessed_indices:
            raise ValueError("resolution-cap event has no unresolved ledger inventory")
        if len(grown_indices) != maximum or any(index >= first_unprocessed for index in grown_indices):
            raise ValueError("resolution-cap embryo count does not match formation-bin growth records")
    elif unprocessed_indices:
        raise ValueError("unprocessed annulus rows exist without a resolution-cap event")

    embryo_events = events_by_type.get("LOCAL_ANNULUS_EMBRYO_GROWTH", [])
    if len(embryo_events) != len(expected_embryos):
        raise ValueError("embryo growth events do not correspond one-to-one with grown formation bins")
    embryos: dict[str, dict[str, float]] = {}
    embryo_by_formation_bin: dict[int, str] = {}
    expected_embryos_by_bin = {
        int(item["formation_bin_index"]): item for item in expected_embryos
    }
    for event in embryo_events:
        embryo_id = _identifier(event.get("embryo_id"), "embryo_id")
        if embryo_id in embryos:
            raise ValueError(f"duplicate embryo ID {embryo_id!r}")
        index = _integer(event["formation_bin_index"], "embryo.formation_bin_index")
        if index not in expected_embryos_by_bin or index in embryo_by_formation_bin:
            raise ValueError("embryo event has a missing or duplicate formation-bin assignment")
        expected = expected_embryos_by_bin[index]
        if embryo_id != f"{system_id}_embryo_{len(embryos) + 1:03d}":
            raise ValueError("embryo ID does not match deterministic formation-bin order")
        if event.get("event_id") != f"{embryo_id}_growth":
            raise ValueError(f"embryo {embryo_id} event ID is not canonical")
        for field, key in (
            ("formation_bin_source_mass_earth", "source_mass"),
            ("embryo_mass_earth", "embryo_mass"),
            ("unaccreted_local_solids_earth", "unaccreted"),
            ("initial_orbit_au", "initial_orbit"),
            ("growth_efficiency", "growth_efficiency"),
        ):
            _close(_number(event[field], f"embryo.{field}", minimum=0.0),
                   float(expected[key]), tolerance, f"embryo {embryo_id} {field}")
        embryos[embryo_id] = {
            "mass": float(expected["embryo_mass"]),
            "initial_orbit": float(expected["initial_orbit"]),
        }
        embryo_by_formation_bin[index] = embryo_id

    migrations = events_by_type.get("REDUCED_ORDER_DISK_MIGRATION", [])
    if len(migrations) != len(embryos):
        raise ValueError("each embryo must have exactly one migration record")
    active_clusters: dict[str, dict[str, Any]] = {}
    migrated_ids: set[str] = set()
    for event in migrations:
        embryo_id = _identifier(event.get("embryo_id"), "migration.embryo_id")
        if embryo_id not in embryos or embryo_id in migrated_ids:
            raise ValueError("migration record references a missing or duplicated embryo")
        embryo_rank = int(embryo_id.rsplit("_embryo_", 1)[1])
        if event.get("event_id") != f"{system_id}_migration_{embryo_rank:03d}":
            raise ValueError(f"migration {embryo_id} event ID is not canonical")
        cluster_id = _identifier(event["cluster_id"], "migration.cluster_id")
        if cluster_id != embryo_id:
            raise ValueError("migration cluster ID must equal its source embryo ID")
        initial_orbit = _number(event["initial_orbit_au"], "migration.initial_orbit_au", minimum=1e-12)
        final_orbit = _number(event["final_orbit_au"], "migration.final_orbit_au", minimum=1e-12)
        orbital_factor = _number(event["orbital_factor"], "migration.orbital_factor", minimum=1e-12)
        _close(orbital_factor, final_orbit / initial_orbit, tolerance,
               f"migration {embryo_id} orbital factor")
        model_sigma = _number(event["model_sigma"], "migration.model_sigma", minimum=0.0)
        expected_model_sigma = migration_log_sigma * math.sqrt(max(0.1, disk_lifetime / 3.0))
        _close(model_sigma, expected_model_sigma, tolerance,
               f"migration {embryo_id} model sigma")
        _close(initial_orbit, embryos[embryo_id]["initial_orbit"], tolerance,
               f"migration {embryo_id} initial orbit")
        if not inner <= final_orbit <= outer:
            raise ValueError(f"migration {embryo_id} ends outside disk radial bounds")
        active_clusters[embryo_id] = {
            "mass": embryos[embryo_id]["mass"],
            "orbit": final_orbit,
            "embryo_ids": (embryo_id,),
        }
        migrated_ids.add(embryo_id)

    mergers = events_by_type.get("EMBRYO_MERGER_SCREEN", [])
    all_cluster_ids = set(active_clusters)
    for merger_index, event in enumerate(mergers, 1):
        if event.get("event_id") != f"{system_id}_merger_{merger_index:03d}":
            raise ValueError("merger event ID is not canonical and sequential")
        parents = event.get("parent_cluster_ids")
        if not isinstance(parents, list) or len(parents) != 2 or parents[0] == parents[1]:
            raise ValueError("merger must identify exactly two distinct parent clusters")
        parent_ids = [_identifier(value, "merger parent cluster ID") for value in parents]
        if any(parent_id not in active_clusters for parent_id in parent_ids):
            raise ValueError("merger consumes a missing or already-consumed parent cluster")
        left, right = (active_clusters[parent_id] for parent_id in parent_ids)
        input_orbits = event.get("input_orbits_au")
        if not isinstance(input_orbits, list) or len(input_orbits) != 2:
            raise ValueError("merger input_orbits_au must contain its two parent orbits")
        _close(_number(input_orbits[0], "merger.input_orbits_au[0]", minimum=1e-12),
               left["orbit"], tolerance, "merger first parent orbit")
        _close(_number(input_orbits[1], "merger.input_orbits_au[1]", minimum=1e-12),
               right["orbit"], tolerance, "merger second parent orbit")
        if left["orbit"] > right["orbit"]:
            raise ValueError("merger parents are not in increasing orbital order")
        combined_mass = left["mass"] + right["mass"]
        combined_orbit = (
            left["orbit"] * left["mass"] + right["orbit"] * right["mass"]
        ) / combined_mass
        mutual_hill = (
            combined_mass / (3.0 * stellar_mass * SOLAR_TO_EARTH_MASS)
        ) ** (1.0 / 3.0) * (left["orbit"] + right["orbit"]) / 2.0
        if right["orbit"] - left["orbit"] >= 8.0 * mutual_hill:
            raise ValueError("merger event combines parents outside the 8-mutual-Hill screening distance")
        child_id = _identifier(event.get("output_cluster_id"), "merger.output_cluster_id")
        if child_id != f"{system_id}_cluster_{merger_index:03d}":
            raise ValueError("merger child cluster ID is not canonical and sequential")
        if child_id in all_cluster_ids:
            raise ValueError("merger output cluster ID is not unique")
        _close(_number(event["combined_mass_earth"], "merger.combined_mass_earth", minimum=0.0),
               combined_mass, tolerance, f"merger {child_id} combined mass")
        _close(_number(event["output_orbit_au"], "merger.output_orbit_au", minimum=1e-12),
               combined_orbit, tolerance, f"merger {child_id} output orbit")
        del active_clusters[parent_ids[0]]
        del active_clusters[parent_ids[1]]
        active_clusters[child_id] = {
            "mass": combined_mass,
            "orbit": combined_orbit,
            "embryo_ids": tuple(sorted(left["embryo_ids"] + right["embryo_ids"])),
        }
        all_cluster_ids.add(child_id)

    planets = list(system.planets)
    planet_ids = [_identifier(planet.planet_id, "planet_id") for planet in planets]
    if len(planet_ids) != len(set(planet_ids)):
        raise ValueError("planet IDs must be unique")
    disk_planet_count = _integer(disk["surviving_planet_count"], "disk.surviving_planet_count")
    disk_embryo_count = _integer(disk["embryo_count"], "disk.embryo_count")
    _close(float(disk_planet_count), float(len(planets)), tolerance, "disk surviving planet count")
    _close(float(disk_embryo_count), float(len(embryos)), tolerance, "disk embryo count")
    _close(_number(disk_event["embryo_count"], "DISK_INITIAL_CONDITIONS.embryo_count", minimum=0.0),
           float(len(embryos)), tolerance, "disk-event embryo count")
    _close(_number(disk_event["surviving_planet_count"], "DISK_INITIAL_CONDITIONS.surviving_planet_count", minimum=0.0),
           float(len(planets)), tolerance, "disk-event planet count")

    seen_clusters: set[str] = set()
    planet_mass = 0.0
    orbits: list[float] = []
    planet_masses: list[float] = []
    for planet_index, planet in enumerate(planets, 1):
        if planet.planet_id != f"{system_id}_planet_{planet_index:02d}":
            raise ValueError("planet ID does not match deterministic ordered system identity")
        mass = _number(planet.mass_earth, f"planet {planet.planet_id}.mass_earth", minimum=1e-12)
        radius = _number(planet.radius_earth, f"planet {planet.planet_id}.radius_earth", minimum=0.05, maximum=100.0)
        radius_exponent = _number(
            planet.radius_mass_exponent,
            f"planet {planet.planet_id}.radius_mass_exponent",
            minimum=0.27, maximum=0.30,
        )
        if radius_exponent not in (0.27, 0.30):
            raise ValueError(f"planet {planet.planet_id} has an unsupported radius-mass exponent")
        _close(radius, max(0.05, mass ** radius_exponent), tolerance,
               f"planet {planet.planet_id} radius proxy")
        orbit = _number(planet.orbital_au, f"planet {planet.planet_id}.orbital_au", minimum=1e-12)
        pressure = _number(planet.atm_pressure_atm, f"planet {planet.planet_id}.atm_pressure_atm", minimum=1e-6, maximum=1000.0)
        pressure_factor = _number(
            planet.atmosphere_pressure_factor,
            f"planet {planet.planet_id}.atmosphere_pressure_factor",
            minimum=1e-12,
        )
        expected_pressure = max(
            1e-6,
            min(
                1000.0,
                pressure_factor * (mass ** 0.25)
                / max(0.5, math.sqrt(luminosity) * orbit ** 0.25),
            ),
        )
        _close(pressure, expected_pressure, tolerance,
               f"planet {planet.planet_id} atmospheric-pressure proxy")
        heat = _number(planet.core_heat_index, f"planet {planet.planet_id}.core_heat_index", minimum=0.05, maximum=2.0)
        heat_component = _number(
            planet.core_heat_random_component,
            f"planet {planet.planet_id}.core_heat_random_component",
            minimum=1e-12,
        )
        expected_heat = max(
            0.05,
            min(2.0, 0.25 + 0.30 * math.log1p(mass) + heat_component),
        )
        _close(heat, expected_heat, tolerance,
               f"planet {planet.planet_id} core-heat proxy")
        fraction = _number(planet.formation_mass_fraction, f"planet {planet.planet_id}.formation_mass_fraction", minimum=0.0, maximum=1.0)
        _close(fraction, min(1.0, mass / derived_solid_mass), tolerance,
               f"planet {planet.planet_id} formation mass fraction")
        if not inner <= orbit <= outer:
            raise ValueError(f"planet {planet.planet_id} orbit lies outside disk radial bounds")
        if not isinstance(planet.formation_stage, str) or planet.formation_stage != "POST_DISK_GROWTH_AND_HILL_MERGER_SCREEN":
            raise ValueError(f"planet {planet.planet_id} has an unknown formation stage")
        cluster_id = _identifier(getattr(planet, "formation_cluster_id", None),
                                 f"planet {planet.planet_id}.formation_cluster_id")
        if cluster_id in seen_clusters or cluster_id not in active_clusters:
            raise ValueError("planet formation cluster is missing, duplicated or already consumed")
        cluster = active_clusters[cluster_id]
        _close(mass, cluster["mass"], tolerance, f"planet {planet.planet_id} ancestry mass")
        _close(orbit, cluster["orbit"], tolerance, f"planet {planet.planet_id} ancestry orbit")
        seen_clusters.add(cluster_id)
        planet_mass += mass
        orbits.append(orbit)
        planet_masses.append(mass)

    if len(seen_clusters) != len(active_clusters):
        raise ValueError("one or more terminal embryo clusters were not consumed by a final planet")
    consumed_embryos = [
        embryo_id
        for cluster_id in seen_clusters
        for embryo_id in active_clusters[cluster_id]["embryo_ids"]
    ]
    if len(consumed_embryos) != len(set(consumed_embryos)) or set(consumed_embryos) != set(embryos):
        raise ValueError("every embryo must be consumed exactly once by the final planet ancestry graph")
    if len(migrated_ids) != len(embryos):
        raise ValueError("one or more embryos have no migration record")

    if any(right <= left for left, right in zip(orbits, orbits[1:])):
        raise ValueError("planet orbital ordering must be strictly increasing with unique orbits")
    for index in range(1, len(planets)):
        left_orbit, right_orbit = orbits[index - 1], orbits[index]
        left_mass, right_mass = planet_masses[index - 1], planet_masses[index]
        mutual_hill = (
            (left_mass + right_mass) / (3.0 * stellar_mass * SOLAR_TO_EARTH_MASS)
        ) ** (1.0 / 3.0) * (left_orbit + right_orbit) / 2.0
        if right_orbit - left_orbit < 8.0 * mutual_hill * (1.0 - tolerance):
            raise ValueError("post-merger adjacent planets violate the 8-mutual-Hill spacing invariant")

    _close(_number(budget["surviving_planet_mass_earth"], "budget.surviving_planet_mass_earth", minimum=0.0),
           planet_mass, tolerance, "budget surviving-planet mass")
    recorded_merger_residual = _number(
        budget["merger_mass_residual_earth"], "budget.merger_mass_residual_earth"
    )
    merger_residual = embryo_total - planet_mass
    _close(recorded_merger_residual, merger_residual, tolerance, "budget merger residual")
    _close(merger_residual, 0.0, tolerance, "embryo-to-planet mass conservation")

    expected_complete = (
        not cap_flag
        and not unprocessed_indices
        and unresolved_total <= max(1e-10, derived_solid_mass * tolerance)
        and len(consumed_embryos) == len(embryos)
    )
    accounting_complete = _boolean(budget["mass_accounting_complete"], "budget.mass_accounting_complete")
    if accounting_complete != expected_complete:
        raise ValueError("budget mass_accounting_complete disagrees with recomputed cap and ledger state")
    model = _identifier(system.model, "system.model")
    if model != "reduced_order_disk_growth_v2":
        raise ValueError(f"unsupported formation model {model!r}")
    replay = (
        _verify_deterministic_replay(system, trusted_generation_context)
        if trusted_generation_context is not None
        else {
            "status": "not_verified",
            "reason": "caller-supplied trusted generation inputs were not provided",
            "production_eligible": False,
        }
    )
    replay_verified = bool(replay["production_eligible"])
    production_eligible = bool(expected_complete and replay_verified)
    status = (
        "incomplete" if not expected_complete
        else "passed" if production_eligible
        else "unverified"
    )
    limitations = []
    if not expected_complete:
        limitations.append(
            "Resolution cap or unresolved annulus inventory prevents a production-complete audit."
        )
    if not replay_verified:
        limitations.append(
            "Internal consistency was checked, but deterministic regeneration from trusted external inputs was not verified."
        )
    return {
        "system_id": system_id,
        "status": status,
        "passed": production_eligible,
        "deterministic_replay": replay,
        "production_eligible": production_eligible,
        "disk_solid_mass_earth": derived_solid_mass,
        "annulus_input_mass_earth": ledger_input,
        "surviving_planet_mass_earth": planet_mass,
        "embryo_mass_before_mergers_earth": embryo_total,
        "unaccreted_local_solids_earth": unaccreted_total,
        "unprocessed_or_unresolved_solids_earth": unresolved_total,
        "disk_to_annulus_mass_residual_earth": derived_solid_mass - ledger_input,
        "solid_mass_budget_residual_earth": derived_solid_mass - ledger_input,
        "merger_mass_residual_earth": merger_residual,
        "surviving_to_initial_solid_fraction": planet_mass / derived_solid_mass,
        "orbit_ordered": True,
        "positive_mass_radius_orbits": True,
        "annulus_ledger_complete": len(ledger) == expected_annuli,
        "embryo_mass_ledger_complete": expected_complete,
        "resolution_cap_reported": cap_flag,
        "limitations": limitations,
    }
