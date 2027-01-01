#!/usr/bin/env python3
"""M5 checkpoint — robustness/perf/offline/determinism (S group) followed by the full 52/52 reference report."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib import run_subset

if __name__ == "__main__":
    ids = ["S%02d" % i for i in range(1, 7)]
    rc = run_subset("solution/reference", ids, expect_pass=ids, title="M5 robustness S01-S06")
    if rc != 0:
        sys.exit(rc)
    sys.exit(run_subset("solution/reference", ["V", "F", "Q", "S"], expect_pass=["V", "F", "Q", "S"], title="M5 full 52/52"))
