#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mutation testing for the #10753「星港行情走势数据看板」benchmark.

Each mutant re-introduces ONE defect into a copy of solution/reference (e.g. 2-decimal
rounding, EMA without SMA seeding, RSI without Wilder smoothing, VWAP without session reset,
wrong 60m bucketing, revealed=299, wrong zoom factor, unclamped crosshair, wrong localStorage key,
global y-range). The independent verifier is then run on the mutated copy; a mutant is KILLED
when every check in its expected_kill list fails.

Usage:
    python tools/mutate_tests.py [--out verifier/mutation-report.json] [--only M01,M07]
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
REF = PKG / "solution" / "reference"
VERIFIER = PKG / "verifier" / "run_verifier.py"
WORK = PKG / "verifier" / ".work" / "mut"
REPORT = PKG / "verifier" / "mutation-report.json"
EXCLUDE = {"__pycache__", ".pytest_cache", "node_modules", ".git"}

MUTANTS = [
    {
        "id": "M01", "name": "r3-rounds-2-decimals",
        "description": "r3 改为 2 位小数（floor(v*100+0.5)/100）：快照浮点精度不足，零容差失败",
        "expected_kill": ["Q01", "Q02", "F10", "S05"],
        "replacements": [{"file": "js/data.js",
                          "old": "  function r3(v) { return Math.floor(v * 1000 + 0.5) / 1000; }",
                          "new": "  function r3(v) { return Math.floor(v * 100 + 0.5) / 100; }"}],
    },
    {
        "id": "M02", "name": "ema-no-sma-seed",
        "description": "EMA 用首根收盘播种而非 SMA(n)：5/30/60 分钟与短历史场景 EMA/MACD 偏差（1 分钟 300+ 根后已收敛）",
        "expected_kill": ["Q05", "Q07", "Q16", "S05"],
        "replacements": [{"file": "js/indicators.js",
                          "old": "    var sum = 0.0;\n    for (var i = 0; i < n; i++) sum = sum + bars[i].c;\n    var val = sum / n;\n    out[n - 1] = val;",
                          "new": "    var val = bars[0].c;\n    out[n - 1] = val;"}],
    },
    {
        "id": "M03", "name": "rsi-not-wilder",
        "description": "RSI 用简单累计均值替代 Wilder 平滑：RSI 数值偏差",
        "expected_kill": ["Q01", "Q16"],
        "replacements": [{"file": "js/indicators.js",
                          "old": "        avgG = (avgG * (n - 1) + g) / n;\n        avgL = (avgL * (n - 1) + l) / n;",
                          "new": "        avgG = (avgG * (i - 1) + g) / i;\n        avgL = (avgL * (i - 1) + l) / i;"}],
    },
    {
        "id": "M04", "name": "vwap-no-session-reset",
        "description": "VWAP 不在交易时段首根（09:30/13:00）重置累计：跨时段累加偏差",
        "expected_kill": ["Q01", "Q02", "Q16"],
        "replacements": [{"file": "js/indicators.js",
                          "old": "      if (bars[i].so) { num = 0.0; den = 0.0; }",
                          "new": "      if (false && bars[i].so) { num = 0.0; den = 0.0; }"}],
    },
    {
        "id": "M05", "name": "wrong-60m-buckets",
        "description": "60 分钟周期误用 30 分钟分桶：60m barCount/聚合/指标错位",
        "expected_kill": ["Q07"],
        "replacements": [{"file": "js/data.js",
                          "old": "      var dayBucket = ((inDay / tf) | 0) + (p < MORNING ? 0 : bucketsPerDay);",
                          "new": "        var dayBucket = ((inDay / (tf === 60 ? 30 : tf)) | 0) + (p < MORNING ? 0 : bucketsPerDay);"}],
    },
    {
        "id": "M06", "name": "revealed-299",
        "description": "reset 初始 revealed 改为 299（少一根）：默认快照、视口、推进、光标全部错位",
        "expected_kill": ["F02", "F03", "F06", "F08", "Q01", "Q02", "S03", "S05"],
        "replacements": [{"file": "js/engine.js",
                          "old": "    this.revealed = 300;",
                          "new": "    this.revealed = 299;"}],
    },
    {
        "id": "M07", "name": "zoom-factor-3",
        "description": "zoomIn 视口长度改为 floor(len/3)（应为 floor(len/2)）：缩放按钮序列 F06 与 Q13/Q20 视口快照失败",
        "expected_kill": ["F06", "Q13", "Q20"],
        "replacements": [{"file": "js/engine.js",
                          "old": "    var nl = Math.max(10, Math.floor(ln / 2));",
                          "new": "    var nl = Math.max(10, Math.floor(ln / 3));"}],
    },
    {
        "id": "M08", "name": "crosshair-unclamped",
        "description": "setCrosshair 不检查越界（越界索引直接保存）：Q16 越界场景异常、F08 离开画布报错、S06 失败",
        "expected_kill": ["Q16", "F08", "S06"],
        "replacements": [{"file": "js/engine.js",
                          "old": "    this.crosshair = (idx < 0 || idx > this.bars.length - 1) ? null : idx;",
                          "new": "    this.crosshair = idx;"}],
    },
    {
        "id": "M09", "name": "localstorage-wrong-key",
        "description": "布局持久化键名改为 ms_layout（应为 ms_board_layout）：F12 失败",
        "expected_kill": ["F12"],
        "replacements": [{"file": "js/app.js",
                          "old": "  var LS_KEY = 'ms_board_layout';",
                          "new": "  var LS_KEY = 'ms_layout';"}],
    },
    {
        "id": "M10", "name": "yrange-all-bars",
        "description": "_yminmax 用全部 bars 而非当前视口：缩放/窄视口后 ymin/ymax 与 oracle 不一致",
        "expected_kill": ["Q01", "Q13", "Q15"],
        "replacements": [{"file": "js/engine.js",
                          "old": "    var f = this.viewport.first, l = this.viewport.last;",
                          "new": "    var f = 0, l = this.bars.length - 1;"}],
    },
]


