"""Charts (optional: needs matplotlib, ``pip install matplotlib``).

* seek chart  - the classic textbook picture: cylinder on the x-axis, time
  (step number) going down the y-axis, one line following the head.
* comparison  - total head movement of each algorithm as bars.
* benchmark   - mean head movement and mean worst-case wait over many runs.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Union

from .models import ScheduleResult, StepKind

BLUE = "#257de0"      # the head's path / highlighted bar
GREY = "#9c9c9c"      # jumps and non-highlighted bars
TEXT = "#191919"
MUTED = "#666666"
GRID = "#e6e6e6"


def _plt():
    try:
        import matplotlib
        matplotlib.use("Agg")  # no window needed; works on servers and in CI
        import matplotlib.pyplot as plt
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise RuntimeError("Charts need matplotlib: pip install matplotlib") from exc
    plt.rcParams.update({
        "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": MUTED,
        "xtick.color": MUTED, "ytick.color": MUTED, "axes.titlecolor": TEXT,
        "axes.spines.top": False, "axes.spines.right": False,
    })
    return plt


def draw_seek_chart(result: ScheduleResult, ax, show_labels: bool = True) -> None:
    """Draw the head's path for one result onto a matplotlib Axes."""
    w = result.workload
    path = result.path
    ys = list(range(len(path)))
    for i, m in enumerate(result.moves):
        jump = m.kind is StepKind.JUMP
        ax.plot([m.start, m.end], [i, i + 1], color=GREY if jump else BLUE,
                linestyle=(0, (4, 3)) if jump else "-", linewidth=2, zorder=2)
    served_y = [i + 1 for i, m in enumerate(result.moves) if m.request_index is not None]
    served_x = [m.end for m in result.moves if m.request_index is not None]
    other_y = [i + 1 for i, m in enumerate(result.moves) if m.request_index is None]
    other_x = [m.end for m in result.moves if m.request_index is None]
    ax.scatter([w.head], [0], s=70, color=TEXT, zorder=3, label="start (head)")
    ax.scatter(served_x, served_y, s=45, color=BLUE, edgecolor="white", linewidth=1.5,
               zorder=3, label="request served")
    if other_x:
        ax.scatter(other_x, other_y, s=45, facecolor="white", edgecolor=GREY, linewidth=1.5,
                   zorder=3, label="disk end")
    if show_labels and len(path) <= 16:
        for x, y in zip(path, ys):
            ax.annotate(str(x), (x, y), textcoords="offset points", xytext=(6, -3),
                        fontsize=8, color=MUTED)
    ax.set_xlim(-0.03 * w.last_cylinder - 1, w.last_cylinder * 1.08 + 1)
    ax.set_ylim(len(path) - 0.5, -0.7)
    ax.xaxis.tick_top()
    ax.xaxis.set_label_position("top")
    ax.set_xlabel("cylinder")
    ax.set_yticks([])
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_title(f"{result.algorithm}   total = {result.total_head_movement}",
                 loc="left", fontsize=11, fontweight="bold", pad=24)


def save_seek_chart(result: ScheduleResult, path: Union[str, Path]) -> Path:
    plt = _plt()
    fig, ax = plt.subplots(figsize=(8, 4.8), dpi=150)
    draw_seek_chart(result, ax)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.02), ncol=3, frameon=False, fontsize=8)
    return _save(fig, path)


def save_comparison_grid(results: List[ScheduleResult], path: Union[str, Path]) -> Path:
    """All algorithms' seek charts side by side (2 rows x 3 columns)."""
    plt = _plt()
    cols = 3 if len(results) > 4 else 2
    rows = (len(results) + cols - 1) // cols
    fig, axes = plt.subplots(rows, cols, figsize=(5.2 * cols, 4.2 * rows), dpi=150, squeeze=False)
    for ax, r in zip(axes.flat, results):
        draw_seek_chart(r, ax, show_labels=False)
    for ax in list(axes.flat)[len(results):]:
        ax.axis("off")
    w = results[0].workload
    fig.suptitle(f"Head movement  |  head {w.head}, direction {w.direction.value}, "
                 f"{len(w.requests)} requests, disk 0-{w.last_cylinder}",
                 x=0.01, ha="left", fontsize=12, color=TEXT)
    seen = {}
    for ax in axes.flat:
        for h, lab in zip(*ax.get_legend_handles_labels()):
            seen.setdefault(lab, h)
    fig.legend(list(seen.values()), list(seen.keys()), loc="lower center", ncol=3, frameon=False, fontsize=9)
    fig.tight_layout(rect=(0, 0.04, 1, 0.95))
    return _save(fig, path)


def _bars(ax, names: List[str], values: List[float], title: str, fmt: str) -> None:
    best = min(values)
    colors = [BLUE if v == best else GREY for v in values]
    y = list(range(len(names)))
    ax.barh(y, values, color=colors, height=0.6)
    ax.set_yticks(y)
    ax.set_yticklabels(names)
    ax.invert_yaxis()
    for yi, v in zip(y, values):
        ax.annotate(fmt.format(v), (v, yi), textcoords="offset points", xytext=(4, 0),
                    va="center", fontsize=9, color=TEXT)
    ax.set_xlim(0, max(values) * 1.15)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.set_title(title, loc="left", fontsize=11, fontweight="bold")


