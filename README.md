# Disk Scheduling Simulator

[![CI](https://github.com/AthxrvA7/disk-scheduling-simulator-v2/actions/workflows/ci.yml/badge.svg)](https://github.com/AthxrvA7/disk-scheduling-simulator-v2/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![Dependencies](https://img.shields.io/badge/core%20dependencies-none-brightgreen)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

A Python simulator that runs, measures and compares the six classic operating-system
**disk scheduling algorithms**: **FCFS, SSTF, SCAN, C-SCAN, LOOK and C-LOOK**, and
explains every move the disk head makes.

It answers two questions:

1. **Efficiency.** For a given queue of requests, how far does the disk head travel
   under each algorithm? (*batch mode*, the textbook exercise)
2. **Fairness.** When requests keep arriving, how long does each request wait, and
   does any request **starve**? (*dynamic mode*, time-based simulation)

The core simulator uses only the Python standard library. Charts need `matplotlib`.

![All six algorithms on the textbook example](outputs/charts/textbook/all_algorithms.png)

---

## Contents

- [Background](#background)
- [Features](#features)
- [Quick start](#quick-start)
- [Usage](#usage)
- [Step-by-step mode](#step-by-step-mode)
- [Results](#results)
- [Project structure](#project-structure)
- [Architecture](#architecture)
- [Testing](#testing)
- [Assumptions and limitations](#assumptions-and-limitations)
- [Author](#author)

---

## Background

A hard disk reads data with a head on a moving arm. Before reading, the arm must
move (**seek**) to the right **cylinder**. Seeking is the slowest part of a disk
access, and the time it takes grows with the distance moved. When many processes
send I/O requests, the operating system keeps them in a queue and decides the
order in which to serve them. A good order means less arm movement, more requests
per second, and (ideally) no request waiting forever.

| Algorithm | Idea | Can starve? |
|---|---|---|
| **FCFS** | Serve requests in arrival order. | No |
| **SSTF** | Serve the pending request nearest to the head. | **Yes** |
| **SCAN** (elevator) | Sweep to one end of the disk, reverse, sweep back. | No |
| **C-SCAN** | Sweep to the end, jump back to the other end, sweep the same way again. | No |
| **LOOK** | SCAN, but reverse at the last request instead of the disk end. | No |
| **C-LOOK** | C-SCAN, but jump only as far as the last pending request. | No |

A full explanation with worked examples is in [`docs/ALGORITHMS.md`](docs/ALGORITHMS.md).

## Features

- **Six algorithms**, each a small pure function that only decides the order.
- **One measurement engine** for all of them, so the comparison is fair.
- **Metrics**: total head movement, average seek, longest seek, direction reversals,
  and per-request response (movement until served): average, maximum, standard deviation.
- **Dynamic mode**: requests arrive over time (from a file or Poisson-random). Measures
  waiting time, worst-case wait (starvation) and how evenly the disk regions are served.
- **Benchmarks** over hundreds of random workloads with a fixed seed (reproducible).
- **Charts**: classic seek-sequence diagrams, comparison bars, head-position-over-time plots.
- **Step-by-step explanations** (`--explain`): every move with the rule that caused it.
- **Input** from command-line flags, interactive prompts or JSON files.
- **Output** as a readable report, JSON or CSV.
- **Switchable C-SCAN/C-LOOK jump accounting** (textbooks disagree whether to count it).
- **Input validation** with clear messages; interactive mode re-asks instead of crashing.
- **478 automated tests** (hand-checked textbook values + property tests on random input),
  ~97% code coverage, linted with ruff, CI on Python 3.11 to 3.13 (also tested on 3.9).

## Quick start

Requires Python 3.9 or newer.

```bash
git clone https://github.com/AthxrvA7/disk-scheduling-simulator-v2.git
cd disk-scheduling-simulator-v2

python -m disk_scheduler                 # interactive mode, press Enter for the textbook example
```

On Windows use `py` instead of `python` if `python` is not on your PATH.

Optional, for charts and tests:

```bash
pip install -r requirements-dev.txt
```

Or install it as a command:

```bash
pip install -e ".[plot]"
disk-scheduler run --input examples/textbook.json
```

## Usage

### 1. Run one workload (batch mode)

```bash
python -m disk_scheduler run --head 53 --queue 98,183,37,122,14,124,65,67 --size 200 --direction left
python -m disk_scheduler run --input examples/textbook.json
python -m disk_scheduler run -i examples/textbook.json -a sstf,scan,look --summary
python -m disk_scheduler run -i examples/textbook.json --no-count-jump
python -m disk_scheduler run -i examples/textbook.json -a sstf --explain    # why each move happened
python -m disk_scheduler run -i examples/textbook.json --json out.json --csv out.csv --plot charts/
```

A short launcher is also included: `python disk_scheduling.py --head 53 --queue ...` does the same as `run`.

Sample output (shortened):

```text
[SCAN]
Service order : 37, 14, 65, 67, 98, 122, 124, 183
Head movement : 53->37(16), 37->14(23), 14->0(14,end), 0->65(65), 65->67(2),
                67->98(31), 98->122(24), 122->124(2), 124->183(59)
Total head movement = 236 | Average seek = 29.50 | Worst wait = 236

COMPARISON
Algorithm      Total  Avg seek  Max seek  Avg resp  Max resp   Resp SD Reversals
--------------------------------------------------------------------------------
FCFS             640     80.00       146    392.25       640    214.01         6
SSTF             236     29.50        84    109.50       236     80.07         2
SCAN             236     29.50        65    129.00       236     68.40         1
C-SCAN           386     48.25       199    262.75       386    140.33         2
LOOK             208     26.00        59    108.00       208     58.34         1
C-LOOK           326     40.75       169    217.75       326    115.36         2

Least head movement : LOOK (total = 208)
```

### 2. Benchmark over many random workloads

```bash
python -m disk_scheduler benchmark --runs 1000 --requests 20 --size 200 --seed 42 --plot bench.png
```

### 3. Requests arriving over time (dynamic mode)

```bash
python -m disk_scheduler dynamic --input examples/starvation_dynamic.json --plot charts/
python -m disk_scheduler dynamic --runs 50 --requests 300 --rate 0.05 --plot charts/
```

### 4. List the algorithms

```bash
python -m disk_scheduler list
```

### Input file format

Batch mode (`examples/textbook.json`):

```json
{ "head": 53, "requests": [98, 183, 37, 122, 14, 124, 65, 67], "disk_size": 200, "direction": "left" }
```

Dynamic mode: each request has an arrival time, as `{"arrival": 5, "cylinder": 190}` or `[5, 190]`.

`direction` is `left` (towards cylinder 0) or `right` (towards the last cylinder).

## Step-by-step mode

`--explain` prints every move with the distance, the running total and the rule that caused
it, so you can follow an algorithm's decisions one at a time:

```bash
python -m disk_scheduler run -a sstf,look --explain
```

```text
[SSTF] Serve the nearest pending request next.
Start: head at 53, moving left (towards 0), disk 0-199

Step  Move          Dist   Total  Why
------------------------------------------------------------------------------
   1  53 -> 65        12      12  nearest pending: 65 (12), 67 (14), 37 (16),
                                  14 (39) +4 more
   2  65 -> 67         2      14  nearest pending: 67 (2), 37 (28), 98 (33),
                                  14 (51) +3 more
   3  67 -> 37        30      44  nearest pending: 37 (30), 98 (31), 14 (53),
                                  122 (55) +2 more
   ...
------------------------------------------------------------------------------
Total head movement = 236 cylinders = sum of the Dist column

[LOOK] SCAN that reverses at the last request.
   ...
   3  14 -> 65        51      90  no more requests to the left: reverse at the
                                  last request, now moving right (towards 199)
```

It works with any input, for example
`python -m disk_scheduler run --head 50 --queue 82,170,43,140,24,16,190 --direction right --explain`.

## Results

Everything below is produced by `python scripts/generate_outputs.py` and saved in
[`outputs/`](outputs/).

### Test cases (disk 0-199)

| # | Input | FCFS | SSTF | SCAN | C-SCAN | LOOK | C-LOOK |
|---|---|---:|---:|---:|---:|---:|---:|
| 1 | Textbook, head 53, left | 640 | 236 | 236 | 386 | **208** | 326 |
| 2 | Single request 80, head 50, right | **30** | **30** | 149 | 149 | **30** | **30** |
| 3 | Both sides of head 100, right | 230 | 230 | 278 | 388 | **220** | 290 |
| 4 | Head at 0, all ahead | 330 | **150** | 199 | 199 | **150** | **150** |
| 5 | Textbook, head 53, right | 640 | **236** | 331 | 382 | 299 | 322 |
| 6 | Disk 0-4999, clusters + duplicate | 20478 | 7528 | 7499 | 9993 | **7479** | 9973 |

Total head movement in cylinders; lowest in bold. The C-SCAN/C-LOOK return jump is counted.
Test 1 matches the hand calculation in Silberschatz, Galvin & Gagne.

### Over 1000 random workloads (20 requests each)

| Algorithm | Mean total movement | Times best |
|---|---:|---:|
| FCFS | 1332.0 | 0 |
| SSTF | **253.9** | 668 |
| SCAN | 280.0 | 68 |
| C-SCAN | 378.6 | 4 |
| LOOK | 263.4 | **735** |
| C-LOOK | 345.0 | 64 |

SSTF has the lowest average movement, LOOK is best (or tied) most often.

### Starvation (dynamic mode)

`examples/starvation_dynamic.json`: a stream of requests near cylinder 100 keeps the head
busy while two far requests (cylinders 190 and 10) wait.

![Head position over time](outputs/charts/starvation/dynamic_timeline.png)

| Algorithm | Average wait | Maximum wait | Request that waited longest |
|---|---:|---:|---:|
| SSTF | **17.2** | 665 | cylinder **190** |
| SCAN | 99.9 | 283 | 10 |
| LOOK | 82.1 | **273** | 10 |
| C-SCAN | 196.0 | 394 | 96 |

SSTF has by far the best *average* wait, but the request at cylinder 190 waits **665**
time units; every sweep algorithm serves it within about 90. That is starvation.

### Fairness under random load (50 runs, 300 requests, Poisson arrivals)

![Dynamic benchmark](outputs/charts/dynamic_benchmark.png)

- **LOOK** gives the lowest average and maximum wait.
- **SSTF**'s worst-case wait (667) is almost twice that of SCAN (376): the starvation risk.
- **C-SCAN** has a higher average wait, but every region of the disk waits almost the same
  time (region spread 32 vs 71 for SCAN). This is the textbook claim that C-SCAN gives
  a *more uniform waiting time*, now measured.
- **FCFS** cannot keep up at this load: its queue grows without limit.

## Project structure

```text
disk-scheduling-simulator-v2/
├── disk_scheduler/            the package
│   ├── models.py              data types: Workload, Step, Move, ScheduleResult
│   ├── algorithms.py          the six algorithms + registry
│   ├── simulator.py           runs algorithms, measures every move (batch mode)
│   ├── dynamic.py             time-based simulation with arrivals (dynamic mode)
│   ├── benchmark.py           many random workloads, averaged
│   ├── validation.py          input checks
│   ├── workload.py            build workloads from text, JSON or at random
│   ├── report.py              text tables, JSON and CSV export
│   ├── explain.py             step-by-step reasons for every move (--explain)
│   ├── visualize.py           charts (matplotlib, optional)
│   ├── cli.py                 command-line interface
│   └── __main__.py            enables `python -m disk_scheduler`
├── disk_scheduling.py         short launcher (same as `run`)
├── tests/                     pytest suite
├── examples/                  input files for every test case
├── outputs/                   generated results, JSON, CSV and charts
├── scripts/generate_outputs.py  regenerates outputs/
├── docs/
│   ├── ARCHITECTURE.md        design, data flow, diagrams
│   ├── ALGORITHMS.md          theory and worked examples
│   └── images/                architecture, flowchart, data model and engine diagrams
├── .github/workflows/ci.yml   tests + lint on every push
├── pyproject.toml             packaging, pytest and ruff settings
├── requirements.txt / requirements-dev.txt
├── CHANGELOG.md
└── LICENSE
```

## Architecture

![Architecture](docs/images/architecture.png)

```mermaid
flowchart LR
    A[CLI / JSON / prompts] --> B[workload.py<br/>build + validate]
    B --> C[Workload]
    C --> D[algorithms.py<br/>decide ORDER]
    D --> E[simulator.py<br/>measure every move]
    E --> F[ScheduleResult<br/>metrics]
    F --> G[report.py<br/>text / JSON / CSV]
    F --> H[visualize.py<br/>charts]
```

The key design decision: **algorithms only decide the order; one engine does all the
arithmetic.** Adding an algorithm is one function plus one line in the registry.
Details in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Testing

```bash
pip install -r requirements-dev.txt
python -m pytest --cov            # 478 tests
ruff check .                      # lint
```

The tests check:

- every textbook total and service order, worked out by hand, in both directions;
- edge cases: one request, requests on the head, head at either end, duplicates,
  one-cylinder disk, a request exactly on the far end, SSTF ties;
- properties on 300 random workloads: every request served exactly once, the head
  never leaves the disk, no algorithm beats the theoretical lower bound,
  LOOK ≤ SCAN and C-LOOK ≤ C-SCAN, sweep results do not depend on arrival order;
- the dynamic engine agrees with the batch engine when all requests arrive at t = 0;
- the starvation and uniformity results above;
- the CLI: every command, exit codes, file export, charts and interactive re-prompting.

## Assumptions and limitations

- Seek time is proportional to the distance moved; rotational latency and transfer time are ignored.
- Cylinders are numbered 0 to `disk_size - 1`. `left` means towards cylinder 0.
- SCAN and C-SCAN always travel to the disk end (textbook definition); LOOK and C-LOOK do not.
- The C-SCAN/C-LOOK return jump is counted by default; `--no-count-jump` excludes it.
- SSTF ties go to the request that arrived first.
- In dynamic mode, FCFS and SSTF pick their next request when the previous one is done
  (they do not stop for requests they pass); the sweep algorithms serve every request they pass.
- Real disks also reorder requests in their own firmware and use logical block addresses,
  so this is a model of the OS-level scheduler, not of a specific drive. SSDs have no seek
  time, which is why Linux uses simpler schedulers (`none`, `mq-deadline`) for them.

Possible extensions: N-step SCAN and FSCAN, deadline scheduling, rotational latency,
a web-based animated visualizer.

## Author

**Atharva Ingale** · [@AthxrvA7](https://github.com/AthxrvA7)

Issues and pull requests are welcome.

## References

1. Silberschatz, A., Galvin, P. B. and Gagne, G. *Operating System Concepts*, 10th ed., Wiley, ch. 11 (Mass-Storage Structure).
2. Stallings, W. *Operating Systems: Internals and Design Principles*, 9th ed., Pearson, ch. 11 (I/O Management and Disk Scheduling).
3. Tanenbaum, A. S. and Bos, H. *Modern Operating Systems*, 4th ed., Pearson, ch. 5.
4. Teorey, T. J. and Pinkerton, T. B. "A Comparative Analysis of Disk Scheduling Policies", *Communications of the ACM* 15(3), 1972.

## License

MIT, see [LICENSE](LICENSE).
