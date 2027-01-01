#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""JS reference engine <-> Python oracle zero-tolerance crosscheck for #10753.

Runs solution/reference/js/{data,indicators,engine}.js under Node (no DOM) through the
same 20 Q scenarios stored in verifier/goldens.json and compares every field of every
captured snapshot and final snapshot with the Python oracle values (float equality).

Usage: python tools/crosscheck.py
Exit code 0 iff 20/20 scenarios and all captures/finals are identical.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / "verifier" / "goldens.json"
REF = ROOT / "solution" / "reference"

NODE_JS = r"""
const fs = require('fs');
const path = require('path');
const ref = process.argv[2];
const gold = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
globalThis.self = globalThis;
globalThis.MSData = require(path.join(ref, 'js', 'data.js'));
globalThis.MSInd = require(path.join(ref, 'js', 'indicators.js'));
const E = require(path.join(ref, 'js', 'engine.js'));
const out = [];
for (const chk of gold.checks) {
  const eng = new E.Engine();
  const snaps = [];
  for (const op of chk.ops) {
    const n = op[0];
    if (n === 'capture') { snaps.push(eng.snapshot()); continue; }
    if (n === 'reset') eng.reset(op[1], op[2]);
    else if (n === 'advance') eng.advance(op[1]);
    else if (n === 'loadSymbol') eng.loadSymbol(op[1]);
    else if (n === 'setTimeframe') eng.setTimeframe(op[1]);
    else if (n === 'setViewport') eng.setViewport(op[1], op[2]);
    else if (n === 'panBar') eng.panBar(op[1]);
    else if (n === 'zoomIn') eng.zoomIn();
    else if (n === 'zoomOut') eng.zoomOut();
    else if (n === 'crosshair') eng.setCrosshair(op[1]);
    else if (n === 'setOverlays') eng.setOverlays(op[1]);
    else throw new Error('unknown op ' + n);
  }
  out.push({ id: chk.id, snaps: snaps, final: eng.snapshot() });
}
process.stdout.write(JSON.stringify(out));
"""


def diff(a, b, path="snap"):
    if isinstance(a, dict) and isinstance(b, dict):
        ka, kb = set(a), set(b)
        if ka != kb:
            return "%s keys differ: extra=%s missing=%s" % (path, sorted(ka - kb), sorted(kb - ka))
        for k in sorted(ka):
            d = diff(a[k], b[k], path + "." + k)
            if d:
                return d
        return None
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return "%s length %d != %d" % (path, len(a), len(b))
        for i in range(len(a)):
            d = diff(a[i], b[i], "%s[%d]" % (path, i))
            if d:
                return d
        return None
    if isinstance(a, bool) or isinstance(b, bool):
        return None if a is b else "%s: js=%r oracle=%r" % (path, a, b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return None if float(a) == float(b) else "%s: js=%r oracle=%r" % (path, a, b)
    if a != b:
        return "%s: js=%r oracle=%r" % (path, a, b)
    return None


def main():
    gold = json.loads(GOLD.read_text(encoding="utf-8"))
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8", newline="\n") as fh:
        fh.write(NODE_JS)
        tmpjs = fh.name
    try:
        r = subprocess.run(["node", tmpjs, str(REF), str(GOLD)], capture_output=True, text=True, encoding="utf-8", timeout=180)
    finally:
        try:
            Path(tmpjs).unlink()
        except OSError:
            pass
    if r.returncode != 0:
        print("node failed:", (r.stderr or "")[-800:])
        return 2
    js = json.loads(r.stdout)
    by_id = {x["id"]: x for x in js}
    bad = 0
    snaps_total = 0
    for chk in gold["checks"]:
        cid = chk["id"]
        j = by_id.get(cid)
        if j is None:
            print("  FAIL %s missing from JS output" % cid)
            bad += 1
            continue
        msgs = []
        if len(j["snaps"]) != len(chk["expected_snaps"]):
            msgs.append("capture count %d != %d" % (len(j["snaps"]), len(chk["expected_snaps"])))
        for i, exp in enumerate(chk["expected_snaps"]):
            d = diff(j["snaps"][i] if i < len(j["snaps"]) else None, exp, "capture[%d]" % i)
            snaps_total += 1
            if d:
                msgs.append(d)
        d = diff(j["final"], chk["expected_final"], "final")
        snaps_total += 1
        if d:
            msgs.append(d)
        if msgs:
            bad += 1
            print("  FAIL %s %s | %s" % (cid, chk["title"][:40], msgs[0][:160]))
        else:
            print("  ok   %s captures=%d final=1" % (cid, len(chk["expected_snaps"])))
    print("crosscheck: %d/%d scenarios identical, %d snapshots compared, 0 diff -> %s" % (
        len(gold["checks"]) - bad, len(gold["checks"]), snaps_total, "OK" if bad == 0 else "FAIL"))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
