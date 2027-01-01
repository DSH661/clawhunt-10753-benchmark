#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate verifier/goldens.json from verifier/q_scenarios.py + verifier/oracle.py.

Usage:
    python tools/gen_goldens.py            # write verifier/goldens.json
    python tools/gen_goldens.py --check    # verify existing file matches recomputation

The goldens contain ONLY values computed by the independent Python oracle
(no JS reference code is executed or imported here).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "verifier"))
import oracle  # noqa: E402
import q_scenarios  # noqa: E402

OUT = ROOT / "verifier" / "goldens.json"


def build():
    checks = []
    for sc in q_scenarios.SCENARIOS:
        ops = sc["ops"]
        snaps, eng = oracle.run_ops(q_scenarios.SEED, ops)
        cap_idx = [i for i, op in enumerate(ops) if op[0] == "capture"]
        expected_snaps = [snaps[k] for k in range(len(cap_idx))]
        final = eng.snapshot()
        checks.append({
            "id": sc["id"],
            "title": sc["title"],
            "ops": ops,
            "capture_op_indices": cap_idx,
            "expected_snaps": expected_snaps,
            "expected_final": final,
        })
    doc = {
        "format": "ms-goldens-v1",
        "task": "10753 星港行情走势数据看板 · Visual Coding 数据看板（困难 · #02028）",
        "oracle": "verifier/oracle.py（独立 Python 实现 MARKET_SPEC v1，不共享参考 JS 代码）",
        "note": "每条 Q 检查先由 verifier 用当前 oracle.py 现场重算并与本文件逐字段零容差核对（金标准完整性），再与真实无头 Chrome 中 window.__scope 的实时快照零容差比对。",
        "count": len(checks),
        "checks": checks,
    }
    return json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    text = build()
    if args.check:
        cur = OUT.read_text(encoding="utf-8") if OUT.is_file() else ""
        ok = cur == text
        print("goldens: %s (%d scenarios, %d bytes)" % ("OK" if ok else "MISMATCH", 20, len(text.encode("utf-8"))))
        sys.exit(0 if ok else 1)
    OUT.write_bytes(text.encode("utf-8"))
    print("wrote verifier/goldens.json (%d scenarios, %d bytes)" % (20, len(text.encode("utf-8"))))


if __name__ == "__main__":
    main()
