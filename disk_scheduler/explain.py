"""Step-by-step explanation of a schedule: where the head went, and WHY.

Used by ``python -m disk_scheduler run --explain``. Nothing here changes a
result; it only reads the moves the simulator produced and says, for each
one, which rule of the algorithm caused it.
"""

from __future__ import annotations

import textwrap
from typing import List

from .algorithms import get_algorithm
from .models import Direction, ScheduleResult, StepKind

WIDTH = 78
WHY_COL = 34  # where the "why" column starts


def _dir_words(sign: int, last: int) -> str:
    return "left (towards 0)" if sign < 0 else f"right (towards {last})"


def _row(step: str, move: str, dist: str, total: str, why: str) -> str:
    head = f"{step:>4}  {move:<13}{dist:>5}{total:>8}  "
    wrapped = textwrap.wrap(why, WIDTH - WHY_COL) or [""]
    lines = [head + wrapped[0]] + [" " * WHY_COL + w for w in wrapped[1:]]
    return "\n".join(lines)


def _sstf_reason(pending: List[tuple], pos: int, chosen_idx: int) -> str:
    """List the nearest candidates the greedy choice compared."""
    ranked = sorted(pending, key=lambda p: (abs(p[1] - pos), p[0]))
    shown = ", ".join(f"{c} ({abs(c - pos)})" for _, c in ranked[:4])
    more = f" +{len(ranked) - 4} more" if len(ranked) > 4 else ""
    best = abs(ranked[0][1] - pos)
    tied = [p for p in ranked if abs(p[1] - pos) == best]
    why = f"nearest pending: {shown}{more}"
    if len(tied) > 1:
        why += f"; tie at {best}, the earlier arrival wins"
    return why


def explain(result: ScheduleResult) -> str:
    w = result.workload
    algo = get_algorithm(result.algorithm)
    last = w.last_cylinder
    lower = sorted(r for r in w.requests if r < w.head)
    upper = sorted(r for r in w.requests if r > w.head)
    on_head = [r for r in w.requests if r == w.head]

    out = [
        f"[{result.algorithm}] {algo.summary}",
        f"Start: head at {w.head}, moving {_dir_words(-1 if w.direction is Direction.LEFT else 1, last)}, "
        f"disk 0-{last}",
    ]
    if algo.key not in ("fcfs", "sstf"):
        out.append(f"Below the head: {lower or 'none'}   Above the head: {upper or 'none'}"
                   + (f"   On the head: {on_head}" if on_head else ""))
    out += ["", _row("Step", "Move", "Dist", "Total", "Why"), "-" * WIDTH]

    sign = -1 if w.direction is Direction.LEFT else 1
    pending = list(enumerate(w.requests))
    total = 0
    prev_kind = None
    for n, m in enumerate(result.moves, start=1):
        total += m.cost
        move_sign = (m.end > m.start) - (m.end < m.start)

        if m.kind is StepKind.BOUNDARY:
            why = (f"no more requests going {_dir_words(sign, last).split(' ')[0]}, but "
                   f"{result.algorithm} still travels to the disk end ({m.end})")
        elif m.kind is StepKind.JUMP:
            if algo.key == "cscan":
                why = f"return jump to the other end ({m.end}); nothing is served on the way"
            else:
                way = _dir_words(sign, last).split(" ")[0]
                why = f"nothing left going {way}: jump to the farthest request ({m.end})"
            if m.request_index is not None:
                why += " and serve it"
            why += "; keep the same direction"
            if not m.counted:
                why += " (jump not counted)"
        elif m.distance == 0:
            why = "request is on the head's cylinder: costs 0"
        elif algo.key == "fcfs":
            why = f"next in arrival order (request #{m.request_index + 1})"
        elif algo.key == "sstf":
            why = _sstf_reason(pending, m.start, m.request_index)
        elif move_sign != sign and prev_kind is not StepKind.JUMP:
            old = _dir_words(sign, last).split(" ")[0]
            sign = move_sign
            new = _dir_words(sign, last)
            if prev_kind is StepKind.BOUNDARY:
                why = f"reached the disk end: reverse, now moving {new}"
            else:
                why = f"no more requests to the {old}: reverse at the last request, now moving {new}"
        else:
            why = f"next request while moving {_dir_words(sign, last).split(' ')[0]}"

        if m.request_index is not None:
            pending = [p for p in pending if p[0] != m.request_index]
        dist = f"{m.distance}" + ("*" if not m.counted else "")
        out.append(_row(str(n), f"{m.start} -> {m.end}", dist, str(total), why))
        prev_kind = m.kind

    out += [
        "-" * WIDTH,
        f"Total head movement = {result.total_head_movement} cylinders "
        f"= sum of the Dist column{' without * entries' if not result.count_jump else ''}",
        f"Average seek = {result.total_head_movement} / {len(w.requests)} requests "
        f"= {result.average_seek:.2f}",
        f"Service order: {', '.join(map(str, result.service_order))}",
        "",
    ]
    return "\n".join(out)
