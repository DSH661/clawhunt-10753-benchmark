#!/usr/bin/env python3
"""M4 checkpoint — real UI interactions: selects, checkboxes, zoom/pan buttons, mouse crosshair/drag, quotes, live, persistence, legend/stats sync (F group)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib import run_subset

if __name__ == "__main__":
    ids = ["F%02d" % i for i in range(1, 15)]
    sys.exit(run_subset("solution/reference", ids, expect_pass=ids, title="M4 interactions F01-F14"))
