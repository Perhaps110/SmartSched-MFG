"""Domain-specific exceptions used across SmartSched.

The algorithms and the validator should fail with a meaningful domain error
instead of leaking low-level ``KeyError`` or silently returning an invalid plan.
"""


class SmartSchedError(Exception):
    """Base class for all project-specific errors."""


class InstanceError(SmartSchedError, ValueError):
    """The scheduling instance is malformed or internally inconsistent."""


class ScheduleValidationError(SmartSchedError):
    """A schedule is infeasible according to the independent validator."""


class UnsupportedConstraintError(SmartSchedError):
    """The selected algorithm declares that it cannot handle an instance feature."""


class DataFormatError(SmartSchedError, ValueError):
    """An imported file is not a supported SmartSched data format."""


class SolverError(SmartSchedError):
    """A solver failed to produce a usable result."""


class EncodingError(SmartSchedError, ValueError):
    """An encoded solution violates the representation's invariants."""
