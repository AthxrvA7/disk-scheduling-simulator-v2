"""Command-line interface.

    python -m disk_scheduler                      interactive mode (prompts)
    python -m disk_scheduler run  --head 53 --queue 98,183,37,122,14,124,65,67 --size 200 --direction left
    python -m disk_scheduler run  --input examples/textbook.json --plot outputs/charts
    python -m disk_scheduler run  -a sstf --explain          step-by-step reasons
    python -m disk_scheduler benchmark --runs 1000 --requests 20
    python -m disk_scheduler dynamic --input examples/starvation_dynamic.json --plot outputs/charts
    python -m disk_scheduler dynamic --runs 50 --rate 0.05
    python -m disk_scheduler list

Old-style calls without a sub-command (``--head 53 --queue ...``) still work and
mean ``run``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Callable, List, Optional

from . import __version__
from .algorithms import ALGORITHMS, get_algorithm
from .benchmark import format_benchmark, run_benchmark, write_benchmark_csv
from .report import format_comparison, format_header, write_csv, write_json
from .simulator import compare
from .validation import ValidationError
from .workload import TEXTBOOK, load_workload, make_workload, parse_queue

EXIT_OK, EXIT_INPUT_ERROR = 0, 1


# --------------------------------------------------------------------------
# argument parser
# --------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="disk_scheduler",
        description="Simulate and compare disk scheduling algorithms "
                    "(FCFS, SSTF, SCAN, C-SCAN, LOOK, C-LOOK).",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command")

    run = sub.add_parser("run", help="simulate one workload")
    src = run.add_argument_group("workload (use --input OR the four options below)")
    src.add_argument("--input", "-i", metavar="FILE",
                     help="JSON file with head, requests, disk_size, direction")
    src.add_argument("--head", type=int, default=TEXTBOOK.head, help="initial head position (default 53)")
    src.add_argument("--queue", "-q", default=",".join(map(str, TEXTBOOK.requests)),
                     help="request queue, comma separated (default: textbook example)")
    src.add_argument("--size", type=int, default=TEXTBOOK.disk_size, help="number of cylinders (default 200)")
    src.add_argument("--direction", "-d", default=TEXTBOOK.direction.value,
                     help="left (towards 0) or right (towards the end); default left")
    run.add_argument("--algorithms", "-a", metavar="LIST",
                     help="comma separated subset, e.g. fcfs,sstf,clook (default: all)")
    run.add_argument("--no-count-jump", action="store_true",
                     help="do not add the C-SCAN / C-LOOK return jump to head movement")
    run.add_argument("--summary", action="store_true", help="show only the comparison table")
    run.add_argument("--explain", action="store_true",
                     help="explain every move step by step: why the head went there")
    run.add_argument("--json", metavar="FILE", help="also save results as JSON")
    run.add_argument("--csv", metavar="FILE", help="also save the comparison as CSV")
    run.add_argument("--plot", metavar="DIR", help="save charts (PNG) into DIR (needs matplotlib)")

    bench = sub.add_parser("benchmark", help="compare algorithms over many random workloads")
    bench.add_argument("--runs", type=int, default=500, help="number of random workloads (default 500)")
    bench.add_argument("--requests", type=int, default=20, help="requests per workload (default 20)")
    bench.add_argument("--size", type=int, default=200, help="disk size (default 200)")
    bench.add_argument("--seed", type=int, default=42, help="random seed for reproducible results")
    bench.add_argument("--no-count-jump", action="store_true")
    bench.add_argument("--csv", metavar="FILE", help="save the summary as CSV")
    bench.add_argument("--plot", metavar="FILE", help="save a bar chart PNG (needs matplotlib)")

    dyn = sub.add_parser("dynamic", help="requests arrive over time (shows starvation)")
    dyn.add_argument("--input", "-i", metavar="FILE",
                     help="JSON with head, disk_size, direction and timed requests")
    dyn.add_argument("--runs", type=int, default=50,
                     help="random mode: number of random workloads to average (default 50)")
    dyn.add_argument("--requests", type=int, default=300, help="random mode: requests per workload")
    dyn.add_argument("--rate", type=float, default=0.05,
                     help="random mode: mean arrivals per time unit (default 0.05)")
    dyn.add_argument("--size", type=int, default=200, help="random mode: disk size")
    dyn.add_argument("--seed", type=int, default=42, help="random mode: random seed")
    dyn.add_argument("--no-count-jump", action="store_true")
    dyn.add_argument("--json", metavar="FILE", help="save results as JSON (file mode)")
    dyn.add_argument("--plot", metavar="DIR", help="save charts into DIR (needs matplotlib)")

    sub.add_parser("list", help="list the available algorithms")
    return parser


# --------------------------------------------------------------------------
# commands
# --------------------------------------------------------------------------
def _cmd_run(args: argparse.Namespace) -> int:
    workload = (load_workload(args.input) if args.input
                else make_workload(args.head, args.queue, args.size, args.direction))
    algos = None
    if args.algorithms:
        try:
            algos = [get_algorithm(a) for a in args.algorithms.split(",") if a.strip()]
        except KeyError as exc:
            raise ValidationError(exc.args[0]) from None
    comp = compare(workload, algos, count_jump=not args.no_count_jump)
    if args.explain:
        from .explain import explain
        print(format_header(comp))
        for r in comp.results:
            print(explain(r))
        if len(comp.results) > 1:
            print(format_comparison(comp, detailed=False).split("\n", 4)[-1])
    else:
        print(format_comparison(comp, detailed=not args.summary))

    if args.json:
        print(f"\nSaved JSON  -> {write_json(comp, args.json)}")
    if args.csv:
        print(f"Saved CSV   -> {write_csv(comp, args.csv)}")
    if args.plot:
        from .visualize import save_comparison_grid, save_seek_chart, save_totals_chart
        out = Path(args.plot)
        for r in comp.results:
            save_seek_chart(r, out / f"{r.algorithm.lower().replace('-', '')}.png")
        save_comparison_grid(comp.results, out / "all_algorithms.png")
        save_totals_chart(comp.results, out / "total_head_movement.png")
        print(f"Saved charts -> {out}/")
    return EXIT_OK


def _cmd_benchmark(args: argparse.Namespace) -> int:
    try:
        summary = run_benchmark(args.runs, args.requests, args.size, args.seed,
                                count_jump=not args.no_count_jump)
    except ValueError as exc:
        raise ValidationError(str(exc)) from None
    print(format_benchmark(summary))
    if args.csv:
        print(f"\nSaved CSV   -> {write_benchmark_csv(summary, args.csv)}")
    if args.plot:
        from .visualize import save_benchmark_chart
        print(f"Saved chart -> {save_benchmark_chart(summary, args.plot)}")
    return EXIT_OK


def _cmd_dynamic(args: argparse.Namespace) -> int:
    from .dynamic import (
        benchmark_dynamic,
        compare_dynamic,
        format_dynamic,
        format_dynamic_benchmark,
        load_dynamic,
    )
    count_jump = not args.no_count_jump
    out = Path(args.plot) if args.plot else None
    if args.input:
        results = compare_dynamic(load_dynamic(args.input), count_jump)
        print(format_dynamic(results, Path(args.input).stem))
        if args.json:
            p = Path(args.json)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({"workload": results[0].workload.to_dict(),
                                     "results": [r.to_dict() for r in results]}, indent=2),
                         encoding="utf-8")
            print(f"\nSaved JSON  -> {p}")
        if out:
            from .visualize import save_dynamic_timeline, save_dynamic_waits
            save_dynamic_timeline(results, out / "dynamic_timeline.png")
            save_dynamic_waits(results, out / "dynamic_waits.png")
            print(f"Saved charts -> {out}/")
    else:
        b = benchmark_dynamic(args.runs, args.requests, args.rate, args.size, args.seed, count_jump)
        print(format_dynamic_benchmark(b))
        if out:
            from .visualize import save_dynamic_benchmark_chart
            print(f"Saved chart -> {save_dynamic_benchmark_chart(b, out / 'dynamic_benchmark.png')}")
    return EXIT_OK


def _cmd_list(_: argparse.Namespace) -> int:
    print(f"{'Name':<8}{'Starvation-free':<17}Idea")
    for a in ALGORITHMS.values():
        print(f"{a.name:<8}{'yes' if a.starvation_free else 'NO':<17}{a.summary}")
    return EXIT_OK


# --------------------------------------------------------------------------
# interactive mode
# --------------------------------------------------------------------------
def _ask(prompt: str, default: str, check: Callable[[str], object],
         read: Callable[[str], str] = input) -> str:
    """Ask until the answer passes ``check``; Enter keeps the default."""
    while True:
        answer = read(f"{prompt} [{default}]: ").strip() or default
        try:
            check(answer)
            return answer
        except (ValueError, ValidationError) as exc:
            print(f"  ! {exc}")


def interactive(read: Callable[[str], str] = input) -> int:
    print("DISK SCHEDULING SIMULATOR - interactive mode")
    print("Press Enter to accept the [default] value.\n")

    def positive(s: str) -> None:
        if int(s) <= 0:
            raise ValueError("Must be greater than 0.")

    size = int(_ask("Disk size (cylinders)", str(TEXTBOOK.disk_size), positive, read))
    head = _ask("Initial head position", str(TEXTBOOK.head),
                lambda s: make_workload(s, [0], size), read)
    queue = _ask("Request queue (comma separated)", ",".join(map(str, TEXTBOOK.requests)),
                 lambda s: make_workload(head, parse_queue(s), size), read)
    direction = _ask("Head direction (left/right)", TEXTBOOK.direction.value,
                     lambda s: make_workload(head, queue, size, s), read)
    print()
    print(format_comparison(compare(make_workload(head, queue, size, direction))))
    return EXIT_OK


# --------------------------------------------------------------------------
# entry point
# --------------------------------------------------------------------------
def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        if not argv:
            return interactive()
        if argv[0].startswith("-") and argv[0] not in ("-h", "--help", "--version"):
            argv.insert(0, "run")  # backwards compatible: old flags mean "run"
        args = build_parser().parse_args(argv)
        handler = {"run": _cmd_run, "benchmark": _cmd_benchmark, "dynamic": _cmd_dynamic,
                   "list": _cmd_list}
        if args.command is None:
            build_parser().print_help()
            return EXIT_OK
        return handler[args.command](args)
    except ValidationError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return EXIT_INPUT_ERROR
    except RuntimeError as exc:  # e.g. matplotlib missing
        print(f"Error: {exc}", file=sys.stderr)
        return EXIT_INPUT_ERROR
    except (EOFError, KeyboardInterrupt):
        print("\nCancelled.")
        return EXIT_INPUT_ERROR


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