def save_totals_chart(results: List[ScheduleResult], path: Union[str, Path]) -> Path:
    plt = _plt()
    fig, ax = plt.subplots(figsize=(7, 0.55 * len(results) + 1.2), dpi=150)
    _bars(ax, [r.algorithm for r in results], [r.total_head_movement for r in results],
          "Total head movement (cylinders) - lowest in blue", "{:.0f}")
    fig.tight_layout()
    return _save(fig, path)


def save_benchmark_chart(summary, path: Union[str, Path]) -> Path:
    plt = _plt()
    stats = list(summary.stats.values())
    names = [s.name for s in stats]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 0.55 * len(stats) + 1.6), dpi=150)
    _bars(a1, names, [s.mean_total for s in stats], "Mean total head movement", "{:.0f}")
    _bars(a2, names, [s.mean_max_response for s in stats],
          "Mean worst-case wait (max response)", "{:.0f}")
    fig.suptitle(f"{summary.runs} random workloads, {summary.n_requests} requests each, "
                 f"disk size {summary.disk_size} (lowest in blue)",
                 x=0.01, ha="left", fontsize=10, color=MUTED)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    return _save(fig, path)


def _save(fig, path: Union[str, Path]) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(p, bbox_inches="tight", facecolor="white")
    import matplotlib.pyplot as plt
    plt.close(fig)
    return p


# --------------------------------------------------------------------------
# dynamic (time-based) mode
# --------------------------------------------------------------------------
def save_dynamic_timeline(results, path: Union[str, Path]) -> Path:
    """Head position over time for each algorithm (small multiples)."""
    plt = _plt()
    cols = 3 if len(results) > 4 else 2
    rows = (len(results) + cols - 1) // cols
    fig, axes = plt.subplots(rows, cols, figsize=(5.2 * cols, 3.4 * rows), dpi=150,
                             squeeze=False, sharex=True, sharey=True)
    w = results[0].workload
    for ax, r in zip(axes.flat, results):
        tr = r.trace
        for (t0, c0, _), (t1, c1, jump) in zip(tr, tr[1:]):
            ax.plot([t0, t1], [c0, c1], color=GREY if jump else BLUE,
                    linestyle=(0, (4, 3)) if jump else "-", linewidth=1.6)
        ax.scatter([q.arrival for q in w.requests], [q.cylinder for q in w.requests],
                   s=9, color=TEXT, alpha=0.35, zorder=3, linewidth=0)
        worst = r.worst_request
        ax.scatter([worst.arrival + r.max_wait], [worst.cylinder], s=60, facecolor="white",
                   edgecolor=TEXT, linewidth=1.5, zorder=4)
        ax.set_title(f"{r.algorithm}   avg wait {r.average_wait:.0f}, max {r.max_wait}",
                     loc="left", fontsize=10, fontweight="bold")
        ax.set_ylim(-5, w.last_cylinder + 5)
        ax.grid(color=GRID, linewidth=0.8)
    for ax in list(axes.flat)[len(results):]:
        ax.axis("off")
    for ax in axes[-1]:
        ax.set_xlabel("time (1 unit = 1 cylinder of movement)")
    for ax in axes[:, 0]:
        ax.set_ylabel("cylinder")
    fig.suptitle("Head position over time. Grey dots = request arrivals; ringed dot = "
                 "longest-waiting request when served; dashed = jump",
                 x=0.01, ha="left", fontsize=10, color=MUTED)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    return _save(fig, path)


def save_dynamic_waits(results, path: Union[str, Path]) -> Path:
    plt = _plt()
    names = [r.algorithm for r in results]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 0.55 * len(results) + 1.6), dpi=150)
    _bars(a1, names, [r.average_wait for r in results], "Average wait", "{:.0f}")
    _bars(a2, names, [r.max_wait for r in results], "Maximum wait (starvation)", "{:.0f}")
    fig.suptitle("Requests arriving over time (lowest in blue; time units)",
                 x=0.01, ha="left", fontsize=10, color=MUTED)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    return _save(fig, path)


def save_dynamic_benchmark_chart(b, path: Union[str, Path]) -> Path:
    plt = _plt()
    names = list(b.means)
    # An overloaded algorithm (its queue grows without limit) would squash every other
    # bar, so it is left out of the chart and named in the subtitle instead.
    waits = sorted(b.means[n]["average_wait"] for n in names)
    median = waits[len(waits) // 2]
    dropped = [n for n in names if b.means[n]["average_wait"] > 5 * median]
    names = [n for n in names if n not in dropped]
    fig, axes = plt.subplots(1, 3, figsize=(14, 0.55 * len(names) + 1.6), dpi=150)
    _bars(axes[0], names, [b.means[n]["average_wait"] for n in names], "Mean average wait", "{:.0f}")
    _bars(axes[1], names, [b.means[n]["max_wait"] for n in names], "Mean maximum wait", "{:.0f}")
    _bars(axes[2], names, [b.means[n]["region_spread"] for n in names],
          "Region spread (uniformity)", "{:.0f}")
    fig.suptitle(f"{b.runs} random workloads, {b.n_requests} requests, Poisson arrivals at "
                 f"{b.rate}/time unit, disk size {b.disk_size} (lowest in blue)"
                 + (f".  Not shown (queue overloaded): {', '.join(dropped)} - mean wait "
                    f"{', '.join(str(round(b.means[n]['average_wait'])) for n in dropped)}"
                    if dropped else ""),
                 x=0.01, ha="left", fontsize=10, color=MUTED)
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    return _save(fig, path)
