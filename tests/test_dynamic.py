from pathlib import Path

import pytest

from disk_scheduler import ALGORITHMS, Direction, ValidationError, Workload, simulate
from disk_scheduler.dynamic import (
    DynamicWorkload,
    TimedRequest,
    benchmark_dynamic,
    compare_dynamic,
    dynamic_from_dict,
    load_dynamic,
    simulate_dynamic,
)

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
TEXTBOOK = (98, 183, 37, 122, 14, 124, 65, 67)


@pytest.mark.parametrize("algo", [a.key for a in ALGORITHMS.values()])
def test_all_arrivals_at_zero_matches_batch_mode(algo):
    """With every request present at t=0 the dynamic engine must agree with the
    batch engine (the textbook queue has requests on both sides of the head)."""
    dyn = DynamicWorkload(53, tuple(TimedRequest(0, c) for c in TEXTBOOK), 200, Direction.LEFT)
    batch = simulate(Workload(53, TEXTBOOK, 200, Direction.LEFT), algo)
    r = simulate_dynamic(dyn, algo)
    assert r.head_movement == batch.total_head_movement
    # waiting time == movement until served when nothing arrives later
    assert r.waits == batch.response


def test_idle_disk_waits_for_next_arrival():
    w = dynamic_from_dict({"head": 0, "disk_size": 100, "direction": "right",
                           "requests": [[0, 10], [500, 20]]})
    r = simulate_dynamic(w, "FCFS")
    assert r.served_at == [10, 510]
    assert r.waits == [10, 10]


def test_starvation_example_shows_sstf_starving_the_far_request():
    results = {r.algorithm: r for r in compare_dynamic(load_dynamic(EXAMPLES / "starvation_dynamic.json"))}
    sstf = results["SSTF"]
    assert sstf.average_wait == min(r.average_wait for r in results.values())  # best average...
    assert sstf.worst_request.cylinder == 190                                   # ...but 190 starves
    for name in ("SCAN", "C-SCAN", "LOOK", "C-LOOK"):
        assert sstf.max_wait > 2 * results[name].waits[2]  # request #2 is the one at 190


def test_cscan_is_most_uniform_under_load():
    b = benchmark_dynamic(runs=10, n_requests=200, rate=0.05, seed=7)
    spread = {name: m["region_spread"] for name, m in b.means.items()}
    assert min(spread, key=spread.get) == "C-SCAN"
    # and SSTF has a larger worst-case wait than the sweep algorithms
    assert b.means["SSTF"]["max_wait"] > b.means["SCAN"]["max_wait"]


def test_dynamic_validation():
    with pytest.raises(ValidationError):
        dynamic_from_dict({"head": 5, "disk_size": 10, "requests": [[0, 50]]})
    with pytest.raises(ValidationError):
        dynamic_from_dict({"head": 5, "disk_size": 10, "requests": [[-1, 3]]})
    with pytest.raises(ValidationError):
        dynamic_from_dict({"disk_size": 10, "requests": [[0, 3]]})
