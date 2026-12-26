"""Unified Module 0 Master Registry uniting 0A through 0F with atomic snapshot swaps."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path

from .loader_0a import Module0Registry0A, build_fallback_snapshot_0a
from .loader_0b import Module0Registry0B, build_fallback_snapshot_0b
from .loader_0c import Module0Registry0C, build_fallback_snapshot_0c
from .loader_0d import Module0Registry0D, build_fallback_snapshot_0d
from .loader_0e import Module0Registry0E, build_fallback_snapshot_0e
from .loader_0f import Module0Registry0F, build_fallback_snapshot_0f
from .models_0a import RegistrySnapshot0A
from .models_0b import RegistrySnapshot0B
from .models_0c import RegistrySnapshot0C
from .models_0d import RegistrySnapshot0D
from .models_0e import RegistrySnapshot0E
from .models_0f import RegistrySnapshot0F


@dataclass(frozen=True, slots=True)
class Module0Snapshot:
    s0a: RegistrySnapshot0A
    s0b: RegistrySnapshot0B
    s0c: RegistrySnapshot0C
    s0d: RegistrySnapshot0D
    s0e: RegistrySnapshot0E
    s0f: RegistrySnapshot0F
    cross_ref_warnings: tuple[str, ...] = ()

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
    """
    Master facade for Modules 1 through 7.
    Loads 0A-0F into a staged snapshot, enforces cross-table foreign keys,
    and performs a lock-protected atomic reference swap.
    """

    def __init__(self, data_root: str | Path) -> None:
        self._data_root = Path(data_root)
        self._swap_lock = threading.Lock()
        self._state = "uninitialized"
        self._snapshot: Module0Snapshot | None = None

    @property
    def state(self) -> str:
        return self._state

    @property
    def snapshot(self) -> Module0Snapshot:
        snap = self._snapshot
        if snap is None:
            raise RuntimeError("Module0Registry has not been loaded yet")
        return snap

    def load(self, strict: bool = False) -> Module0Snapshot:
        """Load and cross-validate all 0A-0F reference databases."""
        warnings: list[str] = []
        try:
            self._state = "parsing_sources"
            s0a = Module0Registry0A(self._data_root / "0a").load(strict=strict)
            s0b = Module0Registry0B(self._data_root / "0b").load(strict=strict)
            s0d = Module0Registry0D(self._data_root / "0d").load(strict=strict)

            self._state = "validating_integrity"
            s0c = Module0Registry0C(
                self._data_root / "0c",
                valid_0b_state_ids=set(s0b.states.keys()),
            ).load(strict=strict)

            # Cross-validate 0C physical_primitives.scaling_stat_id -> 0D stats
            valid_stats = set(s0d.stats.keys())
            for pid, phys in s0c.physical_primitives.items():
                if phys.scaling_stat_id not in valid_stats:
                    msg = f"0C physical:{pid} references unknown 0D stat '{phys.scaling_stat_id}'"
                    if strict:
                        raise ValueError(msg)
                    warnings.append(msg)

            s0e = Module0Registry0E(
                self._data_root / "0e",
                valid_0d_stats=valid_stats,
                valid_0d_purity_axes=set(s0d.purity_axes),
            ).load(strict=strict)

            s0f = Module0Registry0F(
                self._data_root / "0f",
                valid_0a_polymer_ids=set(s0a.polymers.keys()),
                valid_0e_hero_ids=set(s0e.hero_archetypes.keys()),
            ).load(strict=strict)

            staged = Module0Snapshot(
                s0a=s0a,
                s0b=s0b,
                s0c=s0c,
                s0d=s0d,
                s0e=s0e,
                s0f=s0f,
                cross_ref_warnings=tuple(warnings),
            )
            with self._swap_lock:
                self._snapshot = staged
                self._state = "quarantined_fallback" if staged.any_fallback else "ready_immutable"
            return staged

        except Exception as exc:
            if strict:
                self._state = "quarantined_fallback"
                raise
            warnings.append(f"master_load: {exc}")
            with self._swap_lock:
                if self._snapshot is None:
                    self._snapshot = Module0Snapshot(
                        s0a=build_fallback_snapshot_0a(),
                        s0b=build_fallback_snapshot_0b(),
                        s0c=build_fallback_snapshot_0c(),
                        s0d=build_fallback_snapshot_0d(),
                        s0e=build_fallback_snapshot_0e(),
                        s0f=build_fallback_snapshot_0f(),
                        cross_ref_warnings=tuple(warnings),
                    )
                self._state = "quarantined_fallback"
                return self._snapshot

    def reload(self, strict: bool = False) -> Module0Snapshot:
        """Stage a fresh snapshot off-lock and swap atomically without blocking active readers."""
        return self.load(strict=strict)
