# Architecture

This document explains how the simulator is built and why it is built that way.

## 1. Design goals

| Goal | How it is met |
|---|---|
| **Correct** | Every algorithm is measured by the same code; 478 tests, many hand-checked. |
| **Fair comparison** | Algorithms cannot add up distances themselves, so none can be measured differently. |
| **Easy to extend** | A new algorithm = one function + one registry line. Nothing else changes. |
| **Easy to read** | Small modules with one job each; type hints and docstrings everywhere. |
| **No setup** | Core uses only the Python standard library. Charts are optional. |
| **Reproducible** | Random benchmarks take a seed; `scripts/generate_outputs.py` rebuilds every result. |

## 2. Layers

![Architecture](images/architecture.png)

The same structure as a Mermaid diagram:

```mermaid
flowchart TB
    subgraph Interface
        CLI[cli.py<br/>argparse sub-commands,<br/>interactive prompts]
    end
    subgraph Input
        WL[workload.py<br/>parse text / JSON / random]
        VAL[validation.py<br/>range and type checks]
    end
    subgraph Core
        MOD[models.py<br/>Workload, Step, Move,<br/>ScheduleResult]
        ALG[algorithms.py<br/>FCFS SSTF SCAN<br/>C-SCAN LOOK C-LOOK]
        SIM[simulator.py<br/>batch engine]
        DYN[dynamic.py<br/>time-based engine]
        BEN[benchmark.py<br/>random workloads]
    end
    subgraph Output
        REP[report.py<br/>text, JSON, CSV]
        VIS[visualize.py<br/>matplotlib charts]
    end
    CLI --> WL --> VAL
    CLI --> SIM & DYN & BEN
    WL --> MOD
    SIM --> ALG
    DYN --> ALG
    BEN --> SIM
    SIM --> MOD
    CLI --> REP & VIS
```

Dependencies only point downwards/inwards: `models.py` imports nothing from the
project, `algorithms.py` imports only `models.py`, and so on. The interface layer can
be replaced (for example by a web page) without touching the core.

## 3. Data flow in batch mode

![Program flowchart](images/flowchart.png)

```mermaid
sequenceDiagram
    participant U as User
    participant C as cli.py
    participant W as workload.py
    participant S as simulator.py
    participant A as algorithm
    participant R as report.py
    U->>C: run --head 53 --queue ... --direction left
    C->>W: make_workload(...)
    W-->>C: Workload (validated)
    C->>S: compare(workload)
    loop for each of the 6 algorithms
        S->>A: algorithm(workload)
        A-->>S: list of Steps (order only)
        S->>S: turn Steps into Moves,<br/>add distances, record response
    end
    S-->>C: Comparison (6 ScheduleResults)
    C->>R: format_comparison(...)
    R-->>U: report, JSON, CSV, charts
```

## 4. The data model

![Data model](images/classes.png)

```mermaid
classDiagram
    class Workload {
        +int head
        +tuple requests
        +int disk_size
        +Direction direction
        +last_cylinder()
    }
    class Step {
        +int cylinder
        +StepKind kind
        +int request_index
    }
    class Move {
        +int start
        +int end
        +StepKind kind
        +bool counted
        +distance()
        +cost()
    }
    class ScheduleResult {
        +str algorithm
        +list~Move~ moves
        +list~int~ response
        +service_order()
        +total_head_movement()
        +average_seek()
        +max_seek()
        +direction_changes()
        +average_response()
        +max_response()
        +response_std_dev()
    }
    class StepKind {
        SERVICE
        BOUNDARY
        JUMP
    }
    Workload --> "algorithm" Step : produces
    Step --> Move : simulator measures
    ScheduleResult *-- Move
    ScheduleResult --> Workload
```

- **Workload** is immutable (`frozen=True`), so an algorithm cannot change the input by mistake.
- **Step** records *why* the head went somewhere: to serve a request, to reach a disk end
  (SCAN/C-SCAN), or to jump back (C-SCAN/C-LOOK). The jump kind is what lets the
  `--no-count-jump` switch work for both circular algorithms at once.
- **request_index** (not the cylinder) identifies each request, so duplicate requests for
  the same cylinder are tracked separately.