def copy_ref(dst: Path):
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(REF, dst, ignore=shutil.ignore_patterns(*EXCLUDE))


def apply_mutant(m, ws: Path):
    for rep in m["replacements"]:
        p = ws / rep["file"]
        txt = p.read_text(encoding="utf-8")
        cnt = txt.count(rep["old"])
        if cnt != 1:
            raise RuntimeError("mutant %s: find string occurs %d times in %s" % (m["id"], cnt, rep["file"]))
        p.write_text(txt.replace(rep["old"], rep["new"]), encoding="utf-8", newline="\n")


def run_one(m):
    mid = m["id"]
    t0 = time.time()
    wdir = WORK / mid
    ws = wdir / "ws"
    copy_ref(ws)
    apply_mutant(m, ws)
    rep_path = wdir / "report.json"
    ev_dir = wdir / "evidence"
    cmd = [sys.executable, "-X", "utf8", str(VERIFIER), "--target", str(ws), "--out", str(rep_path),
           "--evidence", str(ev_dir), "--quiet"]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
    report = json.loads(rep_path.read_text(encoding="utf-8")) if rep_path.is_file() else None
    if not report:
        raise RuntimeError("no report for %s: %s" % (mid, (proc.stdout + proc.stderr)[-500:]))
    failed = [c["id"] for c in report["checks"] if not c["ok"]]
    missed = [x for x in m["expected_kill"] if x not in failed]
    killed = not missed
    entry = {
        "id": mid, "name": m["name"], "description": m["description"],
        "expected_kill": m["expected_kill"], "missed_kill": missed, "killed": killed,
        "passed": report["summary"]["passed"], "total": report["summary"]["total"],
        "failed_ids": failed, "elapsed_seconds": round(time.time() - t0, 1),
    }
    shutil.rmtree(ws, ignore_errors=True)
    shutil.rmtree(ev_dir, ignore_errors=True)
    return entry


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(REPORT))
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    mutants = MUTANTS
    if args.only:
        keep = set(x.strip() for x in args.only.split(",") if x.strip())
        mutants = [m for m in MUTANTS if m["id"] in keep]
    WORK.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    entries = []
    for m in mutants:
        e = run_one(m)
        entries.append(e)
        print("%s %-4s passed=%d/%d failed=%d missed=%s (%.1fs) | %s" % (
            "KILLED" if e["killed"] else "ALIVE ", e["id"], e["passed"], e["total"], len(e["failed_ids"]),
            e["missed_kill"], e["elapsed_seconds"], e["name"]))
        sys.stdout.flush()
    ok_all = all(e["killed"] for e in entries)
    doc = {
        "format": "ms-mutation-report-v1",
        "task": "10753 星港行情走势数据看板 · Visual Coding 数据看板（困难 · #02028）",
        "method": "对 solution/reference 副本逐个注入单点缺陷，运行官方 verifier/run_verifier.py；mutant 被杀死 = expected_kill 中每个检查都 FAIL。",
        "ok": ok_all,
        "summary": {"mutants": len(entries), "killed": sum(1 for e in entries if e["killed"]),
                    "elapsed_seconds": round(time.time() - t0, 1)},
        "mutants": entries,
    }
    if not args.only:
        Path(args.out).write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("mutation: %s (%d/%d killed, %.1fs)" % ("ALL KILLED" if ok_all else "SURVIVORS", doc["summary"]["killed"], len(entries), time.time() - t0))
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    sys.exit(main())
