#!/usr/bin/env python3
"""Backwards-compatible launcher: the commands from version 1 still work.

    python3 disk_scheduling.py
    python3 disk_scheduling.py --head 53 --queue 98,183,37,122,14,124,65,67 --size 200 --direction left

The real code lives in the ``disk_scheduler`` package.
"""

import sys

from disk_scheduler.cli import main

if __name__ == "__main__":
    sys.exit(main())
