"""Regenerate everything in outputs/ from the example inputs.

    python scripts/generate_outputs.py

Each test gets a .txt file with the exact command and the program's output, so
the results in the report can be reproduced by anyone.
"""

from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from disk_scheduler.cli import main  # noqa: E402

OUT = ROOT / "outputs"

TESTS = [
    ("test1_textbook", "examples/textbook.json"),
    ("test2_single_request", "examples/single_request.json"),
    ("test3_both_sides", "examples/both_sides.json"),
    ("test4_head_at_zero", "examples/head_at_zero.json"),
    ("test5_textbook_right", "examples/textbook_right.json"),
    ("test6_large_disk", "examples/large_disk.json"),
]


def capture(args: list[str], outfile: Path) -> None:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = main(args)
    if code != 0:
        raise SystemExit(f"command failed: {args}")
    outfile.parent.mkdir(parents=True, exist_ok=True)
    outfile.write_text(f"$ python -m disk_scheduler {' '.join(args)}\n{buf.getvalue()}", encoding="utf-8")
    print(f"wrote {outfile.relative_to(ROOT)}")


def main_() -> None:
    for name, example in TESTS:
        capture(["run", "--input", example, "--json", f"outputs/json/{name}.json",
                 "--csv", f"outputs/csv/{name}.csv"], OUT / f"{name}.txt")
    capture(["run", "--input", "examples/textbook.json", "--plot", "outputs/charts/textbook", "--summary"],
            OUT / "charts" / "textbook" / "summary.txt")
    capture(["run", "--input", "examples/textbook.json", "--no-count-jump", "--summary"],
            OUT / "test1_textbook_jump_not_counted.txt")
    capture(["benchmark", "--runs", "1000", "--requests", "20", "--csv", "outputs/csv/benchmark.csv",
             "--plot", "outputs/charts/benchmark.png"], OUT / "benchmark.txt")
    capture(["dynamic", "--input", "examples/starvation_dynamic.json", "--json",
             "outputs/json/starvation_dynamic.json", "--plot", "outputs/charts/starvation"],
            OUT / "dynamic_starvation.txt")
    capture(["dynamic", "--runs", "50", "--requests", "300", "--rate", "0.05",
             "--plot", "outputs/charts"], OUT / "dynamic_benchmark.txt")


if __name__ == "__main__":
    import os
    os.chdir(ROOT)  # relative paths in the commands above are relative to the repo
    main_()
