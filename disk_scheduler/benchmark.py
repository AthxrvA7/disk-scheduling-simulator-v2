"""Compare the algorithms over many random workloads.

One example can be misleading (in some tests FCFS ties with SSTF!). Averaging
over hundreds of random workloads shows the typical behaviour of each
algorithm, which is what the theory predicts.
"""

from __future__ import annotations

import csv
import random
import statistics
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Union

from .algorithms import ALGORITHMS
from .simulator import compare
from .workload import random_workload


@dataclass
class AlgorithmStats:
    name: str
    totals: List[int] = field(default_factory=list)
    avg_responses: List[float] = field(default_factory=list)
    max_responses: List[int] = field(default_factory=list)
    response_sds: List[float] = field(default_factory=list)
    wins: int = 0  # times this algorithm had the least head movement (ties count)

    @property
    def mean_total(self) -> float:
        return statistics.mean(self.totals)

    @property
    def mean_avg_response(self) -> float:
        return statistics.mean(self.avg_responses)

    @property
    def mean_max_response(self) -> float:
        return statistics.mean(self.max_responses)

    @property
    def mean_response_sd(self) -> float:
        return statistics.mean(self.response_sds)


@dataclass
class BenchmarkSummary:
    runs: int
    n_requests: int
    disk_size: int
    seed: int
    count_jump: bool
    stats: Dict[str, AlgorithmStats]


def run_benchmark(runs: int = 500, n_requests: int = 20, disk_size: int = 200,
                  seed: int = 42, count_jump: bool = True) -> BenchmarkSummary:
    """Run every algorithm on ``runs`` random workloads (reproducible via ``seed``)."""
    if runs <= 0 or n_requests <= 0 or disk_size <= 0:
        raise ValueError("runs, requests and disk size must all be positive.")
    rng = random.Random(seed)
    stats = {a.name: AlgorithmStats(a.name) for a in ALGORITHMS.values()}
    for _ in range(runs):
        comp = compare(random_workload(n_requests, disk_size, rng), count_jump=count_jump)
        for r in comp.results:
            s = stats[r.algorithm]
            s.totals.append(r.total_head_movement)
            s.avg_responses.append(r.average_response)
            s.max_responses.append(r.max_response)
            s.response_sds.append(r.response_std_dev)
        for name in comp.least_movement:
            stats[name].wins += 1
    return BenchmarkSummary(runs, n_requests, disk_size, seed, count_jump, stats)


def format_benchmark(b: BenchmarkSummary) -> str:
    head = (f"{'Algorithm':<10}{'Mean total':>12}{'Mean avg resp':>15}"
            f"{'Mean max resp':>15}{'Mean resp SD':>14}{'Wins':>8}")
    lines = [
        "BENCHMARK",
        f"{b.runs} random workloads | {b.n_requests} requests each | disk size {b.disk_size} | "
        f"seed {b.seed} | jump {'counted' if b.count_jump else 'not counted'}",
        "",
        head,
        "-" * len(head),
    ]
    for s in b.stats.values():
        lines.append(f"{s.name:<10}{s.mean_total:>12.1f}{s.mean_avg_response:>15.1f}"
                     f"{s.mean_max_response:>15.1f}{s.mean_response_sd:>14.1f}{s.wins:>8}")
    best_total = min(b.stats.values(), key=lambda s: s.mean_total)
    best_sd = min(b.stats.values(), key=lambda s: s.mean_response_sd)
    lines += [
        "",
        "Wins = workloads where the algorithm had the least total head movement (ties count).",
        f"Lowest mean head movement : {best_total.name} ({best_total.mean_total:.1f})",
        f"Lowest mean response SD   : {best_sd.name} ({best_sd.mean_response_sd:.1f})",
        "For fairness under continuous arrivals, run the 'dynamic' command.",
    ]
    return "\n".join(lines)


def write_benchmark_csv(b: BenchmarkSummary, path: Union[str, Path]) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["algorithm", "mean_total", "mean_avg_response", "mean_max_response",
                    "mean_response_sd", "wins", "runs"])
        for s in b.stats.values():
            w.writerow([s.name, round(s.mean_total, 2), round(s.mean_avg_response, 2),
                        round(s.mean_max_response, 2), round(s.mean_response_sd, 2), s.wins, b.runs])
    return p
