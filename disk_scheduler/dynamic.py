"""Time-based simulation: requests ARRIVE while the disk is working.

The batch mode (``simulator.py``) answers "how far does the head travel for this
fixed list?". That cannot show the main weakness of SSTF - starvation - because
starvation only happens when new requests keep arriving. This module models
that:

* time is measured in "cylinder units": moving the head by one cylinder takes
  one unit of time (seek time proportional to distance, like the batch mode);
* rotational latency and transfer time are ignored (taken as 0);
* a request can only be chosen after it has arrived;
* FCFS and SSTF choose their next target when the previous request is
  finished (non-preemptive), the sweep algorithms (SCAN, C-SCAN, LOOK, C-LOOK)
  serve every pending request they pass, which is how an elevator works;
* waiting time of a request = time it was served - time it arrived.

The key fairness numbers are the MAXIMUM wait (starvation) and the STANDARD
DEVIATION of the wait (predictability).
"""

from __future__ import annotations

import json
import math
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

from .algorithms import ALGORITHMS, get_algorithm
from .models import Direction
from .validation import ValidationError

MAX_ITERATIONS = 5_000_000
REGIONS = 5  # disk split into 5 equal regions for the region-fairness metric


@dataclass(frozen=True)
class TimedRequest:
    arrival: int
    cylinder: int


@dataclass(frozen=True)
class DynamicWorkload:
    head: int
    requests: Tuple[TimedRequest, ...]
    disk_size: int
    direction: Direction = Direction.RIGHT

    @property
    def last_cylinder(self) -> int:
        return self.disk_size - 1

    def to_dict(self) -> Dict[str, Any]:
        return {
            "head": self.head, "disk_size": self.disk_size, "direction": self.direction.value,
            "requests": [{"arrival": r.arrival, "cylinder": r.cylinder} for r in self.requests],
        }


@dataclass
class DynamicResult:
    algorithm: str
    workload: DynamicWorkload
    served_at: List[int]                     # time each request was served
    head_movement: int
    trace: List[Tuple[int, int, bool]] = field(default_factory=list)  # (time, cylinder, is_jump)

    @property
    def waits(self) -> List[int]:
        return [s - r.arrival for s, r in zip(self.served_at, self.workload.requests)]

    @property
    def average_wait(self) -> float:
        return sum(self.waits) / len(self.waits)

    @property
    def max_wait(self) -> int:
        return max(self.waits)

    @property
    def wait_std_dev(self) -> float:
        m = self.average_wait
        return math.sqrt(sum((x - m) ** 2 for x in self.waits) / len(self.waits))

    @property
    def worst_request(self) -> TimedRequest:
        """The request that waited longest (first one if several tie)."""
        waits = self.waits
        return self.workload.requests[waits.index(max(waits))]

    @property
    def finish_time(self) -> int:
        return max(self.served_at)

    def region_mean_waits(self, regions: int = REGIONS) -> List[Optional[float]]:
        """Mean wait of requests in each of ``regions`` equal slices of the disk."""
        buckets: List[List[int]] = [[] for _ in range(regions)]
        for req, wait in zip(self.workload.requests, self.waits):
            buckets[req.cylinder * regions // self.workload.disk_size].append(wait)
        return [sum(b) / len(b) if b else None for b in buckets]

    @property
    def region_spread(self) -> float:
        """Max - min of the regional mean waits. Small = every part of the disk
        waits about as long as every other part (C-SCAN's selling point)."""
        means = [m for m in self.region_mean_waits() if m is not None]
        return max(means) - min(means)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "algorithm": self.algorithm, "head_movement": self.head_movement,
            "average_wait": round(self.average_wait, 2), "max_wait": self.max_wait,
            "wait_std_dev": round(self.wait_std_dev, 2), "finish_time": self.finish_time,
            "region_spread": round(self.region_spread, 2),
            "served_at": self.served_at,
        }


# --------------------------------------------------------------------------
# validation and input
# --------------------------------------------------------------------------
def validate_dynamic(w: DynamicWorkload) -> None:
    if w.disk_size <= 0:
        raise ValidationError("Disk size must be greater than 0.")
    if not w.requests:
        raise ValidationError("Request list must not be empty.")
    if not 0 <= w.head < w.disk_size:
        raise ValidationError(f"Head position must be between 0 and {w.disk_size - 1}.")
    for r in w.requests:
        if not 0 <= r.cylinder < w.disk_size:
            raise ValidationError(f"Request cylinder {r.cylinder} is out of range 0-{w.disk_size - 1}.")
        if r.arrival < 0:
            raise ValidationError("Arrival times must be 0 or more.")


