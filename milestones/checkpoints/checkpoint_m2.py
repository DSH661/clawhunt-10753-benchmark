#!/usr/bin/env python3
"""M2 checkpoint — full state machine: symbol/timeframe switching, zoom/pan/viewport, crosshair, overlays, streaming, caps (Q12-Q20)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib import run_subset

if __name__ == "__main__":
    ids = ["Q%02d" % i for i in range(12, 21)]
    sys.exit(run_subset("solution/reference", ids, expect_pass=ids, title="M2 state machine Q12-Q20"))
