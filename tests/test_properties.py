"""Property tests: rules that must hold for ANY valid input (checked on 300 random workloads)."""

import itertools
import random

import pytest

from disk_scheduler import ALGORITHMS, simulate
from disk_scheduler.models import Direction, StepKind
from disk_scheduler.workload import random_workload

RNG = random.Random(2026)
WORKLOADS = [random_workload(RNG.randint(1, 25), RNG.choice([1, 2, 10, 200, 5000]), RNG)
             for _ in range(300)]


def lower_bound(w):
    """No schedule can do better: the head must reach both extremes of the requests."""
    lo, hi = min(w.requests + (w.head,)), max(w.requests + (w.head,))
    return (hi - lo) + min(w.head - lo, hi - w.head)


@pytest.mark.parametrize("w", WORKLOADS)
def test_invariants(w):
    results = {a.name: simulate(w, a) for a in ALGORITHMS.values()}
    for r in results.values():
        assert sorted(r.service_order) == sorted(w.requests)          # each request served once
        assert all(0 <= c < w.disk_size for c in r.path)              # head stays on the disk
        assert r.total_head_movement >= lower_bound(w)                # never beats the bound
        assert r.max_response <= r.total_head_movement
        assert len(r.response) == len(w.requests)
    assert results["LOOK"].total_head_movement <= results["SCAN"].total_head_movement
    assert results["C-LOOK"].total_head_movement <= results["C-SCAN"].total_head_movement


@pytest.mark.parametrize("w", WORKLOADS[:60])
def test_sweeps_move_monotonically_between_turns(w):
    """SCAN/LOOK reverse at most once; C-SCAN/C-LOOK never move against their direction
    except during the jump."""
    for name in ("SCAN", "LOOK"):
        assert simulate(w, name).direction_changes <= 1
    sign = 1 if w.direction is Direction.RIGHT else -1
    for name in ("C-SCAN", "C-LOOK"):
        for m in simulate(w, name).moves:
            if m.kind is not StepKind.JUMP and m.distance:
                assert (m.end - m.start) * sign > 0


@pytest.mark.parametrize("w", WORKLOADS[:40])
def test_sweep_totals_do_not_depend_on_arrival_order(w):
    """Only FCFS (and SSTF on ties) care about arrival order; sweeps sort the queue."""
    perms = itertools.islice(itertools.permutations(w.requests), 5)
    base = {n: simulate(w, n).total_head_movement for n in ("SCAN", "C-SCAN", "LOOK", "C-LOOK")}
    for p in perms:
        w2 = type(w)(w.head, tuple(p), w.disk_size, w.direction)
        for n, t in base.items():
            assert simulate(w2, n).total_head_movement == t


def test_look_is_optimal_when_it_starts_towards_the_nearer_extreme():
    # LOOK equals the lower bound when the first sweep heads to the closer extreme
    w = random_workload(10, 200, random.Random(1))
    lo, hi = min(w.requests + (w.head,)), max(w.requests + (w.head,))
    d = Direction.LEFT if w.head - lo <= hi - w.head else Direction.RIGHT
    w = type(w)(w.head, w.requests, w.disk_size, d)
    assert simulate(w, "LOOK").total_head_movement == lower_bound(w)
