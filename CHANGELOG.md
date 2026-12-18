# Changelog

## 2.0.0 - 2026-12-18

Restructured from a single script into a tested package.

### Added
- LOOK and C-LOOK algorithms.
- Dynamic (time-based) mode: requests arrive over time; measures average, maximum and
  standard deviation of waiting time and how evenly disk regions are served. Demonstrates
  SSTF starvation (`examples/starvation_dynamic.json`).
- Benchmarks over many seeded random workloads (`benchmark`, `dynamic --runs`).
- Metrics: longest single seek, direction reversals, response (movement until served):
  average, maximum, standard deviation.
- Charts: seek-sequence diagrams, comparison bars, head position over time.
- JSON input files; JSON and CSV export.
- `--no-count-jump` option for C-SCAN/C-LOOK.
- `--explain`: prints every move with the rule that caused it (e.g. SSTF lists the
  candidates it compared).
- `--algorithms` to run a subset; `--summary` for the table only; `list` command.
- 478 automated tests, ruff linting, GitHub Actions CI on Python 3.11-3.13.
- Documentation: architecture, algorithm guide with worked examples.

### Changed
- Code split into modules: models, algorithms, simulator, dynamic, benchmark, validation,
  workload, report, visualize, cli.
- Requests are tracked by queue position, so duplicates are counted correctly in metrics.
- Interactive mode asks again after invalid input instead of exiting.
- Errors go to stderr with exit code 1.
- The repository now holds the source directly instead of a `.zip` archive.

### Kept
- FCFS, SSTF, SCAN and C-SCAN give exactly the same results as version 1.
- `python disk_scheduling.py --head ... --queue ...` still works.

## 1.0.0

- FCFS, SSTF, SCAN and C-SCAN in a single script with CLI and interactive input.
