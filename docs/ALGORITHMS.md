# Disk Scheduling Algorithms: theory and worked examples

All examples use the textbook workload (Silberschatz, Galvin & Gagne):

```text
Disk: cylinders 0-199    Head: 53    Direction: left (towards 0)
Queue (arrival order): 98, 183, 37, 122, 14, 124, 65, 67
Sorted:                14, 37, 65, 67, 98, 122, 124, 183
```

## 1. Why disk scheduling exists

Time to read a block from a hard disk:

```text
access time = seek time + rotational latency + transfer time
```

- **Seek time**: moving the arm to the right cylinder. The largest part, a few milliseconds.
- **Rotational latency**: waiting for the sector to spin under the head.
- **Transfer time**: actually reading the bits.

The OS can only control seek time, by choosing the **order** of pending requests. So we
measure algorithms by **total head movement** (in cylinders), which is proportional to
total seek time. We also care about **fairness**: no request should wait forever.

Terms used:

| Term | Meaning |
|---|---|
| Cylinder | One track position of the arm, numbered 0 to N-1 |
| Head movement | `abs(next - current)` cylinders for one move |
| Total head movement | Sum of all moves |
| Average seek | Total head movement / number of requests |
| Response / waiting time | How long a request waits until it is served |
| Starvation | A request waits indefinitely because others keep being chosen first |
| Throughput | Requests served per unit time; less movement = higher throughput |

## 2. FCFS (First Come, First Served)

Serve requests in the order they arrived.

```text
53 -> 98 -> 183 -> 37 -> 122 -> 14 -> 124 -> 65 -> 67
     45    85    146   85    108   110    59    2     = 640
```

- **+** Simple, fair in the arrival-order sense, no starvation.
- **-** Ignores where the head is. The arm zig-zags (183 to 37 to 122 to 14).
- **-** Under heavy load it cannot keep up (see dynamic results).

## 3. SSTF (Shortest Seek Time First)

Always serve the pending request closest to the head (greedy).

```text
53 -> 65 -> 67 -> 37 -> 14 -> 98 -> 122 -> 124 -> 183
     12    2    30    23    84    24    2     59     = 236
```

At 67 the pending requests are 37 (distance 30) and 98 (distance 31), so it turns back to 37.

- **+** Much less movement than FCFS; usually the lowest of all on a fixed queue.
- **-** **Starvation**: if requests keep arriving near the head, a far request can wait
  indefinitely. (Demonstrated by `examples/starvation_dynamic.json`.)
- **-** Not optimal: greedy choices can lead to a long trip later (14 to 98 = 84 above).
  LOOK does better (208) on this very input.
- Like Shortest Job First in CPU scheduling: good average, bad worst case.

## 4. SCAN (elevator algorithm)

Move in one direction serving every request on the way, go all the way to the disk
end, reverse, and serve the rest on the way back.

```text
53 -> 37 -> 14 -> [0] -> 65 -> 67 -> 98 -> 122 -> 124 -> 183
     16    23    14     65    2     31    24     2     59    = 236
Shortcut: (53 - 0) + (183 - 0) = 53 + 183 = 236
```

- **+** No starvation: every request is reached within two sweeps.
- **+** Low variance of waiting time compared with SSTF.
- **-** Travels to the disk end even when no request is there (0 above).
- **-** Requests at the middle are passed twice per round trip, the edges once, so edge
  requests wait longer on average.

## 5. C-SCAN (Circular SCAN)

Move in one direction to the disk end, **jump back to the other end** without serving
anything, and continue in the **same** direction.

```text
53 -> 37 -> 14 -> [0] => [199] -> 183 -> 124 -> 122 -> 98 -> 67 -> 65
     16    23    14   199 jump   16     59     2      24    31    2   = 386
Shortcut: 53 + 199 + (199 - 65) = 53 + 199 + 134 = 386
```

Without counting the jump (some textbooks): 386 - 199 = **187**.
Run with `--no-count-jump` to see this.

- **+** Treats the disk as circular, so **every cylinder waits about the same time**.
  The dynamic benchmark shows it: region spread 32 for C-SCAN vs 71 for SCAN.
- **-** More total movement because of the jump.

## 6. LOOK

SCAN, but reverse at the **last request** in the current direction, not at the disk end.

```text
53 -> 37 -> 14 -> 65 -> 67 -> 98 -> 122 -> 124 -> 183
     16    23    51    2     31    24     2     59     = 208
Shortcut: (53 - 14) + (183 - 14) = 39 + 169 = 208
```

- **+** All the fairness of SCAN without the useless trip to the end. Best on this input.
- **+** In the simulations it also had the lowest average and maximum waits.
- This is what real "elevator" implementations do.

## 7. C-LOOK

C-SCAN, but only go as far as the last request, then jump to the **farthest request
on the other side**.

```text
53 -> 37 -> 14 => 183 -> 124 -> 122 -> 98 -> 67 -> 65
     16    23   169 jump  59     2      24    31    2   = 326
Shortcut: (53 - 14) + (183 - 14) + (183 - 65) = 39 + 169 + 118 = 326
```

Without counting the jump: 326 - 169 = **157**.

- **+** Uniform waiting like C-SCAN, less movement.

## 8. Summary

| Algorithm | Textbook total | Starvation? | Strength | Weakness |
|---|---:|---|---|---|
| FCFS | 640 | No | simple, arrival-order fair | most movement |
| SSTF | 236 | **Yes** | low movement, low average wait | unbounded worst-case wait |
| SCAN | 236 | No | bounded wait | visits disk end needlessly |
| C-SCAN | 386 | No | most uniform wait across the disk | jump adds movement |
| LOOK | **208** | No | low movement and bounded wait | edge requests wait a little longer |
| C-LOOK | 326 | No | uniform wait, less movement than C-SCAN | jump still costs |

**Lower bound.** No algorithm can move less than
`(highest - lowest) + min(head - lowest, highest - head)` (it must reach both extremes).
For the textbook: `(183 - 14) + min(39, 130) = 169 + 39 = 208`. LOOK hits this bound
here, so 208 is optimal for this input.

## 9. Which one to use?

- **Light load**: almost any algorithm works; the queue is rarely longer than one or two.
- **Heavy load**: SCAN/LOOK family, because they avoid starvation.
- **Need predictable response everywhere on the disk**: C-SCAN / C-LOOK.
- **Lowest average movement, starvation acceptable**: SSTF (rarely used alone; real systems
  add aging or deadlines).
- **SSDs**: no moving head, so seek-based scheduling gives no benefit. Linux uses `none`
  or `mq-deadline` for SSDs, and `mq-deadline`, `bfq` or `kyber` elsewhere.

## 10. What the dynamic simulation adds

With a fixed queue nobody can starve, because nothing new arrives. The dynamic mode adds
arrival times. Findings (see `outputs/`):

1. **Starvation example**: SSTF has the best average wait (17) but the request at cylinder
   190 waits 665, about seven times longer than under any sweep algorithm.
2. **Random heavy load**: SSTF's mean maximum wait is 667 vs 376 for SCAN and 360 for LOOK.
3. **Uniformity**: C-SCAN's regional mean waits differ by only 32 time units, against 71
   for SCAN.
4. **FCFS** at the same load cannot keep up and its queue grows without limit.
