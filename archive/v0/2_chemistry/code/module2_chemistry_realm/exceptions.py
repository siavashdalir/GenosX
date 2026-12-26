from __future__ import annotations


class Module2Error(Exception):
    """Base exception for all Module 2 failures."""


class SchemaContractQuarantineError(Module2Error):
    """Raised when Module 1 input files violate schema or referential integrity contracts."""


class GuardrailViolationError(Module2Error):
    """Raised when emergent_params depth/size invariants cannot be satisfied."""


class NonFiniteValueError(GuardrailViolationError):
    """Raised when NaN or Inf values are encountered in guarded physics or emergent_params."""


class UniqueRecipeCollisionError(Module2Error):
    """Raised if unique recipe hash generation cannot satisfy collision-free invariants."""
