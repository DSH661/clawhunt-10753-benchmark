#!/usr/bin/env python3
"""M0 checkpoint — baseline reproduction.
Untouched task/starter must PASS only V02 + S02 and FAIL V01 / F01 / Q01 / S01.
Also verifies generated assets, goldens and the JS<->oracle crosscheck are reproducible.
"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib import PKG, run_subset

if __name__ == "__main__":
    rc = run_subset("task/starter", ["V02", "S02", "V01", "F01", "Q01", "S01"],
                    expect_pass=["V02", "S02"], expect_fail=["V01", "F01", "Q01", "S01"], title="M0 baseline (starter)")
    if rc != 0:
        sys.exit(rc)
    py = sys.executable
    for cmd in (["tools/gen_assets.py", "--check"], ["tools/gen_goldens.py", "--check"], ["tools/crosscheck.py"]):
        r = subprocess.run([py, "-X", "utf8", os.path.join(PKG, cmd[0])] + cmd[1:], cwd=PKG, capture_output=True, text=True, encoding="utf-8", errors="replace")
        tail = (r.stdout or "").strip().splitlines()[-1] if (r.stdout or "").strip() else ""
        print("  %s -> exit=%s | %s" % (" ".join(cmd), r.returncode, tail[:140]))
        if r.returncode != 0:
            sys.exit(1)
    print("[M0 baseline (assets/goldens/crosscheck)] OK")
