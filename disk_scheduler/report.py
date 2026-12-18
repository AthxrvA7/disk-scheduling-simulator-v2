"""Turns results into text tables, JSON and CSV. No calculations happen here."""

from __future__ import annotations

import csv
import json
import textwrap
from pathlib import Path
from typing import Union

from .models import ScheduleResult, StepKind
from .simulator import Comparison

WIDTH = 78
INDENT = " " * 16

METRIC_COLUMNS = [
    # (header, attribute, format)
    ("Total", "total_head_movement", "{:d}"),
    ("Avg seek", "average_seek", "{:.2f}"),
    ("Max seek", "max_seek", "{:d}"),
    ("Avg resp", "average_response", "{:.2f}"),
    ("Max resp", "max_response", "{:d}"),
    ("Resp SD", "response_std_dev", "{:.2f}"),
    ("Reversals", "direction_changes", "{:d}"),
]


def _wrap(label: str, body: str) -> str:
    return textwrap.fill(f"{label:<14}: {body}", WIDTH, subsequent_indent=INDENT)


def format_header(comp: Comparison) -> str:
    w = comp.workload
    jump = "counted" if comp.count_jump else "not counted"
    return "\n".join([
        "DISK SCHEDULING SIMULATOR",
        f"Disk size = {w.disk_size} (cylinders 0-{w.last_cylinder}) | Head = {w.head} | "
        f"Direction = {w.direction.value}",
        f"Request queue = {list(w.requests)}",
        f"C-SCAN/C-LOOK return jump: {jump}",
        "",
    ])


def format_result(result: ScheduleResult) -> str:
    """Detailed output for one algorithm: order, every move, totals."""
    parts = []
    for m in result.moves:
        tag = "" if m.kind is StepKind.SERVICE else f",{'end' if m.kind is StepKind.BOUNDARY else 'jump'}"
        if not m.counted:
            tag += ",not counted"
        parts.append(f"{m.start}->{m.end}({m.distance}{tag})")
    lines = [
        f"[{result.algorithm}]",
        _wrap("Service order", ", ".join(map(str, result.service_order))),
        _wrap("Head movement", ", ".join(parts)),
        f"Total head movement = {result.total_head_movement} | "
        f"Average seek = {result.average_seek:.2f} | "
        f"Worst wait = {result.max_response}",
        "",
    ]
    return "\n".join(lines)


def format_comparison_table(comp: Comparison) -> str:
    head = f"{'Algorithm':<10}" + "".join(f"{h:>10}" for h, _, _ in METRIC_COLUMNS)
    rows = [head, "-" * len(head)]
    for r in comp.results:
        cells = "".join(f"{fmt.format(getattr(r, attr)):>10}" for _, attr, fmt in METRIC_COLUMNS)
        rows.append(f"{r.algorithm:<10}{cells}")
    return "\n".join(rows)


LEGEND = (
    "Total = total head movement (cylinders); Avg seek = Total / requests;\n"
    "Max seek = longest single move; resp = head movement until a request is served\n"
    "(a proxy for waiting time): Avg / Max / SD. Lower SD = fairer. Reversals =\n"
    "times the arm changes direction."
)


def format_comparison(comp: Comparison, detailed: bool = True) -> str:
    out = [format_header(comp)]
    if detailed:
        out += [format_result(r) for r in comp.results]
    out += [
        "COMPARISON",
        format_comparison_table(comp),
        "",
        LEGEND,
        "",
        f"Least head movement : {' and '.join(comp.least_movement)} "
        f"(total = {min(r.total_head_movement for r in comp.results)})",
        f"Most uniform wait   : {' and '.join(comp.most_uniform)} "
        f"(response SD = {min(r.response_std_dev for r in comp.results):.2f})",
        "Note: starvation only shows up when requests keep arriving - see the 'dynamic' command.",
    ]
    return "\n".join(out)


def to_json(comp: Comparison) -> str:
    return json.dumps(comp.to_dict(), indent=2)


def write_json(comp: Comparison, path: Union[str, Path]) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(to_json(comp) + "\n", encoding="utf-8")
    return p


def write_csv(comp: Comparison, path: Union[str, Path]) -> Path:
    """One row per algorithm, ready for Excel or a report table."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["algorithm", "service_order"] + [attr for _, attr, _ in METRIC_COLUMNS])
        for r in comp.results:
            writer.writerow(
                [r.algorithm, " ".join(map(str, r.service_order))]
                + [round(getattr(r, attr), 2) for _, attr, _ in METRIC_COLUMNS]
            )
    return p