- **ScheduleResult** stores only the moves; every metric is a computed property, so the
  numbers can never disagree with each other.

## 5. The algorithm contract

```python
def algorithm(workload: Workload) -> list[Step]:
    ...
```

Rules every algorithm follows (enforced by `simulate()` and the tests):

1. Each request appears in exactly one `Step` with its `request_index`.
2. Every cylinder visited is inside `0 .. disk_size - 1`.
3. The function does no arithmetic on distances.

The sweep algorithms share one helper, `_sweep_plan()`, which splits the queue into
requests *on* the head, *ahead* of it (in the order met) and *behind* it, plus the near
and far disk ends. Each sweep algorithm is then a few lines:

| Algorithm | Steps produced |
|---|---|
| SCAN | same + ahead + *near end* + behind (reversed direction) |
| C-SCAN | same + ahead + *near end* + *jump to far end* + behind (same direction) |
| LOOK | same + ahead + behind (reversed direction) |
| C-LOOK | same + ahead + *jump to farthest behind* + rest of behind (same direction) |

## 6. Batch engine (`simulator.py`)

```text
pos = head; travelled = 0
for each step:
    move = Move(pos -> step.cylinder), counted unless it is a jump and jumps are off
    travelled += move.cost
    if the step serves request i: response[i] = travelled
    pos = step.cylinder
check every request was served exactly once
```

`compare()` runs this for several algorithms on the same workload and finds the winners
(ties included).

## 7. Dynamic engine (`dynamic.py`)

![Dynamic engine loop](images/dynamic.png)

Batch mode cannot show starvation because nothing new ever arrives. The dynamic engine
adds a clock:

- Moving one cylinder takes one time unit.
- A request can be chosen only after its arrival time.
- If nothing is pending, the head waits (idle) until the next arrival.
- **FCFS / SSTF** choose a target when the previous request is done and travel to it.
- **SCAN / LOOK / C-SCAN / C-LOOK** move one cylinder at a time and serve every pending
  request on the cylinder they reach, reversing (SCAN at the disk end, LOOK at the last
  request) or jumping (C-SCAN to the other end, C-LOOK to the farthest pending request).

Metrics per request: `wait = served_time - arrival_time`. Per algorithm: average, maximum,
standard deviation, and **region spread** (the disk is cut into five equal regions; spread =
best regional mean wait minus worst). A test checks that, when all requests arrive at
t = 0, the dynamic engine gives exactly the batch engine's numbers.

## 8. Error handling

| Situation | Behaviour |
|---|---|
| Bad value on the command line | `Error: <message>` on stderr, exit code 1 |
| Bad value in interactive mode | message, then the same question again |
| Unknown algorithm name | lists the valid names |
| Missing or malformed JSON file | names the file and the problem |
| matplotlib not installed | tells you to `pip install matplotlib` |
| Ctrl+C / end of input | `Cancelled.`, exit code 1 |

## 9. Complexity

`n` = number of requests.

| Algorithm | Time | Space | Why |
|---|---|---|---|
| FCFS | O(n) | O(n) | one pass |
| SSTF | O(n²) | O(n) | each of n choices scans the pending list (a balanced tree would give O(n log n)) |
| SCAN, C-SCAN, LOOK, C-LOOK | O(n log n) | O(n) | sorting dominates |
| Batch engine | O(n) | O(n) | one pass over the steps |
| Dynamic engine | O((T + n) · p) | O(n) | T = time steps, p = pending requests checked per step |

## 10. Extending

To add, for example, **N-step SCAN**:

1. Write `def nstep_scan(w: Workload) -> list[Step]` in `algorithms.py`.
2. Add `Algorithm("nstepscan", "N-SCAN", nstep_scan, "...", True)` to `ALGORITHMS`.
3. Add its hand-checked total to `tests/test_algorithms.py`.

The CLI, reports, JSON/CSV, charts and benchmarks pick it up automatically.

## 11. Quality tooling

- **pytest** with coverage (about 97%).
- **ruff** for linting and import order.
- **GitHub Actions** runs lint and tests on Python 3.11, 3.12 and 3.13 for every push
  and pull request.
