"""Allows ``python -m disk_scheduler``."""

import sys

from .cli import main

sys.exit(main())