def dynamic_from_dict(data: Dict[str, Any]) -> DynamicWorkload:
    try:
        reqs = []
        for item in data["requests"]:
            if isinstance(item, dict):
                reqs.append(TimedRequest(int(item["arrival"]), int(item["cylinder"])))
            else:
                arrival, cyl = item
                reqs.append(TimedRequest(int(arrival), int(cyl)))
        w = DynamicWorkload(int(data["head"]), tuple(reqs), int(data["disk_size"]),
                            Direction.parse(data.get("direction", "right")))
    except (KeyError, TypeError, ValueError) as exc:
        raise ValidationError(f"Invalid dynamic workload: {exc}") from None
    validate_dynamic(w)
    return w


def load_dynamic(path: Union[str, Path]) -> DynamicWorkload:
    p = Path(path)
    try:
        return dynamic_from_dict(json.loads(p.read_text(encoding="utf-8")))
    except FileNotFoundError:
        raise ValidationError(f"Input file not found: {p}") from None
    except json.JSONDecodeError as exc:
        raise ValidationError(f"{p} is not valid JSON: {exc}") from None


def random_dynamic(n_requests: int, rate: float, disk_size: int = 200,
                   rng: Optional[random.Random] = None) -> DynamicWorkload:
    """Poisson arrivals: on average ``rate`` requests per time unit."""
    if rate <= 0:
        raise ValidationError("Arrival rate must be greater than 0.")
    rng = rng or random.Random()
    t, reqs = 0.0, []
    for _ in range(n_requests):
        reqs.append(TimedRequest(int(t), rng.randrange(disk_size)))
        t += rng.expovariate(rate)
    return DynamicWorkload(rng.randrange(disk_size), tuple(reqs), disk_size,
                           rng.choice([Direction.LEFT, Direction.RIGHT]))


# --------------------------------------------------------------------------
# simulation
# --------------------------------------------------------------------------
def simulate_dynamic(w: DynamicWorkload, algorithm: str, count_jump: bool = True) -> DynamicResult:
    """Simulate one algorithm with arrivals over time."""
    validate_dynamic(w)
    algo = get_algorithm(algorithm)
    key = algo.key
    cyl = [r.cylinder for r in w.requests]
    arr = [r.arrival for r in w.requests]
    n, last = len(cyl), w.last_cylinder
    order = sorted(range(n), key=lambda i: (arr[i], i))   # arrival order

    served_at: List[Optional[int]] = [None] * n
    pending: List[int] = []
    nxt, remaining = 0, n
    t, pos, movement = 0, w.head, 0
    d = 1 if w.direction is Direction.RIGHT else -1
    target: Optional[int] = None
    trace: List[Tuple[int, int, bool]] = [(0, pos, False)]

    def serve(i: int) -> None:
        nonlocal remaining
        served_at[i] = t
        pending.remove(i)
        remaining -= 1

    def jump_to(c: int) -> None:
        nonlocal pos, t, movement
        dist = abs(c - pos)
        if count_jump:
            t += dist
            movement += dist
        pos = c
        trace.append((t, pos, True))

    for _ in range(MAX_ITERATIONS):
        if remaining == 0:
            break
        while nxt < n and arr[order[nxt]] <= t:          # admit arrivals
            pending.append(order[nxt])
            nxt += 1
        if not pending:                                   # idle until the next arrival
            t = arr[order[nxt]]
            trace.append((t, pos, False))
            continue

        if key in ("fcfs", "sstf"):
            if target is None:
                if key == "fcfs":
                    target = pending[0]                   # earliest arrival
                else:
                    target = min(pending, key=lambda i: (abs(cyl[i] - pos), arr[i], i))
            if cyl[target] == pos:
                serve(target)
                target = None
                continue
            step = 1 if cyl[target] > pos else -1
        else:
            here = [i for i in pending if cyl[i] == pos]
            if here:
                for i in here:
                    serve(i)
                continue
            ahead = any((cyl[i] - pos) * d > 0 for i in pending)
            at_end = (d > 0 and pos == last) or (d < 0 and pos == 0)
            if key == "scan":
                if at_end:
                    d = -d                                # reverse at the disk end
            elif key == "look":
                if not ahead:
                    d = -d                                # reverse at the last request
            elif key == "cscan":
                if at_end:
                    jump_to(0 if d > 0 else last)
                    continue
            elif key == "clook":
                if not ahead:
                    far = min(pending, key=lambda i: cyl[i] * d)
                    jump_to(cyl[far])
                    continue
            step = d

        pos += step
        t += 1
        movement += 1
        trace.append((t, pos, False))
    else:  # pragma: no cover - safety net
        raise RuntimeError("Simulation did not finish (iteration limit reached).")

    return DynamicResult(algo.name, w, [int(s) for s in served_at], movement, trace)


