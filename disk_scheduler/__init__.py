"""Disk Scheduling Simulator.

Simulates and compares the classic disk scheduling algorithms used by operating
systems: FCFS, SSTF, SCAN, C-SCAN, LOOK and C-LOOK.

Quick use from Python::

    from disk_scheduler import compare, make_workload
    result = compare(make_workload(head=53, requests=[98, 183, 37], disk_size=200))
    print(result.least_movement)
"""

__version__ = "2.0.0"

from .algorithms import ALGORITHMS, get_algorithm  # noqa: E402
from .models import Direction, ScheduleResult, Workload  # noqa: E402
from .simulator import Comparison, compare, simulate  # noqa: E402
from .validation import ValidationError  # noqa: E402
from .workload import TEXTBOOK, load_workload, make_workload  # noqa: E402

__all__ = [
    "ALGORITHMS", "Comparison", "Direction", "ScheduleResult", "TEXTBOOK", "ValidationError",
    "Workload", "compare", "get_algorithm", "load_workload", "make_workload", "simulate",
    "__version__",
]
