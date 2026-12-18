import json
import subprocess
import sys
from pathlib import Path

import pytest

from disk_scheduler.cli import interactive, main

ROOT = Path(__file__).resolve().parent.parent
TEXTBOOK_ARGS = ["--head", "53", "--queue", "98,183,37,122,14,124,65,67", "--size", "200",
                 "--direction", "left"]


def test_run_command(capsys):
    assert main(["run", *TEXTBOOK_ARGS]) == 0
    out = capsys.readouterr().out
    assert "Total head movement = 640" in out
    assert "Least head movement : LOOK (total = 208)" in out


def test_old_style_flags_still_work(capsys):
    assert main(TEXTBOOK_ARGS) == 0
    assert "[C-SCAN]" in capsys.readouterr().out


def test_subset_summary_and_explain(capsys):
    assert main(["run", *TEXTBOOK_ARGS, "-a", "fcfs,c-look", "--summary"]) == 0
    out = capsys.readouterr().out
    assert "[FCFS]" not in out and "C-LOOK" in out and "SSTF" not in out
    # --explain: every move with its reason
    assert main(["run", *TEXTBOOK_ARGS, "--explain"]) == 0
    out = " ".join(capsys.readouterr().out.split())  # ignore line wrapping
    assert "[SSTF]" in out and "nearest pending: 65 (12), 67 (14), 37 (16)" in out
    assert "still travels to the disk end (0)" in out           # SCAN boundary
    assert "reverse at the last request" in out                  # LOOK turn
    assert "return jump to the other end (199)" in out           # C-SCAN
    assert "Total head movement = 208 cylinders" in out          # LOOK total
    assert main(["run", *TEXTBOOK_ARGS, "-a", "cscan", "--explain", "--no-count-jump"]) == 0
    assert "jump not counted" in capsys.readouterr().out


def test_bad_input_exits_with_code_1(capsys):
    assert main(["run", "--head", "500"]) == 1
    assert "Head position must be between 0 and 199" in capsys.readouterr().err
    assert main(["run", "-a", "bogus"]) == 1


def test_input_file_and_exports(tmp_path, capsys):
    j, c = tmp_path / "r.json", tmp_path / "r.csv"
    assert main(["run", "-i", str(ROOT / "examples" / "textbook.json"),
                 "--json", str(j), "--csv", str(c)]) == 0
    assert json.loads(j.read_text())["least_movement"] == ["LOOK"]
    assert c.exists()


def test_plots(tmp_path):
    pytest.importorskip("matplotlib")
    assert main(["run", *TEXTBOOK_ARGS, "--summary", "--plot", str(tmp_path)]) == 0
    for name in ("fcfs", "sstf", "scan", "cscan", "look", "clook", "all_algorithms",
                 "total_head_movement"):
        assert (tmp_path / f"{name}.png").stat().st_size > 1000


def test_benchmark_and_list(capsys):
    assert main(["benchmark", "--runs", "20", "--requests", "10"]) == 0
    assert "Lowest mean head movement" in capsys.readouterr().out
    assert main(["list"]) == 0
    assert "SSTF    NO" in capsys.readouterr().out
    assert main(["benchmark", "--runs", "0"]) == 1


def test_dynamic_command(tmp_path, capsys):
    assert main(["dynamic", "-i", str(ROOT / "examples" / "starvation_dynamic.json"),
                 "--json", str(tmp_path / "d.json")]) == 0
    assert "Worst cyl" in capsys.readouterr().out
    assert main(["dynamic", "--runs", "3", "--requests", "50"]) == 0


def test_interactive_mode_reprompts_on_bad_input(capsys):
    answers = iter(["", "999", "53", "1,2,abc", "", "sideways", "right"])
    assert interactive(read=lambda _prompt: next(answers)) == 0
    out = capsys.readouterr().out
    assert out.count("  ! ") == 3
    assert "Direction = right" in out


def test_launcher_script_runs():
    proc = subprocess.run([sys.executable, str(ROOT / "disk_scheduling.py"), *TEXTBOOK_ARGS],
                          capture_output=True, text=True, cwd=ROOT)
    assert proc.returncode == 0 and "Total head movement = 236" in proc.stdout


def test_module_entry_point():
    proc = subprocess.run([sys.executable, "-m", "disk_scheduler", "list"],
                          capture_output=True, text=True, cwd=ROOT)
    assert proc.returncode == 0 and "C-LOOK" in proc.stdout


def test_all_chart_and_csv_outputs(tmp_path):
    pytest.importorskip("matplotlib")
    assert main(["benchmark", "--runs", "10", "--csv", str(tmp_path / "b.csv"),
                 "--plot", str(tmp_path / "b.png")]) == 0
    assert main(["dynamic", "-i", str(ROOT / "examples" / "starvation_dynamic.json"),
                 "--plot", str(tmp_path)]) == 0
    assert main(["dynamic", "--runs", "2", "--requests", "40", "--plot", str(tmp_path)]) == 0
    for name in ("b.csv", "b.png", "dynamic_timeline.png", "dynamic_waits.png", "dynamic_benchmark.png"):
        assert (tmp_path / name).stat().st_size > 100

