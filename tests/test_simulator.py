import json
import math

from disk_scheduler import Direction, Workload, compare, simulate
from disk_scheduler.report import format_comparison, to_json, write_csv

TEXTBOOK = Workload(53, (98, 183, 37, 122, 14, 124, 65, 67), 200, Direction.LEFT)


def test_average_seek_is_total_over_requests():
    r = simulate(TEXTBOOK, "FCFS")
    assert r.average_seek == 640 / 8 == 80.0
    assert r.max_seek == 146  # 183 -> 37


def test_response_is_cumulative_movement_until_served():
    r = simulate(Workload(50, (60, 40, 100), 200, Direction.RIGHT), "FCFS")
    # 50->60 (10), 60->40 (20), 40->100 (60)
    assert r.response == [10, 30, 90]
    assert r.average_response == 130 / 3
    assert r.max_response == 90
    mean = 130 / 3
    expected_sd = math.sqrt(sum((x - mean) ** 2 for x in (10, 30, 90)) / 3)
    assert math.isclose(r.response_std_dev, expected_sd)


def test_direction_changes():
    assert simulate(TEXTBOOK, "FCFS").direction_changes == 6
    assert simulate(TEXTBOOK, "SCAN").direction_changes == 1
    assert simulate(TEXTBOOK, "LOOK").direction_changes == 1
    assert simulate(TEXTBOOK, "C-SCAN").direction_changes == 2  # down, jump up, down again


def test_comparison_picks_winners_including_ties():
    comp = compare(TEXTBOOK)
    assert comp.least_movement == ["LOOK"]
    comp4 = compare(TEXTBOOK, ["fcfs", "sstf", "scan", "cscan"])
    assert comp4.least_movement == ["SSTF", "SCAN"]  # the classic tie at 236


def test_json_export_round_trips():
    data = json.loads(to_json(compare(TEXTBOOK)))
    assert data["workload"]["head"] == 53
    assert [r["total_head_movement"] for r in data["results"]] == [640, 236, 236, 386, 208, 326]


def test_csv_export(tmp_path):
    path = write_csv(compare(TEXTBOOK), tmp_path / "out" / "r.csv")
    rows = path.read_text().strip().splitlines()
    assert rows[0].startswith("algorithm,service_order,total_head_movement")
    assert len(rows) == 7


def test_text_report_mentions_every_algorithm():
    text = format_comparison(compare(TEXTBOOK))
    for name in ("FCFS", "SSTF", "SCAN", "C-SCAN", "LOOK", "C-LOOK"):
        assert f"[{name}]" in text
    assert "Least head movement : LOOK (total = 208)" in text
