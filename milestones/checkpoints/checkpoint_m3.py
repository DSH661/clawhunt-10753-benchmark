#!/usr/bin/env python3
"""M3 checkpoint — Canvas rendering, layout, DOM contract, contrast, crosshair/overlay/volume/RSI pixels (V group)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib import run_subset

if __name__ == "__main__":
    ids = ["V%02d" % i for i in range(1, 13)]
    sys.exit(run_subset("solution/reference", ids, expect_pass=ids, title="M3 visual V01-V12"))
