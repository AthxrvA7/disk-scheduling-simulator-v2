"""Input validation. Bad input is rejected with a clear message, never a traceback."""

from __future__ import annotations

from .models import Direction, Workload

MAX_DISK_SIZE = 1_000_000
MAX_REQUESTS = 10_000


class ValidationError(ValueError):
    """Raised when a workload cannot be simulated."""


def validate_workload(w: Workload) -> None:
    """Raise :class:`ValidationError` if the workload is not valid."""
    if not isinstance(w.disk_size, int) or isinstance(w.disk_size, bool):
        raise ValidationError("Disk size must be a whole number.")
    if w.disk_size <= 0:
        raise ValidationError("Disk size must be greater than 0.")
    if w.disk_size > MAX_DISK_SIZE:
        raise ValidationError(f"Disk size must be at most {MAX_DISK_SIZE:,} cylinders.")
    if not w.requests:
        raise ValidationError("Request queue must not be empty.")
    if len(w.requests) > MAX_REQUESTS:
        raise ValidationError(f"At most {MAX_REQUESTS:,} requests are supported.")
    if any(not isinstance(r, int) or isinstance(r, bool) for r in list(w.requests) + [w.head]):
        raise ValidationError("Head position and requests must be whole numbers.")
    if not 0 <= w.head < w.disk_size:
        raise ValidationError(f"Head position must be between 0 and {w.disk_size - 1}.")
    bad = [r for r in w.requests if not 0 <= r < w.disk_size]
    if bad:
        raise ValidationError(f"Requests out of range 0-{w.disk_size - 1}: {bad}")
    if not isinstance(w.direction, Direction):
        raise ValidationError("Direction must be 'left' or 'right'.")
