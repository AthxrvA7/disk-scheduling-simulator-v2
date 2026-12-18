"""Core data types shared by every part of the simulator.

The simulator is built around three ideas:

* a :class:`Workload` is the *input*: where the head is, which cylinders are
  requested, how big the disk is and which way the head is moving;
* an algorithm turns a workload into a list of :class:`Step` objects, i.e. the
  cylinders the head visits, in order;
* the simulator turns those steps into :class:`Move` objects and a
  :class:`ScheduleResult` that carries all the performance metrics.

Keeping the algorithms "pure" (they only decide the *order*) and doing all of
the arithmetic in one place means every algorithm is measured in exactly the
same way.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple


class Direction(str, Enum):
    """Direction in which the disk arm is currently moving."""

    LEFT = "left"    # towards cylinder 0
    RIGHT = "right"  # towards the last cylinder (disk_size - 1)

    @classmethod
    def parse(cls, value: "str | Direction") -> "Direction":
        """Accept 'left'/'right' (any case) as well as 'l'/'r', 'down'/'up'."""
        if isinstance(value, Direction):
            return value
        text = str(value).strip().lower()
        aliases = {
            "left": cls.LEFT, "l": cls.LEFT, "down": cls.LEFT, "towards-0": cls.LEFT,
            "right": cls.RIGHT, "r": cls.RIGHT, "up": cls.RIGHT, "towards-end": cls.RIGHT,
        }
        if text not in aliases:
            raise ValueError(f"Direction must be 'left' or 'right' (got {value!r}).")
        return aliases[text]


class StepKind(str, Enum):
    """Why the head moved to a cylinder."""

    SERVICE = "service"    # the head moved there to serve a request
    BOUNDARY = "boundary"  # the head travelled to a disk end (SCAN / C-SCAN)
    JUMP = "jump"          # the return sweep of C-SCAN / C-LOOK


@dataclass(frozen=True)
class Workload:
    """One scheduling problem: the input to every algorithm."""

    head: int
    requests: Tuple[int, ...]
    disk_size: int
    direction: Direction = Direction.LEFT

    @property
    def last_cylinder(self) -> int:
        return self.disk_size - 1

    def to_dict(self) -> Dict[str, Any]:
        return {
            "head": self.head,
            "requests": list(self.requests),
            "disk_size": self.disk_size,
            "direction": self.direction.value,
        }


@dataclass(frozen=True)
class Step:
    """A cylinder the head visits.

    ``request_index`` is the position of the request in the original queue
    (``None`` for a boundary visit or an empty jump). Using the index rather
    than the cylinder number keeps duplicate requests apart.
    """

    cylinder: int
    kind: StepKind = StepKind.SERVICE
    request_index: Optional[int] = None

    @property
    def serves_request(self) -> bool:
        return self.request_index is not None


@dataclass(frozen=True)
class Move:
    """One movement of the head from ``start`` to ``end``."""

    start: int
    end: int
    kind: StepKind
    request_index: Optional[int]
    counted: bool = True  # False for a C-SCAN / C-LOOK jump when jumps are not counted

    @property
    def distance(self) -> int:
        return abs(self.end - self.start)

    @property
    def cost(self) -> int:
        """Distance that is added to the total head movement."""
        return self.distance if self.counted else 0


@dataclass
class ScheduleResult:
    """Everything we know after running one algorithm on one workload."""

    algorithm: str
    workload: Workload
    moves: List[Move]
    count_jump: bool = True
    # response[i] = head movement accumulated until request i was served
    response: List[int] = field(default_factory=list)

    # ---- order -----------------------------------------------------------
    @property
    def service_order(self) -> List[int]:
        """Cylinders in the order in which requests were served."""
        return [m.end for m in self.moves if m.request_index is not None]

    @property
    def path(self) -> List[int]:
        """Every cylinder the head passes through, starting at the head."""
        return [self.workload.head] + [m.end for m in self.moves]

    # ---- movement metrics -------------------------------------------------
    @property
    def total_head_movement(self) -> int:
        return sum(m.cost for m in self.moves)

    @property
    def average_seek(self) -> float:
        """Total head movement divided by the number of requests."""
        return self.total_head_movement / len(self.workload.requests)

    @property
    def max_seek(self) -> int:
        """Largest single movement (counted moves only)."""
        return max((m.cost for m in self.moves), default=0)

    @property
    def direction_changes(self) -> int:
        """How many times the arm reverses direction (mechanical wear)."""
        signs = [1 if m.end > m.start else -1 for m in self.moves if m.distance > 0]
        return sum(1 for a, b in zip(signs, signs[1:]) if a != b)

    # ---- fairness metrics (response = movement until a request is served) --
    @property
    def average_response(self) -> float:
        return sum(self.response) / len(self.response)

    @property
    def max_response(self) -> int:
        """Worst-case wait. A very large value signals starvation."""
        return max(self.response)

    @property
    def response_std_dev(self) -> float:
        """Spread of waiting times. Lower = fairer, more predictable."""
        mean = self.average_response
        return math.sqrt(sum((r - mean) ** 2 for r in self.response) / len(self.response))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "algorithm": self.algorithm,
            "service_order": self.service_order,
            "path": self.path,
            "moves": [
                {
                    "from": m.start,
                    "to": m.end,
                    "distance": m.distance,
                    "kind": m.kind.value,
                    "counted": m.counted,
                }
                for m in self.moves
            ],
            "total_head_movement": self.total_head_movement,
            "average_seek": round(self.average_seek, 2),
            "max_seek": self.max_seek,
            "direction_changes": self.direction_changes,
            "average_response": round(self.average_response, 2),
            "max_response": self.max_response,
            "response_std_dev": round(self.response_std_dev, 2),
        }
