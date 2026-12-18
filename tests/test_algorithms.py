"""Algorithm tests. Every expected number below was worked out by hand.

Textbook workload (Silberschatz/Galvin): head 53, disk 0-199,
queue 98, 183, 37, 122, 14, 124, 65, 67.
"""

import pytest

from disk_scheduler import ALGORITHMS, Direction, Workload, get_algorithm, simulate
from disk_scheduler.models import StepKind


def wl(head, reqs, size=200, direction="left"):
    return Workload(head, tuple(reqs), size, Direction.parse(direction))


TEXTBOOK = (98, 183, 37, 122, 14, 124, 65, 67)


# --- textbook, head moving LEFT (towards 0) --------------------------------------
# FCFS  : 45+85+146+85+108+110+59+2                       = 640
# SSTF  : 65,67,37,14,98,122,124,183 -> 12+2+30+23+84+24+2+59 = 236
# SCAN  : 53 down to 0 (53) + 0 up to 183 (183)            = 236
# C-SCAN: 53 down to 0 (53) + jump 0->199 (199) + 199->65 (134) = 386
# LOOK  : 53 down to 14 (39) + 14 up to 183 (169)          = 208
# C-LOOK: 53 down to 14 (39) + jump 14->183 (169) + 183->65 (118) = 326
@pytest.mark.parametrize("algo, total", [
    ("FCFS", 640), ("SSTF", 236), ("SCAN", 236), ("C-SCAN", 386), ("LOOK", 208), ("C-LOOK", 326),
])
def test_textbook_left_totals(algo, total):
    assert simulate(wl(53, TEXTBOOK), algo).total_head_movement == total


# --- textbook, head moving RIGHT (towards 199) -----------------------------------
# SCAN  : 53 up to 199 (146) + 199 down to 14 (185)         = 331
# C-SCAN: 53 up to 199 (146) + jump 199->0 (199) + 0->37 (37) = 382
# LOOK  : 53 up to 183 (130) + 183 down to 14 (169)         = 299
# C-LOOK: 53 up to 183 (130) + jump 183->14 (169) + 14->37 (23) = 322
@pytest.mark.parametrize("algo, total", [
    ("FCFS", 640), ("SSTF", 236), ("SCAN", 331), ("C-SCAN", 382), ("LOOK", 299), ("C-LOOK", 322),
])
def test_textbook_right_totals(algo, total):
    assert simulate(wl(53, TEXTBOOK, direction="right"), algo).total_head_movement == total


@pytest.mark.parametrize("algo, order", [
    ("FCFS", [98, 183, 37, 122, 14, 124, 65, 67]),
    ("SSTF", [65, 67, 37, 14, 98, 122, 124, 183]),
    ("SCAN", [37, 14, 65, 67, 98, 122, 124, 183]),
    ("C-SCAN", [37, 14, 183, 124, 122, 98, 67, 65]),
    ("LOOK", [37, 14, 65, 67, 98, 122, 124, 183]),
    ("C-LOOK", [37, 14, 183, 124, 122, 98, 67, 65]),
])
def test_textbook_service_order(algo, order):
    assert simulate(wl(53, TEXTBOOK), algo).service_order == order


def test_jump_not_counted():
    # C-SCAN right without the 199 jump: 146 + 37 = 183; C-LOOK: 130 + 23 = 153
    w = wl(53, TEXTBOOK, direction="right")
    assert simulate(w, "C-SCAN", count_jump=False).total_head_movement == 183
    assert simulate(w, "C-LOOK", count_jump=False).total_head_movement == 153


def test_scan_visits_disk_end_but_look_does_not():
    scan = simulate(wl(53, TEXTBOOK), "SCAN")
    look = simulate(wl(53, TEXTBOOK), "LOOK")
    assert 0 in scan.path and any(m.kind is StepKind.BOUNDARY for m in scan.moves)
    assert 0 not in look.path


# --- edge cases ----------------------------------------------------------------
def test_single_request():
    w = wl(50, [80], direction="right")
    totals = {a.name: simulate(w, a).total_head_movement for a in ALGORITHMS.values()}
    # SCAN/C-SCAN still sweep to 199 (30 + 119); the others stop at 80.
    assert totals == {"FCFS": 30, "SSTF": 30, "SCAN": 149, "C-SCAN": 149, "LOOK": 30, "C-LOOK": 30}


def test_all_requests_on_the_head_cost_nothing():
    w = wl(70, [70, 70, 70])
    for a in ALGORITHMS.values():
        r = simulate(w, a)
        assert r.service_order == [70, 70, 70]
        # SCAN/C-SCAN still head for the disk end by definition
        expected = 70 if a.key in ("scan", "cscan") else 0
        assert r.total_head_movement == expected


def test_head_at_cylinder_zero_moving_left_reverses_immediately():
    w = wl(0, [40, 10, 150], direction="left")
    assert simulate(w, "SCAN").total_head_movement == 150    # already at the end
    assert simulate(w, "LOOK").total_head_movement == 150
    assert simulate(w, "C-SCAN").service_order == [150, 40, 10]


def test_head_at_last_cylinder():
    w = wl(199, [10, 100], direction="right")
    assert simulate(w, "SCAN").total_head_movement == 189
    assert simulate(w, "C-SCAN").total_head_movement == 199 + 0 + 100  # jump 199->0, then 0->100


def test_requests_only_behind_the_head():
    # moving right but everything is to the left
    w = wl(100, [20, 60], direction="right")
    assert simulate(w, "SCAN").total_head_movement == 99 + 179     # to 199, back to 20
    assert simulate(w, "LOOK").total_head_movement == 80           # turns around at once
    assert simulate(w, "C-LOOK").service_order == [20, 60]         # jump to 20, go right


def test_duplicate_requests_are_served_separately():
    w = wl(50, [60, 60, 40])
    for a in ALGORITHMS.values():
        r = simulate(w, a)
        assert sorted(r.service_order) == [40, 60, 60]
        assert len(r.response) == 3


def test_disk_of_one_cylinder():
    w = Workload(0, (0, 0), 1, Direction.RIGHT)
    for a in ALGORITHMS.values():
        assert simulate(w, a).total_head_movement == 0


def test_cscan_request_exactly_on_far_end():
    w = wl(50, [10, 199], direction="left")
    r = simulate(w, "C-SCAN")
    assert r.service_order == [10, 199]
    assert r.total_head_movement == 50 + 199  # 50->0, jump 0->199 serves it


def test_sstf_tie_goes_to_earlier_arrival():
    assert simulate(wl(50, [60, 40]), "SSTF").service_order == [60, 40]
    assert simulate(wl(50, [40, 60]), "SSTF").service_order == [40, 60]


def test_get_algorithm_accepts_spellings():
    assert get_algorithm("c-scan").name == "C-SCAN"
    assert get_algorithm("C_LOOK").name == "C-LOOK"
    assert get_algorithm(" sstf ").name == "SSTF"
    with pytest.raises(KeyError):
        get_algorithm("elevator")


def test_registry_has_six_algorithms_and_only_sstf_can_starve():
    assert [a.name for a in ALGORITHMS.values()] == ["FCFS", "SSTF", "SCAN", "C-SCAN", "LOOK", "C-LOOK"]
    assert [a.name for a in ALGORITHMS.values() if not a.starvation_free] == ["SSTF"]
