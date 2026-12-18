"""Runs algorithms on a workload and measures them.

This is the only place where head movement is added up, so every algorithm is
measured with exactly the same rules.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Union

from .algorithms import ALGORITHMS, Algorithm, get_algorithm
from .models import Move, ScheduleResult, StepKind, Workload
from .validation import validate_workload

AlgorithmLike = Union[str, Algorithm]


def simulate(workload: Workload, algorithm: AlgorithmLike, count_jump: bool = True) -> ScheduleResult:
    """Run one algorithm and return its result with all metrics.

    ``count_jump`` decides whether the return sweep of C-SCAN / C-LOOK is added
    to the total head movement. Textbooks disagree on this, so it is a switch.
    """
    validate_workload(workload)
    algo = get_algorithm(algorithm) if isinstance(algorithm, str) else algorithm
    steps = algo(workload)

    moves: List[Move] = []
    response = [0] * len(workload.requests)
    pos, travelled = workload.head, 0
    for step in steps:
        counted = count_jump or step.kind is not StepKind.JUMP
        move = Move(pos, step.cylinder, step.kind, step.request_index, counted)
        moves.append(move)
        travelled += move.cost
        if step.request_index is not None:
            response[step.request_index] = travelled
        pos = step.cylinder

    served = sorted(s.request_index for s in steps if s.request_index is not None)
    if served != list(range(len(workload.requests))):  # every request exactly once
        raise RuntimeError(f"{algo.name} did not serve every request exactly once.")

    return ScheduleResult(algo.name, workload, moves, count_jump, response)


@dataclass
class Comparison:
    """Results of several algorithms on the same workload."""

    workload: Workload
    results: List[ScheduleResult]
    count_jump: bool = True

    def best_by(self, metric: str) -> List[str]:
        """Names of the algorithm(s) with the lowest value of ``metric``."""
        values = {r.algorithm: getattr(r, metric) for r in self.results}
        best = min(values.values())
        return [name for name, v in values.items() if v == best]

    @property
    def least_movement(self) -> List[str]:
        return self.best_by("total_head_movement")

    @property
    def most_uniform(self) -> List[str]:
        """Lowest spread (standard deviation) of response, i.e. the most predictable wait."""
        return self.best_by("response_std_dev")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "workload": self.workload.to_dict(),
            "count_jump": self.count_jump,
            "results": [r.to_dict() for r in self.results],
            "least_movement": self.least_movement,
            "most_uniform_wait": self.most_uniform,
        }


def compare(
    workload: Workload,
    algorithms: Optional[Iterable[AlgorithmLike]] = None,
    count_jump: bool = True,
) -> Comparison:
    """Run several algorithms (all six by default) on the same workload."""
    chosen = list(algorithms) if algorithms else list(ALGORITHMS.values())
    results = [simulate(workload, a, count_jump) for a in chosen]
    return Comparison(workload, results, count_jump)