def compare_dynamic(w: DynamicWorkload, count_jump: bool = True) -> List[DynamicResult]:
    return [simulate_dynamic(w, a.key, count_jump) for a in ALGORITHMS.values()]


def format_dynamic(results: List[DynamicResult], title: str = "") -> str:
    w = results[0].workload
    head = (f"{'Algorithm':<10}{'Movement':>10}{'Avg wait':>10}{'Max wait':>10}"
            f"{'Wait SD':>10}{'Region spr':>12}{'Finish':>9}{'Worst cyl':>11}")
    lines = [
        "DYNAMIC SIMULATION (requests arrive over time)" + (f" - {title}" if title else ""),
        f"{len(w.requests)} requests | disk size {w.disk_size} | head {w.head} | "
        f"direction {w.direction.value} | last arrival at t={max(r.arrival for r in w.requests)}",
        "",
        head,
        "-" * len(head),
    ]
    for r in results:
        lines.append(f"{r.algorithm:<10}{r.head_movement:>10}{r.average_wait:>10.1f}"
                     f"{r.max_wait:>10}{r.wait_std_dev:>10.1f}{r.region_spread:>12.1f}"
                     f"{r.finish_time:>9}{r.worst_request.cylinder:>11}")
    best_avg = min(results, key=lambda r: r.average_wait)
    best_max = min(results, key=lambda r: r.max_wait)
    lines += [
        "",
        "Wait = time served - time arrived (1 time unit = moving 1 cylinder).",
        "Region spr = difference between the best and worst mean wait across 5 disk regions.",
        "Worst cyl = cylinder of the request that waited longest.",
        f"Lowest average wait : {best_avg.algorithm} ({best_avg.average_wait:.1f})",
        f"Lowest maximum wait : {best_max.algorithm} ({best_max.max_wait})",
    ]
    return "\n".join(lines)


# --------------------------------------------------------------------------
# averaged over many random workloads
# --------------------------------------------------------------------------
@dataclass
class DynamicBenchmark:
    runs: int
    n_requests: int
    rate: float
    disk_size: int
    seed: int
    means: Dict[str, Dict[str, float]]   # algorithm -> metric -> mean value


def benchmark_dynamic(runs: int = 100, n_requests: int = 200, rate: float = 0.05,
                      disk_size: int = 200, seed: int = 42,
                      count_jump: bool = True) -> DynamicBenchmark:
    if runs <= 0 or n_requests <= 0 or disk_size <= 0:
        raise ValidationError("runs, requests and disk size must all be positive.")
    rng = random.Random(seed)
    sums: Dict[str, Dict[str, float]] = {
        a.name: {"head_movement": 0.0, "average_wait": 0.0, "max_wait": 0.0, "wait_std_dev": 0.0,
                 "region_spread": 0.0}
        for a in ALGORITHMS.values()
    }
    for _ in range(runs):
        w = random_dynamic(n_requests, rate, disk_size, rng)
        for r in compare_dynamic(w, count_jump):
            for metric in sums[r.algorithm]:
                sums[r.algorithm][metric] += getattr(r, metric)
    means = {name: {m: v / runs for m, v in ms.items()} for name, ms in sums.items()}
    return DynamicBenchmark(runs, n_requests, rate, disk_size, seed, means)


def format_dynamic_benchmark(b: DynamicBenchmark) -> str:
    head = (f"{'Algorithm':<10}{'Movement':>10}{'Avg wait':>10}{'Max wait':>10}{'Wait SD':>10}"
            f"{'Region spr':>12}")
    lines = [
        "DYNAMIC BENCHMARK (means over random workloads with Poisson arrivals)",
        f"{b.runs} runs | {b.n_requests} requests each | arrival rate {b.rate}/time unit | "
        f"disk size {b.disk_size} | seed {b.seed}",
        "",
        head,
        "-" * len(head),
    ]
    for name, m in b.means.items():
        lines.append(f"{name:<10}{m['head_movement']:>10.0f}{m['average_wait']:>10.1f}"
                     f"{m['max_wait']:>10.1f}{m['wait_std_dev']:>10.1f}{m['region_spread']:>12.1f}")
    best = lambda metric: min(b.means, key=lambda n: b.means[n][metric])  # noqa: E731
    lines += [
        "",
        "All values are means over the runs. 1 time unit = moving the head 1 cylinder.",
        f"Lowest average wait : {best('average_wait')}",
        f"Lowest maximum wait : {best('max_wait')}",
        f"Most uniform across the disk (lowest region spread): {best('region_spread')}",
    ]
    return "\n".join(lines)
