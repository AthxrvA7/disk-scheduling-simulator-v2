import json

import pytest

from disk_scheduler import Direction, ValidationError, Workload, simulate
from disk_scheduler.workload import from_dict, load_workload, make_workload, parse_queue


@pytest.mark.parametrize("text, expected", [
    ("98,183,37", [98, 183, 37]),
    ("98, 183, 37", [98, 183, 37]),
    ("98 183 37", [98, 183, 37]),
    (" 98,,183 ,37 ", [98, 183, 37]),
])
def test_parse_queue_formats(text, expected):
    assert parse_queue(text) == expected


def test_parse_queue_rejects_non_numbers():
    with pytest.raises(ValidationError, match="'abc'"):
        parse_queue("10,abc,20")


@pytest.mark.parametrize("head, reqs, size, direction, message", [
    (53, [], 200, "left", "must not be empty"),
    (200, [10], 200, "left", "between 0 and 199"),
    (-1, [10], 200, "left", "between 0 and 199"),
    (53, [10, 250, -5], 200, "left", r"out of range 0-199: \[250, -5\]"),
    (53, [10], 0, "left", "greater than 0"),
    (53, [10], 200, "up-ish", "left' or 'right"),
    ("5x", [10], 200, "left", "whole number"),
    (53, [1.5], 200, "left", "whole number"),
])
def test_invalid_workloads(head, reqs, size, direction, message):
    with pytest.raises(ValidationError, match=message):
        make_workload(head, reqs, size, direction)


def test_simulate_validates_hand_built_workloads():
    with pytest.raises(ValidationError):
        simulate(Workload(10, (5, 500), 200, Direction.LEFT), "FCFS")


def test_direction_aliases():
    assert Direction.parse("L") is Direction.LEFT
    assert Direction.parse("Right") is Direction.RIGHT
    assert Direction.parse("up") is Direction.RIGHT


def test_from_dict_and_file(tmp_path):
    data = {"head": 53, "requests": [98, 183], "disk_size": 200, "direction": "right"}
    assert from_dict(data).requests == (98, 183)
    p = tmp_path / "w.json"
    p.write_text(json.dumps(data))
    assert load_workload(p).direction is Direction.RIGHT


def test_file_errors(tmp_path):
    with pytest.raises(ValidationError, match="not found"):
        load_workload(tmp_path / "missing.json")
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    with pytest.raises(ValidationError, match="not valid JSON"):
        load_workload(bad)
    with pytest.raises(ValidationError, match="Missing field"):
        from_dict({"head": 1})
