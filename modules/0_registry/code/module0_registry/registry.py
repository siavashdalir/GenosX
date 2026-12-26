"""Strict immutable Module 0 master registry with atomic snapshot replacement."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path

from .loader_0a import Module0Registry0A
from .loader_0b import Module0Registry0B
from .loader_0c import Module0Registry0C
from .loader_0d import Module0Registry0D
from .loader_0e import Module0Registry0E
from .loader_0f import Module0Registry0F
from .models_0a import RegistrySnapshot0A
from .models_0b import RegistrySnapshot0B
from .models_0c import RegistrySnapshot0C
from .models_0d import RegistrySnapshot0D
from .models_0e import RegistrySnapshot0E
from .models_0f import RegistrySnapshot0F
from .validators import RegistryLoadError


@dataclass(frozen=True, slots=True)
class Module0Snapshot:
    s0a: RegistrySnapshot0A
    s0b: RegistrySnapshot0B
    s0c: RegistrySnapshot0C
    s0d: RegistrySnapshot0D
    s0e: RegistrySnapshot0E
    s0f: RegistrySnapshot0F
    cross_ref_warnings: tuple[str, ...] = ()
    state: str = "ready_immutable"

    @property
    def any_fallback(self) -> bool:
        return any(
            (
                self.s0a.is_fallback,
                self.s0b.is_fallback,
                self.s0c.is_fallback,
                self.s0d.is_fallback,
                self.s0e.is_fallback,
                self.s0f.is_fallback,
            )
        )


class Module0Registry:
    """Load, cross-validate, and atomically publish the immutable 0A–0F snapshot."""

    def __init__(self, data_root: str | Path) -> None:
        self._data_root = Path(data_root)
        self._swap_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._state = "uninitialized"
        self._snapshot: Module0Snapshot | None = None

    @property
    def state(self) -> str:
        with self._state_lock:
            return self._state

    def _set_state(self, value: str) -> None:
        with self._state_lock:
            self._state = value

    @property
    def snapshot(self) -> Module0Snapshot:
        # A single reference read is an atomic snapshot read; writers publish only
        # after every sub-registry and cross-reference check has succeeded.
        snap = self._snapshot
        if snap is None:
            raise RuntimeError("Module0Registry has not been loaded yet")
        return snap

    def load(self, strict: bool = True) -> Module0Snapshot:
        """Load all live data. Missing/corrupt files hard-fail in both modes.

        ``strict=False`` only allows quarantined records and cross-reference
        warnings; it never synthesizes replacement data. A failed load/reload
        leaves the previous good snapshot published.
        """
        try:
            self._set_state("parsing_sources")
            s0a = Module0Registry0A(self._data_root / "0a").load(strict=strict)
            s0b = Module0Registry0B(self._data_root / "0b").load(strict=strict)
            s0d = Module0Registry0D(self._data_root / "0d").load(strict=strict)

            self._set_state("validating_integrity")
            s0c = Module0Registry0C(
                self._data_root / "0c",
                valid_0b_state_ids=set(s0b.states),
            ).load(strict=strict)
            s0e = Module0Registry0E(
                self._data_root / "0e",
                valid_0d_stats=set(s0d.stats),
                valid_0d_purity_axes=set(s0d.purity_axes),
            ).load(strict=strict)
            s0f = Module0Registry0F(
                self._data_root / "0f",
                valid_0a_polymer_ids=set(s0a.polymers),
                valid_0e_hero_ids=set(s0e.hero_archetypes),
            ).load(strict=strict)

            problems = cross_reference_problems(
                s0a, s0c, s0d, s0e, s0b=s0b, s0f=s0f
            )
            if strict and problems:
                raise ValueError("Cross-reference validation failed: " + "; ".join(problems))

            warnings = list(problems)
            warnings.extend(
                f"{entry.source}:{entry.record_id}: {entry.reason}"
                for entry in s0a.quarantine_log
            )
            for label, sub_snapshot in (
                ("0B", s0b), ("0C", s0c), ("0D", s0d),
                ("0E", s0e), ("0F", s0f),
            ):
                warnings.extend(f"{label}: {reason}" for reason in sub_snapshot.quarantine_reasons)

            fallback = any(
                snapshot.is_fallback for snapshot in (s0a, s0b, s0c, s0d, s0e, s0f)
            )
            live = not warnings and not fallback
            staged = Module0Snapshot(
                s0a=s0a,
                s0b=s0b,
                s0c=s0c,
                s0d=s0d,
                s0e=s0e,
                s0f=s0f,
                cross_ref_warnings=tuple(warnings),
                state="ready_immutable" if live else "quarantined_data",
            )
            if strict and not live:
                raise ValueError(
                    f"Strict Module 0 load did not produce a live snapshot: "
                    f"fallback={fallback}, warnings={warnings}"
                )

            with self._swap_lock:
                self._snapshot = staged
            self._set_state(staged.state)
            return staged

        except RegistryLoadError:
            self._set_state("load_failed")
            raise
        except Exception as exc:
            self._set_state("load_failed")
            raise RegistryLoadError(
                f"Module 0 load failed from '{self._data_root}': {exc}"
            ) from exc

    def reload(self, strict: bool = True) -> Module0Snapshot:
        """Stage a new snapshot and swap it atomically after validation."""
        return self.load(strict=strict)

    @classmethod
    def require_live_snapshot(cls, data_dir: str | Path) -> Module0Snapshot:
        """Return only a warning-free, immutable snapshot built from live files."""
        registry = cls(data_dir)
        snapshot = registry.load(strict=True)
        if (
            registry.state != "ready_immutable"
            or snapshot.state != "ready_immutable"
            or snapshot.any_fallback
            or snapshot.cross_ref_warnings
        ):
            raise RegistryLoadError(
                "Module 0 snapshot is not live: expected state='ready_immutable', "
                "any_fallback=False, and zero cross-reference warnings"
            )
        return snapshot


def cross_reference_problems(
    s0a: RegistrySnapshot0A,
    s0c: RegistrySnapshot0C,
    s0d: RegistrySnapshot0D,
    s0e: RegistrySnapshot0E,
    s0b: RegistrySnapshot0B | None = None,
    s0f: RegistrySnapshot0F | None = None,
) -> list[str]:
    """Validate cross-registry references and mandatory baseline inventory sizes.

    Optional ``s0b``/``s0f`` preserve the earlier four-argument helper call shape.
    The master registry always supplies all six snapshots, so strict live loads
    reject silently truncated tables even when the removed row has no foreign key.
    """
    problems: list[str] = []

    def expect_count(label: str, actual: int, expected: int) -> None:
        if actual != expected:
            problems.append(f"inventory {label}: expected {expected}, found {actual}")

    # Baseline inventories explicitly documented by the v1/v2.5 contract and
    # retained by the v3.0 handoff.
    expect_count("0A elements", len(s0a.elements), 26)
    expect_count("0A polymers", len(s0a.polymers), 12)
    if s0b is not None:
        expect_count("0B state primitives", len(s0b.states), 11)
        if s0b.timescale is None:
            problems.append("inventory 0B geologic timescale is missing")
        else:
            if not 3 <= len(s0b.timescale.canonical_eon_archetypes) <= 4:
                problems.append(
                    "inventory 0B canonical Eon archetypes: expected 3..4, "
                    f"found {len(s0b.timescale.canonical_eon_archetypes)}"
                )
        expect_count("0B perturbations", len(s0b.perturbations), 8)

    expect_count("0C physical primitives", len(s0c.physical_primitives), 14)
    expect_count("0C exotic primitives", len(s0c.exotic_primitives), 11)
    expect_count("0C backlash families", len(s0c.backlash_families), 10)

    expect_count("0D stats", len(s0d.stats), 19)
    expect_count("0D macro traits", len(s0d.macro_traits), 5)
    expect_count("0D vulnerability axes", len(s0d.vulnerability_axes), 6)
    expect_count("0D purity axes", len(s0d.purity_axes), 5)
    expect_count("0D ecological rules", len(s0d.ecological_rules), 6)
    expect_count("0D capture templates", len(s0d.minigame_templates), 18)
    expect_count("0D passive survival domains", len(s0d.passive_domains), 16)
    if s0d.progression is None:
        problems.append("inventory 0D evolutionary progression rules are missing")
    else:
        expect_count("0D ability layers", len(s0d.progression.ability_layers), 6)
        expect_count("0D companion levels", len(s0d.progression.companion_levels), 6)
        expect_count("0D flora strata", len(s0d.progression.flora_strata), 6)

    expect_count("0E universal functional nodes", len(s0e.universal_functional_nodes), 6)
    expect_count("0E hero archetypes", len(s0e.hero_archetypes), 5)
    expect_count("0E anatomy bias profiles", len(s0e.bias_profiles), 3)
    if s0e.human_host_archetype is None:
        problems.append("inventory 0E human_host_archetype is missing")

    if s0f is not None:
        expect_count("0F tailoring materials", len(s0f.materials), 6)
        expect_count("0F tailoring components", len(s0f.components), 9)
        expect_count("0F fur grooming profiles", len(s0f.fur_grooming_profiles), 2)

    stats = set(s0d.stats)
    domains = set(s0d.passive_domains)
    polymers = set(s0a.polymers)
    solvents = {sid for polymer in s0a.polymers.values() for sid in polymer.compatible_solvent_ids}

    for pid, primitive in s0c.physical_primitives.items():
        if primitive.scaling_stat_id not in stats:
            problems.append(
                f"0C physical:{pid} references unknown 0D stat '{primitive.scaling_stat_id}'"
            )

    records = (
        [("0A", record) for record in s0a.polymers.values()]
        + [("0C", record) for record in s0c.physical_primitives.values()]
        + [("0C", record) for record in s0c.exotic_primitives.values()]
    )
    for source, record in records:
        unknown_stats = set(record.stat_scaling_weights) - stats
        if unknown_stats:
            problems.append(f"{source}:{record.id} unknown stats {sorted(unknown_stats)}")
        if record.survival_domain_role not in domains:
            problems.append(
                f"{source}:{record.id} unknown survival domain '{record.survival_domain_role}'"
            )

    if set(s0c.polymer_modifiers) != polymers:
        problems.append("0C polymer_modifiers must cover exactly the 0A polymers")
    if set(s0c.solvent_modifiers) != solvents:
        problems.append("0C solvent_modifiers must cover exactly the 0A compatible solvents")
    for domain_id, domain in s0d.passive_domains.items():
        if set(domain.polymer_modifiers) != polymers:
            problems.append(
                f"0D passive domain:{domain_id} polymer_modifiers must cover the 0A polymers"
            )

    organ_rules = s0d.progression.organ_multiplexing
    if set(organ_rules.slot_capacity) != set(s0e.universal_functional_nodes):
        problems.append("0D organ slots must match the six 0E universal_functional_nodes")
    mechanism_categories = {p.mechanism_category for p in s0c.physical_primitives.values()}
    if mechanism_categories - set(organ_rules.mechanism_category_slots):
        problems.append("0D organ multiplexing is missing a 0C mechanism_category")
    return problems
