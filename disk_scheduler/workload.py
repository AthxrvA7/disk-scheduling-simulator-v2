"""Ways to build a :class:`Workload`: from text, from a JSON file, or at random."""

from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from .models import Direction, Workload
from .validation import ValidationError, validate_workload

# Classic example from Silberschatz, Galvin & Gagne, "Operating System Concepts".
TEXTBOOK = Workload(head=53, requests=(98, 183, 37, 122, 14, 124, 65, 67), disk_size=200,
                    direction=Direction.LEFT)


def parse_queue(text: str) -> List[int]:
    """Turn '98, 183 37,122' into [98, 183, 37, 122] (commas and/or spaces)."""
    tokens = [t for t in re.split(r"[,\s]+", str(text).strip()) if t]
    values = []
    for tok in tokens:
        try:
            values.append(int(tok))
        except ValueError:
            raise ValidationError(f"Request {tok!r} is not a whole number.") from None
    return values


def _to_int(value: Any, name: str) -> int:
    try:
        if isinstance(value, bool):
            raise ValueError
        if isinstance(value, float) and not value.is_integer():
            raise ValueError
        return int(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{name} must be a whole number (got {value!r}).") from None


def make_workload(head: Any, requests: Union[str, List[Any]], disk_size: Any,
                  direction: Any = "left") -> Workload:
    """Build and validate a workload from loosely-typed values (CLI, JSON, prompts)."""
    reqs = parse_queue(requests) if isinstance(requests, str) else [
        _to_int(r, "Each request") for r in requests]
    try:
        d = Direction.parse(direction)
    except ValueError as exc:
        raise ValidationError(str(exc)) from None
    w = Workload(_to_int(head, "Head position"), tuple(reqs), _to_int(disk_size, "Disk size"), d)
    validate_workload(w)
    return w


def from_dict(data: Dict[str, Any]) -> Workload:
    """Build a workload from a dict such as the contents of a JSON file."""
    missing = [k for k in ("head", "requests", "disk_size") if k not in data]
    if missing:
        raise ValidationError(f"Missing field(s): {', '.join(missing)}")
    return make_workload(data["head"], data["requests"], data["disk_size"],
                         data.get("direction", "left"))


def load_workload(path: Union[str, Path]) -> Workload:
    """Load a workload from a JSON file (see the ``examples/`` folder)."""
    p = Path(path)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValidationError(f"Input file not found: {p}") from None
    except json.JSONDecodeError as exc:
        raise ValidationError(f"{p} is not valid JSON: {exc}") from None
    if not isinstance(data, dict):
        raise ValidationError(f"{p} must contain a JSON object.")
    return from_dict(data)


def random_workload(n_requests: int, disk_size: int = 200,
                    rng: Optional[random.Random] = None) -> Workload:
    """A random workload: uniform head, requests and direction."""
    rng = rng or random.Random()
    return Workload(
        head=rng.randrange(disk_size),
        requests=tuple(rng.randrange(disk_size) for _ in range(n_requests)),
        disk_size=disk_size,
        direction=rng.choice([Direction.LEFT, Direction.RIGHT]),
    )
