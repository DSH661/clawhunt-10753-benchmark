#!/usr/bin/env python3
"""M1 checkpoint — deterministic data engine, session-aware aggregation, indicators, basic state machine (Q01-Q11)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib import run_subset

if __name__ == "__main__":
    ids = ["Q%02d" % i for i in range(1, 12)]
    sys.exit(run_subset("solution/reference", ids, expect_pass=ids, title="M1 data/indicators Q01-Q11"))
