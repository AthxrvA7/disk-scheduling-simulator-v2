"""The six disk scheduling algorithms.

Every algorithm has the same signature::

    algorithm(workload) -> list[Step]

It only decides the ORDER in which the head visits cylinders. It does not add
up distances; :mod:`disk_scheduler.simulator` does that for all of them in the
same way.

Conventions used throughout (they match Silberschatz/Galvin):

* Cylinders are numbered ``0 .. disk_size - 1``.
* ``Direction.LEFT`` means the head is moving towards cylinder 0.
* A request on the head's current cylinder costs 0 and is served first.
* SCAN and C-SCAN always travel to the disk end; LOOK and C-LOOK turn around at
  the last request.
* Ties (two requests at the same distance in SSTF, or duplicate cylinders) are
  broken in favour of the request that arrived first. This keeps the output
  deterministic and is the fairer choice.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, List, Tuple

from .models import Direction, Step, StepKind, Workload

Indexed = Tuple[int, int]  # (index in the original queue, cylinder)
SchedulerFunc = Callable[[Workload], List[Step]]


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _serve(items: List[Indexed]) -> List[Step]:
    return [Step(cyl, StepKind.SERVICE, idx) for idx, cyl in items]


def _ascending(items: List[Indexed]) -> List[Indexed]:
    return sorted(items, key=lambda x: (x[1], x[0]))


def _descending(items: List[Indexed]) -> List[Indexed]:
    return sorted(items, key=lambda x: (-x[1], x[0]))


def _split(w: Workload) -> Tuple[List[Indexed], List[Indexed], List[Indexed]]:
    """Split requests into (on the head, below the head, above the head)."""
    indexed = list(enumerate(w.requests))
    same = [(i, c) for i, c in indexed if c == w.head]
    lower = [(i, c) for i, c in indexed if c < w.head]
    upper = [(i, c) for i, c in indexed if c > w.head]
    return same, lower, upper


def _sweep_plan(w: Workload):
    """Return the pieces every sweep-based algorithm needs.

    * ``ahead``  - requests in the current direction, in the order met
    * ``behind`` - requests on the other side, nearest first (used by SCAN/LOOK
      after reversing)
    * ``near_end`` / ``far_end`` - the disk end we move towards / the other one
    """
    same, lower, upper = _split(w)
    if w.direction is Direction.LEFT:
        return same, _descending(lower), _ascending(upper), 0, w.last_cylinder
    return same, _ascending(upper), _descending(lower), w.last_cylinder, 0


def _position_after(head: int, steps: List[Step]) -> int:
    return steps[-1].cylinder if steps else head


# --------------------------------------------------------------------------
# algorithms
# --------------------------------------------------------------------------
def fcfs(w: Workload) -> List[Step]:
    """First Come First Served: serve requests in arrival order."""
    return _serve(list(enumerate(w.requests)))


def sstf(w: Workload) -> List[Step]:
    """Shortest Seek Time First: always serve the nearest pending request.

    Greedy choice; can starve requests far from the head when new nearby
    requests keep arriving.
    """
    pending: List[Indexed] = list(enumerate(w.requests))
    pos, steps = w.head, []
    while pending:
        k = min(range(len(pending)), key=lambda j: (abs(pending[j][1] - pos), pending[j][0]))
        idx, cyl = pending.pop(k)
        steps.append(Step(cyl, StepKind.SERVICE, idx))
        pos = cyl
    return steps


def scan(w: Workload) -> List[Step]:
    """SCAN (elevator): sweep to the disk end, reverse, sweep back."""
    same, ahead, behind, near_end, _ = _sweep_plan(w)
    steps = _serve(same) + _serve(ahead)
    if _position_after(w.head, steps) != near_end:
        steps.append(Step(near_end, StepKind.BOUNDARY))
    steps += _serve(behind)
    return steps


def cscan(w: Workload) -> List[Step]:
    """Circular SCAN: sweep to the end, jump to the other end, keep the same direction."""
    same, ahead, behind, near_end, far_end = _sweep_plan(w)
    steps = _serve(same) + _serve(ahead)
    if _position_after(w.head, steps) != near_end:
        steps.append(Step(near_end, StepKind.BOUNDARY))
    if behind:
        remaining = list(reversed(behind))  # same direction as the first sweep
        if remaining[0][1] == far_end:      # a request sits exactly on the far end
            idx, cyl = remaining.pop(0)
            steps.append(Step(cyl, StepKind.JUMP, idx))
        else:
            steps.append(Step(far_end, StepKind.JUMP))
        steps += _serve(remaining)
    return steps


def look(w: Workload) -> List[Step]:
    """LOOK: like SCAN, but turn around at the last request instead of the disk end."""
    same, ahead, behind, _, _ = _sweep_plan(w)
    return _serve(same) + _serve(ahead) + _serve(behind)


def clook(w: Workload) -> List[Step]:
    """C-LOOK: like C-SCAN, but jump straight to the farthest pending request."""
    same, ahead, behind, _, _ = _sweep_plan(w)
    steps = _serve(same) + _serve(ahead)
    if behind:
        remaining = list(reversed(behind))
        idx, cyl = remaining.pop(0)
        steps.append(Step(cyl, StepKind.JUMP, idx))  # jump AND serve on arrival
        steps += _serve(remaining)
    return steps


# --------------------------------------------------------------------------
# registry
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Algorithm:
    key: str
    name: str
    func: SchedulerFunc
    summary: str
    starvation_free: bool

    def __call__(self, workload: Workload) -> List[Step]:
        return self.func(workload)


ALGORITHMS: Dict[str, Algorithm] = {
    a.key: a
    for a in (
        Algorithm("fcfs", "FCFS", fcfs, "Serve requests in arrival order.", True),
        Algorithm("sstf", "SSTF", sstf, "Serve the nearest pending request next.", False),
        Algorithm("scan", "SCAN", scan, "Sweep to the disk end, then reverse.", True),
        Algorithm("cscan", "C-SCAN", cscan, "Sweep to the end, jump back, sweep the same way.", True),
        Algorithm("look", "LOOK", look, "SCAN that reverses at the last request.", True),
        Algorithm("clook", "C-LOOK", clook, "C-SCAN that jumps only as far as the last request.", True),
    )
}


def get_algorithm(name: str) -> Algorithm:
    """Look up an algorithm by name: 'C-SCAN', 'cscan' and 'c_scan' all work."""
    key = name.strip().lower().replace("-", "").replace("_", "").replace(" ", "")
    if key not in ALGORITHMS:
        valid = ", ".join(a.name for a in ALGORITHMS.values())
        raise KeyError(f"Unknown algorithm {name!r}. Choose from: {valid}.")
    return ALGORITHMS[key]
