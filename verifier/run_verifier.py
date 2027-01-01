#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Independent verifier for #10753「星港行情走势数据看板」(Visual Coding 数据看板 · 行情走势 · 困难).

Groups (52 checks):
  V01-V12  visual / layout / contrast / canvas pixel checks (real headless Chrome screenshots + getImageData)
  F01-F14  functional UI behaviour (real <select>/click/mouse events, DOM sync, localStorage, live streaming)
  Q01-Q20  quantitative zero-tolerance comparisons against verifier/goldens.json (independent Python oracle)
  S01-S06  smoke / runtime robustness (console errors, external requests, offline file://, determinism, perf, edge cases)

All scripted scenarios are executed inside ONE page.evaluate() call (synchronous) against window.__scope,
and end with a reset to the default state so later checks start clean.

Usage:
  python verifier/run_verifier.py --target solution/reference --out verifier/report.json
  python verifier/run_verifier.py --target task/starter     --out verifier/starter-report.json --evidence <tmp>
  python verifier/run_verifier.py --only V01,F02,Q01 --quiet
Exit code 0 iff every selected check passes.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import threading
import time
import traceback
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import oracle  # noqa: E402
import q_scenarios  # noqa: E402

EXPECTED_IDS = (
    ["V%02d" % i for i in range(1, 13)]
    + ["F%02d" % i for i in range(1, 15)]
    + ["Q%02d" % i for i in range(1, 21)]
    + ["S%02d" % i for i in range(1, 7)]
)
GROUP_TITLES = {"V": "视觉", "F": "功能", "Q": "定量（独立 Python oracle 零容差）", "S": "冒烟/运行稳健性"}

CHECK_TITLES = {
    "V01": "画布三块内部尺寸 1200×640/140/180、纵向堆叠、主画布显示宽度 ≥900px、总览截图非空",
    "V02": "1440×900 视口下无横向滚动溢出",
    "V03": "1280×720 视口下无横向溢出，三块画布均在视口宽度内且主画布显示宽度 ≥1000px",
    "V04": "DOM 契约：工具栏/统计/图例/行情列表 id 齐全、默认控件状态正确、关键数值非空",
    "V05": "文字对比度：4 个选择器 WCAG 对比度 ≥ 4.5:1",
    "V06": "十字光标（index 280）：主图竖直虚线像素 + #lg-xhair 文本 + 图例 OHLCV/指标零容差 + 截图",
    "V07": "主图非空：绘图区亮像素占比 ≥ 2% 且 5-bit 量化颜色 ≥ 12 种",
    "V08": "K 线涨跌精确颜色：涨 #E53935 ≥ 1000px、跌 #2EA043 ≥ 1000px（红涨绿跌）",
    "V09": "BOLL+MACD 覆盖层：主图 BOLL 中轨色、副图 MACD/信号/柱色、图例行显隐与值、截图",
    "V10": "量柱与 RSI：量副图涨/跌量色合计 ≥ 5000px、RSI 副图折线色 ≥ 150px、图例行显隐",
    "V11": "1920×1080 宽屏：无横向溢出、主画布不拉伸（900≤宽≤1340）、图例与行情列表可见",
    "V12": "中文标签与文案：标题、必需中文标签、6 标的名称、合成行情、window.__scope 全部存在",
    "F01": "启动：document.title 含「星港」、window.__scope 11 个方法齐全、3 块画布存在",
    "F02": "默认快照元数据：format/seed/symbol/timeframe/revealed/tickIndex/barCount/viewport/layout/day",
    "F03": "标的切换（真实 select）：BLE→HSE→XHG 时快照与 #lg-symbol/#lg-last 同步",
    "F04": "周期切换（真实 select）：5/30/60/1 分钟重聚合 barCount/视口/首尾 bar.i 精确",
    "F05": "覆盖层控件（真实点击/选择）：BOLL/MA5/MA20/MACD/关闭/RSI 行显隐与图例值",
    "F06": "缩放按钮（真实点击）：放大 60→30→15→10、缩小 10→20，视口精确",
    "F07": "平移按钮 + follow：左/右 ±10、advance(5) 保持手动视口、再左移",
    "F08": "鼠标移动十字光标：中心/右缘/左缘索引精确、图例联动、移出画布后归 null",
    "F09": "鼠标拖动平移：左拖 2 根槽位→{242,299}，右拖 3 根槽位→{239,296}",
    "F10": "行情列表 6 行与 oracle 零容差：最新/涨跌/涨跌幅/成交量文本 + up/down 样式",
    "F11": "「开始实时」：300ms 流式推进（约 1s +2..+6）、暂停冻结、继续再推进、按钮文本/active",
    "F12": "localStorage['ms_board_layout'] 持久化：HSE/30/macd/BOLL 刷新后恢复并同步控件与行显隐",
    "F13": "统计条与 dayStats：advance(1)/advance(180) 后 8 项文本与 oracle dayStats 一致、涨跌样式",
    "F14": "图例条与 legend：默认与切换 BLE 后 20 个 DOM 值与快照 legend 一致（含指标/空值）",
    "S01": "综合脚本零错误：0 console error / 0 pageerror / 0 requestfailed 且 window.__scope 可用",
    "S02": "零外部请求：加载期间全部请求均为同源静态资源（无 http(s) 外链/CDN）",
    "S03": "流式回放 60 步 + 渲染预算：revealed 360 / tickIndex 21600 / 耗时 < 3000ms + 截图",
    "S04": "file:// 离线可运行：直接打开 index.html 无异常、window.__scope 正常、默认快照正确",
    "S05": "重放确定性：两次独立加载执行同一脚本，快照逐字段相等且等于独立 Python oracle",
    "S06": "健壮性：越界光标 null、advance(0)、zoomOut 到全量 {0,299}、单根视口可快照、损坏 localStorage 恢复默认无报错",
}
for _sc in q_scenarios.SCENARIOS:
    CHECK_TITLES[_sc["id"]] = _sc["title"]

CHROME_CANDIDATES = [
    os.environ.get("CHROME_PATH") or "",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
]


def find_chrome():
    for c in CHROME_CANDIDATES:
        if c and os.path.isfile(c):
            return c
    for name in ("chrome", "google-chrome", "chromium", "msedge"):
        p = shutil.which(name)
        if p:
            return p
    return None


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


class Server:
    def __init__(self, directory: Path):
        self.directory = str(directory)
        handler = partial(QuietHandler, directory=self.directory)
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    @property
    def origin(self):
        return "http://127.0.0.1:%d" % self.port

    @property
    def url(self):
        return self.origin + "/index.html"

    def close(self):
        try:
            self.httpd.shutdown()
            self.httpd.server_close()
        except Exception:
            pass


# ------------------------------------------------------------------ helpers
def snap_diff(a, b, path="snap"):
    """Return None if equal (zero tolerance), else a short description of the first difference."""
    if isinstance(a, dict) and isinstance(b, dict):
        ka, kb = set(a.keys()), set(b.keys())
        if ka != kb:
            return "%s keys differ: extra=%s missing=%s" % (path, sorted(ka - kb), sorted(kb - ka))
        for k in sorted(ka):
            d = snap_diff(a[k], b[k], path + "." + k)
            if d:
                return d
        return None
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return "%s length %d != %d" % (path, len(a), len(b))
        for i in range(len(a)):
            d = snap_diff(a[i], b[i], "%s[%d]" % (path, i))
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


def fmt_price(v, digits=2):
    if v is None:
        return "—"
    scale = 100 if digits == 2 else 1000 if digits == 3 else 10 ** digits
    neg = v < 0
    a = -v if neg else v
    scaled = int(a * scale + 0.5)  # floor for non-negative
    ip = scaled // scale
    fp = scaled % scale
    fs = str(fp).rjust(digits, "0")
    return ("-" if neg else "") + "%d.%s" % (ip, fs)


def fmt_large(v):
    if v is None:
        return "—"
    n = int(v + 0.5)
    neg = n < 0
    return ("-" if neg else "") + "{:,}".format(abs(n))


def signed_price(v, digits=2):
    return ("+" if v >= 0 else "") + fmt_price(v, digits)


def signed_pct(v):
    return signed_price(v, 2) + "%"


def fmt_time_utc(ms):
    total_min = ms // 60000
    hh = (total_min // 60) % 24
    mm = total_min % 60
    return "%02d:%02d" % (hh, mm)


def class_of(v):
    return "up" if v > 0 else "down" if v < 0 else "flat"


def pil_stats(path):
    try:
        from PIL import Image, ImageStat
        img = Image.open(path).convert("RGB")
        gray = img.convert("L")
        std = ImageStat.Stat(gray).stddev[0]
        small = img.resize((160, 100))
        cols = small.getcolors(maxcolors=20000) or []
        return {"std": round(float(std), 2), "colors": len(cols), "size": os.path.getsize(path),
                "w": img.width, "h": img.height}
    except Exception as exc:  # pragma: no cover
        return {"std": 0.0, "colors": 0, "size": os.path.getsize(path) if os.path.exists(path) else 0, "err": str(exc)}


def shot_ok(st, min_size=6000):
    return st["size"] >= min_size and st["std"] > 5.0 and st["colors"] > 15


Q_OPS_JS = r"""(arg) => {
  const g = window.__scope;
  if (!g || typeof g !== 'object') return { error: 'window.__scope is missing' };
  const need = ['reset', 'loadSymbol', 'setTimeframe', 'advance', 'snapshot', 'setViewport', 'panBar', 'zoomIn', 'zoomOut', 'setCrosshair', 'setOverlays'];
  for (const fn of need) if (typeof g[fn] !== 'function') return { error: 'window.__scope.' + fn + ' is missing' };
  const out = [];
  try {
    for (let i = 0; i < arg.ops.length; i++) {
      const op = arg.ops[i];
      const n = op[0];
      if (n === 'capture') { out.push(g.snapshot()); continue; }
      if (n === 'reset') { if (op.length > 2) g.reset(op[1], op[2]); else g.reset(op[1]); }
      else if (n === 'advance') g.advance(op[1]);
      else if (n === 'loadSymbol') g.loadSymbol(op[1]);
      else if (n === 'setTimeframe') g.setTimeframe(op[1]);
      else if (n === 'setViewport') g.setViewport(op[1], op[2]);
      else if (n === 'panBar') g.panBar(op[1]);
      else if (n === 'zoomIn') g.zoomIn();
      else if (n === 'zoomOut') g.zoomOut();
      else if (n === 'crosshair') g.setCrosshair(op[1]);
      else if (n === 'setOverlays') g.setOverlays(op[1]);
      else return { error: 'unknown op ' + n };
    }
    const final = g.snapshot();
    try { g.reset(20260228); } catch (e) { /* ignore cleanup failure */ }
    return { snaps: out, final: final, error: null };
  } catch (e) {
    return { error: 'exception: ' + (e && e.message ? e.message : String(e)) };
  }
}"""

GEO_JS = r"""() => {
  const ids = ['cv-main', 'cv-vol', 'cv-sub'];
  const out = {};
  for (const id of ids) {
    const c = document.getElementById(id);
    if (!c || c.tagName !== 'CANVAS') { out[id] = null; continue; }
    const r = c.getBoundingClientRect();
    out[id] = { w: c.width, h: c.height, cw: r.width, ch: r.height, left: r.left, top: r.top, right: r.right, bottom: r.bottom };
  }
  return { canvases: out, sw: document.documentElement.scrollWidth, bw: document.body ? document.body.scrollWidth : 0,
           sh: document.documentElement.scrollHeight, iw: window.innerWidth, ih: window.innerHeight };
}"""

CONTRAST_JS = r"""() => {
  function parse(c) { const m = c.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*([\d.]+))?\)/); return m ? [+m[1], +m[2], +m[3], m[4] === undefined ? 1 : +m[4]] : null; }
  function bg(el) { let e = el; while (e) { const c = parse(getComputedStyle(e).backgroundColor); if (c && c[3] > 0.5) return c; e = e.parentElement; } return [11, 18, 32, 1]; }
  function lum(c) { const a = c.slice(0, 3).map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }); return 0.2126 * a[0] + 0.7152 * a[1] + 0.0722 * a[2]; }
  const out = {};
  for (const sel of ['#board-title', '.stat-label', '#lg-last', '#quote-list th']) {
    const el = document.querySelector(sel);
    if (!el) { out[sel] = null; continue; }
    const fg = parse(getComputedStyle(el).color); const b = bg(el);
    if (!fg) { out[sel] = null; continue; }
    const l1 = lum(fg), l2 = lum(b);
    out[sel] = Math.round(((Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05)) * 100) / 100;
  }
  return out;
}"""


class Runner:
    def __init__(self, page, browser, url, origin, evidence: Path, goldens, target: Path):
        self.page = page
        self.browser = browser
        self.url = url
        self.origin = origin
        self.evidence = evidence
        self.goldens = goldens
        self.target = target
        self.results = {}
        self.errs = []
        self.reqs = []
        self.loaded = False
        page.on("console", lambda m: self.errs.append("console:" + m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: self.errs.append("pageerror:" + str(e)))
        page.on("requestfailed", lambda r: self.errs.append("requestfailed:" + r.url))
        page.on("request", lambda r: self.reqs.append(r.url))

    def record(self, cid, ok, detail=""):
        self.results[cid] = {"id": cid, "group": cid[0], "title": CHECK_TITLES.get(cid, cid), "ok": bool(ok), "detail": str(detail)[:320]}

    def reload(self, clear_storage=True, clear_errors=True):
        if clear_errors:
            self.errs.clear()
            self.reqs.clear()
        if not self.loaded:
            self.page.goto(self.url, wait_until="load")
            if clear_storage:
                try:
                    self.page.evaluate("() => { try { localStorage.clear(); } catch (e) {} }")
                except Exception:
                    pass
            self.loaded = True
        else:
            if clear_storage:
                try:
                    self.page.evaluate("() => { try { localStorage.clear(); } catch (e) {} }")
                except Exception:
                    pass
            self.page.goto(self.url, wait_until="load")
        self.page.wait_for_timeout(180)
        self.wait_ready()

    def wait_ready(self, timeout=4000):
        """Wait until the page exposes window.__scope (robust to slow cold boots); pages without any <script> (starter) return immediately."""
        try:
            self.page.wait_for_function("() => (typeof window.__scope === 'object' && window.__scope !== null) || !document.querySelector('script')", timeout=timeout)
        except Exception:
            pass

    def snap(self):
        try:
            return self.page.evaluate("() => (window.__scope && typeof window.__scope.snapshot === 'function') ? window.__scope.snapshot() : null")
        except Exception:
            return None

    def shot(self, name):
        p = self.evidence / name
        self.page.screenshot(path=str(p))
        return pil_stats(p)

    def visible(self, sel):
        return self.page.evaluate(
            "(sel) => { const el = document.querySelector(sel); if (!el) return false; const cs = getComputedStyle(el); const r = el.getBoundingClientRect(); return cs.display !== 'none' && cs.visibility !== 'hidden' && r.width > 0 && r.height > 0; }",
            sel)

    def text(self, sel):
        return self.page.evaluate("(sel) => { const el = document.querySelector(sel); return el ? el.textContent : null; }", sel)

    def classes(self, sel):
        return self.page.evaluate("(sel) => { const el = document.querySelector(sel); return el ? Array.from(el.classList) : null; }", sel)

    # ================================================================ Q group
    def q_check(self, chk):
        cid = chk["id"]
        py_snaps_map, eng = oracle.run_ops(q_scenarios.SEED, chk["ops"])
        py_snaps = [py_snaps_map[i] for i in range(len(py_snaps_map))]
        py_final = eng.snapshot()
        d = snap_diff(chk["expected_snaps"], py_snaps, "goldens.captures")
        if not d:
            d = snap_diff(chk["expected_final"], py_final, "goldens.final")
        if d:
            return False, "goldens integrity mismatch vs live oracle: " + d
        res = self.page.evaluate(Q_OPS_JS, {"ops": chk["ops"]})
        if not isinstance(res, dict) or res.get("error"):
            return False, (res or {}).get("error", "no result")
        js_snaps = res.get("snaps") or []
        if len(js_snaps) != len(py_snaps):
            return False, "capture count js=%d oracle=%d" % (len(js_snaps), len(py_snaps))
        for i in range(len(js_snaps)):
            d = snap_diff(js_snaps[i], py_snaps[i], "capture[%d]" % i)
            if d:
                return False, d
        d = snap_diff(res.get("final"), py_final, "final")
        if d:
            return False, d
        f = py_final
        return True, "captures=%d final ok | bars=%d viewport=%d..%d legend.c=%s" % (
            len(js_snaps), f["barCount"], f["viewport"]["first"], f["viewport"]["last"], f["legend"]["last"]["c"])

    # ================================================================ V group
    def v01(self):
        self.reload()
        d = self.page.evaluate(GEO_JS)
        c = d["canvases"]
        miss = [k for k in ("cv-main", "cv-vol", "cv-sub") if not c.get(k)]
        if miss:
            return False, "missing canvas: " + ", ".join(miss)
        m, v, s = c["cv-main"], c["cv-vol"], c["cv-sub"]
        bad = []
        if (m["w"], m["h"]) != (1200, 640):
            bad.append("main internal %sx%s" % (m["w"], m["h"]))
        if (v["w"], v["h"]) != (1200, 140):
            bad.append("vol internal %sx%s" % (v["w"], v["h"]))
        if (s["w"], s["h"]) != (1200, 180):
            bad.append("sub internal %sx%s" % (s["w"], s["h"]))
        if m["cw"] < 900:
            bad.append("main displayed width %.1f < 900" % m["cw"])
        if m["ch"] <= 0 or abs(m["cw"] / m["ch"] - 1200.0 / 640.0) > 0.05:
            bad.append("main aspect %.3f != 1.875" % (m["cw"] / m["ch"] if m["ch"] else 0))
        if v["top"] < m["bottom"] - 1.5 or s["top"] < v["bottom"] - 1.5:
            bad.append("not stacked vertically")
        if abs(v["cw"] - m["cw"]) > 2 or abs(s["cw"] - m["cw"]) > 2:
            bad.append("widths differ")
        st = self.shot("v01-overview-1440.png")
        if not shot_ok(st):
            bad.append("overview screenshot weak: %s" % json.dumps(st))
        return (not bad), ("main %.1fx%.1f internal 1200x640 vol %.1fx%.1f sub %.1fx%.1f shot=%s" % (
            m["cw"], m["ch"], v["cw"], v["ch"], s["cw"], s["ch"], json.dumps(st))) if not bad else "; ".join(bad)

    def v02(self):
        self.reload()
        d = self.page.evaluate(GEO_JS)
        ok = d["sw"] <= d["iw"] + 1 and d["bw"] <= d["iw"] + 1
        return ok, "scrollWidth=%s bodyScrollWidth=%s innerWidth=%s at 1440x900" % (d["sw"], d["bw"], d["iw"])

    def v03(self):
        self.page.set_viewport_size({"width": 1280, "height": 720})
        try:
            self.reload()
            d = self.page.evaluate(GEO_JS)
            c = d["canvases"]
            if not all(c.get(k) for k in ("cv-main", "cv-vol", "cv-sub")):
                return False, "missing canvas"
            bad = []
            if d["sw"] > d["iw"] + 1 or d["bw"] > d["iw"] + 1:
                bad.append("horizontal overflow sw=%s bw=%s iw=%s" % (d["sw"], d["bw"], d["iw"]))
            for k in ("cv-main", "cv-vol", "cv-sub"):
                if c[k]["left"] < -1 or c[k]["right"] > d["iw"] + 1:
                    bad.append("%s out of viewport (%.1f..%.1f)" % (k, c[k]["left"], c[k]["right"]))
            if c["cv-main"]["cw"] < 1000:
                bad.append("main width %.1f < 1000" % c["cv-main"]["cw"])
            return (not bad), ("1280x720 main width %.1f right %.1f sw=%s" % (c["cv-main"]["cw"], c["cv-main"]["right"], d["sw"])) if not bad else "; ".join(bad)
        finally:
            self.page.set_viewport_size({"width": 1440, "height": 900})

    def v04(self):
        self.reload()
        d = self.page.evaluate(r"""() => {
          const ids = ['board-title','toolbar','symbol-select','tf-select','chk-ma5','chk-ma20','chk-boll','sub-select','btn-zoomin','btn-zoomout','btn-left','btn-right','btn-live','stats-panel','st-day','st-open','st-high','st-low','st-prevclose','st-vol','st-chg','st-pct','cv-main','cv-vol','cv-sub','legend','lg-symbol','lg-last','lg-change','lg-change-pct','lg-xhair','lg-sma5','lg-sma20','lg-ema12','lg-ema26','lg-rsi14','lg-macd','lg-macd-signal','lg-macd-hist','lg-boll-mid','lg-boll-up','lg-boll-down','lg-vwap','lg-open','lg-high','lg-low','lg-vol','quote-panel','quote-list'];
          const missing = ids.filter(id => !document.getElementById(id));
          const vis = (id) => { const el = document.getElementById(id); if (!el) return false; const r = el.getBoundingClientRect(); const cs = getComputedStyle(el); return r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden'; };
          const mustVis = ['board-title','toolbar','symbol-select','tf-select','sub-select','btn-zoomin','btn-zoomout','btn-left','btn-right','btn-live','stats-panel','cv-main','cv-vol','cv-sub','legend','quote-list'];
          const notVis = mustVis.filter(id => !vis(id));
          const valIds = ['st-day','st-open','st-high','st-low','st-prevclose','st-vol','st-chg','st-pct','lg-symbol','lg-last','lg-change','lg-change-pct','lg-sma5','lg-sma20','lg-ema12','lg-ema26','lg-rsi14','lg-vwap','lg-open','lg-high','lg-low','lg-vol'];
          const emptyVals = valIds.filter(id => { const t = (document.getElementById(id).textContent || '').trim(); return !t || t === '—'; });
          const rows = document.querySelectorAll('#quote-list tbody tr').length;
          const filled = Array.from(document.querySelectorAll('#quote-list tbody tr')).filter(tr => { const l = tr.querySelector('td[id$="-last"]'); return l && l.textContent.trim() && l.textContent.trim() !== '—' && /\d/.test(l.textContent); }).length;
          const symOpts = Array.from(document.querySelectorAll('#symbol-select option')).map(o => o.value);
          const tfOpts = Array.from(document.querySelectorAll('#tf-select option')).map(o => o.value);
          const subOpts = Array.from(document.querySelectorAll('#sub-select option')).map(o => o.value);
          const xh = document.getElementById('lg-xhair');
          return { missing, notVis, emptyVals, rows, filled, symOpts, tfOpts, subOpts,
            sym: document.getElementById('symbol-select').value, tf: document.getElementById('tf-select').value,
            ma5: document.getElementById('chk-ma5').checked, ma20: document.getElementById('chk-ma20').checked, boll: document.getElementById('chk-boll').checked,
            sub: document.getElementById('sub-select').value, xhairHidden: xh.classList.contains('hidden') || getComputedStyle(xh).display === 'none',
            title: document.getElementById('board-title').textContent.trim() };
        }""")
        bad = []
        if d["missing"]:
            bad.append("missing ids: " + ",".join(d["missing"][:8]))
        if d["notVis"]:
            bad.append("not visible: " + ",".join(d["notVis"]))
        if d["emptyVals"]:
            bad.append("empty values: " + ",".join(d["emptyVals"]))
        if d["rows"] != 6 or d["filled"] != 6:
            bad.append("quote rows=%s filled=%s" % (d["rows"], d["filled"]))
        if d["symOpts"] != ["XHG", "BLE", "HSE", "JGA", "QLM", "WVN"]:
            bad.append("symbol options %s" % d["symOpts"])
        if d["tfOpts"] != ["1", "5", "30", "60"]:
            bad.append("tf options %s" % d["tfOpts"])
        if d["subOpts"] != ["rsi", "macd", "off"]:
            bad.append("sub options %s" % d["subOpts"])
        if not (d["sym"] == "XHG" and d["tf"] == "1" and d["ma5"] and d["ma20"] and not d["boll"] and d["sub"] == "rsi" and d["xhairHidden"]):
            bad.append("default control state wrong: %s" % json.dumps({k: d[k] for k in ("sym", "tf", "ma5", "ma20", "boll", "sub", "xhairHidden")}))
        return (not bad), ("ids ok, rows=6 filled=6, defaults ok, title=%s" % d["title"]) if not bad else "; ".join(bad)

    def v05(self):
        self.reload()
        d = self.page.evaluate(CONTRAST_JS)
        bad = [k for k, v in d.items() if v is None or v < 4.5]
        return (not bad), (json.dumps(d, ensure_ascii=False) if not bad else "low/missing contrast: %s | %s" % (bad, json.dumps(d)))

    def v06(self):
        self.reload()
        d = self.page.evaluate(r"""() => {
          const g = window.__scope;
          if (!g || typeof g.snapshot !== 'function') return { error: 'window.__scope is missing' };
          g.reset(20260228);
          g.setCrosshair(280);
          const s = g.snapshot();
          const x = document.getElementById('cv-main').getContext('2d');
          const px = x.getImageData(64, 8, 1116, 492).data;
          let cross = 0;
          for (let i = 0; i < px.length; i += 4) { const r = px[i], gg = px[i + 1], b = px[i + 2]; if (r >= 80 && r <= 185 && gg >= 95 && gg <= 195 && b >= 145 && b <= 205 && b > r + 15) cross++; }
          const ids = ['lg-xhair','lg-symbol','lg-last','lg-change','lg-change-pct','lg-open','lg-high','lg-low','lg-vol','lg-sma5','lg-sma20','lg-ema12','lg-ema26','lg-rsi14','lg-macd','lg-macd-signal','lg-macd-hist','lg-boll-mid','lg-boll-up','lg-boll-down','lg-vwap'];
          const dom = {}; for (const id of ids) { const el = document.getElementById(id); dom[id] = el ? el.textContent : null; }
          const xh = document.getElementById('lg-xhair');
          const hidden = !xh || xh.classList.contains('hidden') || getComputedStyle(xh).display === 'none';
          const ch = s.crosshair;
          return { error: null, cross, hidden, dom, ch, legend: { last: s.legend.last, change: s.legend.change, changePct: s.legend.changePct }, symbol: s.symbol,
                   lgSymbol: document.getElementById('lg-symbol') ? document.getElementById('lg-symbol').textContent : null };
        }""")
        if d.get("error"):
            return False, d["error"]
        ch = d.get("ch")
        if not ch or ch.get("index") != 280:
            return False, "crosshair index != 280: %r" % (ch and ch.get("index"))
        bad = []
        if d["cross"] < 120:
            bad.append("crosshair pixels %d < 120" % d["cross"])
        if d["hidden"]:
            bad.append("#lg-xhair hidden")
        bar = ch["bar"]
        exp_txt_time = fmt_time_utc(bar["t"])
        xt = d["dom"].get("lg-xhair") or ""
        if "280" not in xt or "十字光标" not in xt or exp_txt_time not in xt:
            bad.append("#lg-xhair text %r lacks 280/十字光标/%s" % (xt[:60], exp_txt_time))
        dom = d["dom"]
        exp = {
            "lg-symbol": "%s · 星港综合指数" % d["symbol"],
            "lg-last": fmt_price(d["legend"]["last"]["c"], 2),
            "lg-change": signed_price(d["legend"]["change"], 2),
            "lg-change-pct": signed_pct(d["legend"]["changePct"]),
            "lg-open": fmt_price(bar["o"], 2), "lg-high": fmt_price(bar["h"], 2), "lg-low": fmt_price(bar["l"], 2), "lg-vol": fmt_large(bar["v"]),
            "lg-sma5": fmt_price(ch["sma5"], 2), "lg-sma20": fmt_price(ch["sma20"], 2),
            "lg-ema12": fmt_price(ch["ema12"], 2), "lg-ema26": fmt_price(ch["ema26"], 2),
            "lg-rsi14": fmt_price(ch["rsi14"], 2), "lg-macd": fmt_price(ch["macd"], 3),
            "lg-macd-signal": fmt_price(ch["macdSignal"], 3), "lg-macd-hist": fmt_price(ch["macdHist"], 3),
            "lg-boll-mid": fmt_price(ch["bollMid"], 2), "lg-boll-up": fmt_price(ch["bollUp"], 2), "lg-boll-down": fmt_price(ch["bollDown"], 2),
            "lg-vwap": fmt_price(ch["vwap"], 2),
        }
        for k, v in exp.items():
            if dom.get(k) != v:
                bad.append("%s=%r != %r" % (k, dom.get(k), v))
        st = self.shot("v06-crosshair-1440.png")
        if not shot_ok(st):
            bad.append("crosshair screenshot weak: %s" % json.dumps(st))
        return (not bad), ("crosshair px=%d xhair=%s legend 20/20 zero-tol shot=%s" % (d["cross"], xt[:28], json.dumps(st))) if not bad else "; ".join(bad[:6])

    def v07(self):
        self.reload()
        d = self.page.evaluate(r"""() => {
          const g = window.__scope;
          if (!g || typeof g.snapshot !== 'function') return { error: 'window.__scope is missing' };
          g.reset(20260228);
          const x = document.getElementById('cv-main').getContext('2d');
          const px = x.getImageData(64, 8, 1116, 492).data;
          let bright = 0, total = 0; const cols = new Set();
          for (let i = 0; i < px.length; i += 4) { const r = px[i], gg = px[i + 1], b = px[i + 2]; const l = 0.2126 * r + 0.7152 * gg + 0.0722 * b; total++; if (l > 45) bright++; cols.add(((r >> 3) << 10) | ((gg >> 3) << 5) | (b >> 3)); }
          return { bright, total, ratio: bright / total, colors: cols.size };
        }""")
        if d.get("error"):
            return False, d["error"]
        ok = d["ratio"] >= 0.02 and d["colors"] >= 12
        return ok, "bright=%d/%d (%.2f%%) colors=%d (need >=2%%, >=12)" % (d["bright"], d["total"], d["ratio"] * 100, d["colors"])

    def v08(self):
        self.reload()
        d = self.page.evaluate(r"""() => {
          const g = window.__scope;
          if (!g || typeof g.snapshot !== 'function') return { error: 'window.__scope is missing' };
          g.reset(20260228);
          const x = document.getElementById('cv-main').getContext('2d');
          const px = x.getImageData(64, 8, 1116, 492).data;
          let up = 0, down = 0;
          for (let i = 0; i < px.length; i += 4) { if (px[i] === 229 && px[i + 1] === 57 && px[i + 2] === 53) up++; if (px[i] === 46 && px[i + 1] === 160 && px[i + 2] === 67) down++; }
          return { up, down };
        }""")
        if d.get("error"):
            return False, d["error"]
        ok = d["up"] >= 1000 and d["down"] >= 1000
        return ok, "up(#E53935)=%d down(#2EA043)=%d (need >=1000 each)" % (d["up"], d["down"])

    def v09(self):
        self.reload()
        d = self.page.evaluate(r"""() => {
          const g = window.__scope;
          if (!g || typeof g.snapshot !== 'function') return { error: 'window.__scope is missing' };
          g.reset(20260228);
          g.advance(120);
          const s = g.setOverlays({ boll: true, sub: 'macd' });
          const count = (id, r, gg, b) => { const c = document.getElementById(id); if (!c) return -1; const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 0; i < d.length; i += 4) { if (d[i] === r && d[i + 1] === gg && d[i + 2] === b) n++; } return n; };
          const vis = (id) => { const el = document.getElementById(id); if (!el) return false; const cs = getComputedStyle(el); const r = el.getBoundingClientRect(); return cs.display !== 'none' && r.height > 0; };
          return { error: null, bollMid: count('cv-main', 167, 139, 250), macd: count('cv-sub', 244, 114, 182), signal: count('cv-sub', 56, 189, 248),
            histUp: count('cv-sub', 193, 84, 72), histDown: count('cv-sub', 78, 154, 99),
            rMacd: vis('r-macd'), rRsi: vis('r-rsi14'), rBollMid: vis('r-boll-mid'), rBollUp: vis('r-boll-up'), rSma5: vis('r-sma5'),
            lgMacd: document.getElementById('lg-macd').textContent, lgBollMid: document.getElementById('lg-boll-mid').textContent,
            legend: { macd: s.legend.macd, bollMid: s.legend.bollMid } };
        }""")
        if d.get("error"):
            return False, d["error"]
        bad = []
        if d["bollMid"] < 150:
            bad.append("bollMid px %d < 150" % d["bollMid"])
        if d["macd"] < 200:
            bad.append("macd px %d < 200" % d["macd"])
        if d["signal"] < 200:
            bad.append("signal px %d < 200" % d["signal"])
        if d["histUp"] + d["histDown"] < 200:
            bad.append("hist px %d < 200" % (d["histUp"] + d["histDown"]))
        if not (d["rMacd"] and d["rBollMid"] and d["rBollUp"] and not d["rRsi"] and d["rSma5"]):
            bad.append("row visibility boll/macd wrong: %s" % json.dumps({k: d[k] for k in ("rMacd", "rRsi", "rBollMid", "rBollUp", "rSma5")}))
        if d["lgMacd"] != fmt_price(d["legend"]["macd"], 3):
            bad.append("lg-macd %r != %r" % (d["lgMacd"], fmt_price(d["legend"]["macd"], 3)))
        if d["lgBollMid"] != fmt_price(d["legend"]["bollMid"], 2):
            bad.append("lg-boll-mid %r != %r" % (d["lgBollMid"], fmt_price(d["legend"]["bollMid"], 2)))
        st = self.shot("v09-macd-boll-1440.png")
        if not shot_ok(st):
            bad.append("macd/boll screenshot weak: %s" % json.dumps(st))
        return (not bad), ("bollMid=%d macd=%d signal=%d hist=%d rows ok shot=%s" % (
            d["bollMid"], d["macd"], d["signal"], d["histUp"] + d["histDown"], json.dumps(st))) if not bad else "; ".join(bad)

    def v10(self):
        self.reload()
        d = self.page.evaluate(r"""() => {
          const g = window.__scope;
          if (!g || typeof g.snapshot !== 'function') return { error: 'window.__scope is missing' };
          g.reset(20260228);
          const count = (id, pairs, x0, y0, x1, y1) => { const c = document.getElementById(id); if (!c) return -1; const d = c.getContext('2d').getImageData(x0, y0, x1 - x0, y1 - y0).data; let n = 0; for (let i = 0; i < d.length; i += 4) { for (const p of pairs) if (d[i] === p[0] && d[i + 1] === p[1] && d[i + 2] === p[2]) { n++; break; } } return n; };
          const vis = (id) => { const el = document.getElementById(id); if (!el) return false; const cs = getComputedStyle(el); return cs.display !== 'none' && el.getBoundingClientRect().height > 0; };
          return { error: null, volUp: count('cv-vol', [[193, 84, 72]], 64, 10, 1180, 130), volDown: count('cv-vol', [[78, 154, 99]], 64, 10, 1180, 130),
            rsi: count('cv-sub', [[244, 114, 182]], 64, 8, 1180, 160), rRsi: vis('r-rsi14'), rMacd: vis('r-macd') };
        }""")
        if d.get("error"):
            return False, d["error"]
        vol = d["volUp"] + d["volDown"]
        bad = []
        if vol < 5000:
            bad.append("volume color px %d < 5000" % vol)
        if d["rsi"] < 150:
            bad.append("rsi color px %d < 150" % d["rsi"])
        if not (d["rRsi"] and not d["rMacd"]):
            bad.append("row visibility rsi/macd wrong rRsi=%s rMacd=%s" % (d["rRsi"], d["rMacd"]))
        return (not bad), "volUp=%d volDown=%d rsi=%d rows rsi visible/macd hidden" % (d["volUp"], d["volDown"], d["rsi"]) if not bad else "; ".join(bad)

    def v11(self):
        self.page.set_viewport_size({"width": 1920, "height": 1080})
        try:
            self.reload()
            d = self.page.evaluate(r"""() => {
              const c = document.getElementById('cv-main'); if (!c) return { error: 'missing cv-main' };
              const r = c.getBoundingClientRect();
              const vis = (sel) => { const el = document.querySelector(sel); if (!el) return false; const cs = getComputedStyle(el); const b = el.getBoundingClientRect(); return cs.display !== 'none' && b.width > 0 && b.height > 0 && b.left >= -1 && b.right <= window.innerWidth + 1; };
              return { error: null, sw: document.documentElement.scrollWidth, iw: window.innerWidth, cw: r.width, left: r.left, right: r.right,
                       legend: vis('#legend'), quote: vis('#quote-panel'), internalW: c.width };
            }""")
            if d.get("error"):
                return False, d["error"]
            bad = []
            if d["sw"] > d["iw"] + 1:
                bad.append("horizontal overflow %s > %s" % (d["sw"], d["iw"]))
            if not (900 <= d["cw"] <= 1340):
                bad.append("main width %.1f outside [900,1340]" % d["cw"])
            if d["left"] < -1 or d["right"] > d["iw"] + 1:
                bad.append("canvas out of viewport %.1f..%.1f" % (d["left"], d["right"]))
            if d["internalW"] != 1200:
                bad.append("internal width changed to %s" % d["internalW"])
            if not (d["legend"] and d["quote"]):
                bad.append("legend/quote not visible within 1920 viewport")
            return (not bad), ("1920x1080 main width %.1f sw=%s legend+quote visible" % (d["cw"], d["sw"])) if not bad else "; ".join(bad)
        finally:
            self.page.set_viewport_size({"width": 1440, "height": 900})

    def v12(self):
        self.reload()
        d = self.page.evaluate(r"""() => {
          const txt = document.body.innerText || '';
          const footer = document.querySelector('footer') ? document.querySelector('footer').innerText : '';
          const need = ['标的','周期','副图','MA5','MA20','BOLL','RSI(14)','MACD','行情列表','最新','涨跌幅','成交量',
                        '星港综合指数','蓝湾科技','红杉能源','金谷农业','青林制造','万维网络'];
          const miss = need.filter(k => txt.indexOf(k) < 0);
          return { title: document.title, miss, footer, hasSynth: footer.indexOf('合成行情') >= 0 || txt.indexOf('合成行情') >= 0, hasScope: txt.indexOf('window.__scope') >= 0 };
        }""")
        bad = []
        if "星港" not in d["title"]:
            bad.append("title %r lacks 星港" % d["title"])
        if d["miss"]:
            bad.append("missing labels: " + ",".join(d["miss"]))
        if not d["hasSynth"]:
            bad.append("missing 合成行情")
        if not d["hasScope"]:
            bad.append("missing window.__scope mention")
        return (not bad), ("title=%r labels 18/18 footer ok" % d["title"]) if not bad else "; ".join(bad)

    # ================================================================ F group
    def f01(self):
        self.reload()
        d = self.page.evaluate(r"""() => {
          const g = window.__scope;
          const need = ['reset','loadSymbol','setTimeframe','advance','snapshot','setViewport','panBar','zoomIn','zoomOut','setCrosshair','setOverlays'];
          return { title: document.title, scopeType: typeof g, missing: g ? need.filter(f => typeof g[f] !== 'function') : need,
                   canvases: ['cv-main','cv-vol','cv-sub'].filter(id => { const c = document.getElementById(id); return c && c.tagName === 'CANVAS'; }).length };
        }""")
        ok = ("星港" in d["title"]) and d["scopeType"] == "object" and not d["missing"] and d["canvases"] == 3
        return ok, "title=%r scope=%s missing=%s canvases=%d" % (d["title"], d["scopeType"], d["missing"], d["canvases"])

    def f02(self):
        self.reload()
        s = self.snap()
        if not s:
            return False, "window.__scope.snapshot() unavailable"
        exp = {"format": "ms-snapshot-v1", "seed": 20260228, "symbol": "XHG", "timeframe": "1", "revealedBars": 300,
               "tickIndex": 18000, "totalBars": 2520, "barCount": 300, "viewport": {"first": 240, "last": 299}}
        bad = [k for k, v in exp.items() if s.get(k) != v]
        if len(s.get("bars", [])) != 60:
            bad.append("len(bars)=%d" % len(s.get("bars", [])))
        if s.get("legend", {}).get("last", {}).get("i") != 299:
            bad.append("legend.last.i=%r" % s.get("legend", {}).get("last", {}).get("i"))
        if s.get("dayStats", {}).get("day") != 1:
            bad.append("dayStats.day=%r" % s.get("dayStats", {}).get("day"))
        lay = s.get("layout", {}).get("main", {}).get("plot")
        if lay != {"left": 64, "top": 8, "width": 1116, "height": 492}:
            bad.append("layout.main.plot=%r" % (lay,))
        return (not bad), ("seed=%s symbol=%s tf=%s revealed=%s bars=%s viewport=%s day=%s" % (
            s.get("seed"), s.get("symbol"), s.get("timeframe"), s.get("revealedBars"), s.get("barCount"), s.get("viewport"), s.get("dayStats", {}).get("day"))) if not bad else "; ".join(bad)

    def f03(self):
        self.reload()
        out = []
        for code, name in (("BLE", "蓝湾科技"), ("HSE", "红杉能源"), ("XHG", "星港综合指数")):
            self.page.select_option("#symbol-select", code)
            self.page.wait_for_timeout(80)
            s = self.snap()
            dom = self.page.evaluate("() => ({ sym: document.getElementById('lg-symbol').textContent, last: document.getElementById('lg-last').textContent, sel: document.getElementById('symbol-select').value })")
            out.append((code, name, s, dom))
        bad = []
        for code, name, s, dom in out:
            if not s:
                bad.append("%s: no snapshot" % code)
                continue
            if s["symbol"] != code or s["barCount"] != 300 or s["viewport"] != {"first": 240, "last": 299}:
                bad.append("%s: meta %s barCount=%s vp=%s" % (code, s["symbol"], s["barCount"], s["viewport"]))
            if dom["sym"] != "%s · %s" % (code, name):
                bad.append("%s: lg-symbol=%r" % (code, dom["sym"]))
            if dom["last"] != fmt_price(s["legend"]["last"]["c"], 2):
                bad.append("%s: lg-last=%r != %s" % (code, dom["last"], fmt_price(s["legend"]["last"]["c"], 2)))
            if dom["sel"] != code:
                bad.append("%s: select value=%r" % (code, dom["sel"]))
        return (not bad), ("BLE/HSE/XHG select synced (lg-last=%s)" % out[0][3]["last"]) if not bad else "; ".join(bad)

    def f04(self):
        self.reload()
        exp = {"5": (60, {"first": 0, "last": 59}, 295), "30": (10, {"first": 0, "last": 9}, 270), "60": (5, {"first": 0, "last": 4}, 240), "1": (300, {"first": 240, "last": 299}, 299)}
        bad = []
        got = {}
        for tf in ("5", "30", "60", "1"):
            self.page.select_option("#tf-select", tf)
            self.page.wait_for_timeout(80)
            s = self.snap()
            if not s:
                bad.append("%s: no snapshot" % tf)
                continue
            got[tf] = (s["timeframe"], s["barCount"], s["viewport"], s["bars"][0]["i"], s["bars"][-1]["i"])
            bc, vp, lasti = exp[tf]
            if s["timeframe"] != tf or s["barCount"] != bc or s["viewport"] != vp or s["bars"][-1]["i"] != lasti or s["bars"][0]["i"] != vp["first"]:
                bad.append("%s: got tf=%s bars=%s vp=%s first=%s last=%s expected %s/%s/%s" % (tf, s["timeframe"], s["barCount"], s["viewport"], s["bars"][0]["i"], s["bars"][-1]["i"], bc, vp, lasti))
        return (not bad), ("tf 5/30/60/1 counts=%s last i=%s" % ([got[t][1] for t in ("5", "30", "60", "1")], [got[t][4] for t in ("5", "30", "60", "1")])) if not bad else "; ".join(bad)

    def f05(self):
        self.reload()

        def dom_state():
            return self.page.evaluate(r"""() => {
              const vis = (id) => { const el = document.getElementById(id); if (!el) return false; const cs = getComputedStyle(el); return cs.display !== 'none' && el.getBoundingClientRect().height > 0; };
              const t = (id) => { const el = document.getElementById(id); return el ? el.textContent : null; };
              return { boll: document.getElementById('chk-boll').checked, ma5: document.getElementById('chk-ma5').checked, ma20: document.getElementById('chk-ma20').checked, sub: document.getElementById('sub-select').value,
                rBollMid: vis('r-boll-mid'), rSma5: vis('r-sma5'), rSma20: vis('r-sma20'), rMacd: vis('r-macd'), rRsi: vis('r-rsi14'),
                lgMacd: t('lg-macd'), lgBollMid: t('lg-boll-mid'), lgSma5: t('lg-sma5'), lgRsi: t('lg-rsi14') };
            }""")

        bad = []
        self.page.click("#chk-boll")
        self.page.wait_for_timeout(80)
        s = self.snap()
        d = dom_state()
        if not (d["boll"] and d["rBollMid"] and d["lgBollMid"] == fmt_price(s["legend"]["bollMid"], 2)):
            bad.append("boll on: %s" % json.dumps(d))
        self.page.click("#chk-ma5")
        self.page.wait_for_timeout(80)
        s = self.snap()
        d = dom_state()
        if not (not d["ma5"] and not d["rSma5"] and d["rSma20"]):
            bad.append("ma5 off: %s" % json.dumps({k: d[k] for k in ("ma5", "rSma5", "rSma20")}))
        self.page.click("#chk-ma20")
        self.page.wait_for_timeout(80)
        d = dom_state()
        if d["rSma20"]:
            bad.append("ma20 row still visible")
        self.page.select_option("#sub-select", "macd")
        self.page.wait_for_timeout(80)
        s = self.snap()
        d = dom_state()
        if not (d["sub"] == "macd" and d["rMacd"] and not d["rRsi"] and d["lgMacd"] == fmt_price(s["legend"]["macd"], 3)):
            bad.append("sub macd: %s" % json.dumps({k: d[k] for k in ("sub", "rMacd", "rRsi", "lgMacd")}))
        self.page.select_option("#sub-select", "off")
        self.page.wait_for_timeout(80)
        d = dom_state()
        if d["rMacd"] or d["rRsi"]:
            bad.append("sub off: rows still visible")
        self.page.select_option("#sub-select", "rsi")
        self.page.wait_for_timeout(80)
        s = self.snap()
        d = dom_state()
        if not (not d["rMacd"] and d["rRsi"] and d["lgRsi"] == fmt_price(s["legend"]["rsi14"], 2)):
            bad.append("sub rsi: %s" % json.dumps({k: d[k] for k in ("rMacd", "rRsi", "lgRsi")}))
        return (not bad), ("overlay controls: boll/ma5/ma20/macd/off/rsi row visibility and legend values ok") if not bad else "; ".join(bad)

    def f06(self):
        self.reload()
        bad = []
        steps = [("#btn-zoomin", {"first": 270, "last": 299}), ("#btn-zoomout", {"first": 240, "last": 299}),
                 ("#btn-zoomin", {"first": 270, "last": 299}), ("#btn-zoomin", {"first": 285, "last": 299}),
                 ("#btn-zoomin", {"first": 290, "last": 299}), ("#btn-zoomout", {"first": 280, "last": 299})]
        got = []
        for btn, vp in steps:
            self.page.click(btn)
            self.page.wait_for_timeout(70)
            s = self.snap()
            if not s:
                bad.append("no snapshot after %s" % btn)
                break
            got.append(s["viewport"])
            if s["viewport"] != vp:
                bad.append("%s: %s != %s" % (btn, s["viewport"], vp))
        return (not bad), "zoom sequence viewports=%s" % json.dumps(got) if not bad else "; ".join(bad)

    def f07(self):
        self.reload()
        bad = []
        got = []
        self.page.click("#btn-left")
        self.page.wait_for_timeout(70)
        s = self.snap()
        got.append(s and s["viewport"])
        if not s or s["viewport"] != {"first": 230, "last": 289}:
            bad.append("left: %s" % (s and s["viewport"]))
        self.page.click("#btn-right")
        self.page.wait_for_timeout(70)
        s = self.snap()
        got.append(s and s["viewport"])
        if not s or s["viewport"] != {"first": 240, "last": 299}:
            bad.append("right: %s" % (s and s["viewport"]))
        self.page.evaluate("() => window.__scope.advance(5)")
        self.page.wait_for_timeout(60)
        s = self.snap()
        got.append(s and s["viewport"])
        if not s or s["revealedBars"] != 305 or s["barCount"] != 305 or s["viewport"] != {"first": 240, "last": 299} or len(s["bars"]) != 60:
            bad.append("advance with follow=false: revealed=%s barCount=%s vp=%s bars=%s" % (s and s["revealedBars"], s and s["barCount"], s and s["viewport"], s and len(s["bars"])))
        self.page.click("#btn-left")
        self.page.wait_for_timeout(70)
        s = self.snap()
        got.append(s and s["viewport"])
        if not s or s["viewport"] != {"first": 230, "last": 289}:
            bad.append("left2: %s" % (s and s["viewport"]))
        return (not bad), "pan viewports=%s" % json.dumps(got) if not bad else "; ".join(bad)

    def f08(self):
        self.reload()
        bb = self.page.locator("#cv-main").bounding_box()
        if not bb:
            return False, "cv-main has no bounding box"
        bad = []
        got = {}

        def exp_k(client_x):
            px = (client_x - bb["x"]) * (1200.0 / bb["width"])
            k = 240 + int((px - 64.0) // (1116.0 / 60))
            return max(240, min(299, k))

        cy = bb["y"] + bb["height"] / 2
        for label, cx in (("center", bb["x"] + bb["width"] / 2), ("right", bb["x"] + bb["width"] - 3), ("left", bb["x"] + 2)):
            self.page.mouse.move(cx, cy)
            self.page.wait_for_timeout(90)
            s = self.snap()
            k = exp_k(cx)
            got[label] = s.get("crosshair", {}).get("index") if s and s.get("crosshair") else None
            if not s or not s.get("crosshair") or s["crosshair"]["index"] != k or s["crosshair"]["bar"]["i"] != k:
                bad.append("%s: crosshair=%r expected %d" % (label, got[label], k))
            elif label == "center":
                xt = self.text("#lg-xhair")
                if not xt or ("第 %d 根" % k) not in xt:
                    bad.append("center: #lg-xhair=%r" % xt)
        self.page.mouse.move(5, 5)
        self.page.wait_for_timeout(120)
        s = self.snap()
        got["leave"] = s.get("crosshair") if s else "no-snap"
        if not s or s.get("crosshair") is not None:
            bad.append("mouse leave: crosshair=%r" % got["leave"])
        elif not self.page.evaluate("() => { const el = document.getElementById('lg-xhair'); return el.classList.contains('hidden') || getComputedStyle(el).display === 'none'; }"):
            bad.append("#lg-xhair still visible after leave")
        return (not bad), "mouse crosshair indexes=%s leave=null" % json.dumps(got) if not bad else "; ".join(bad)

    def f09(self):
        self.reload()
        bb = self.page.locator("#cv-main").bounding_box()
        if not bb:
            return False, "cv-main has no bounding box"
        slot = bb["width"] / 60.0
        cx, cy = bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2
        bad = []
        self.page.mouse.move(cx, cy)
        self.page.mouse.down()
        self.page.mouse.move(cx - 2 * slot - 0.5, cy)
        self.page.mouse.up()
        self.page.wait_for_timeout(90)
        s = self.snap()
        v1 = s and s["viewport"]
        if not s or v1 != {"first": 242, "last": 299} or s["revealedBars"] != 300:
            bad.append("left drag: vp=%s revealed=%s" % (v1, s and s["revealedBars"]))
        self.page.mouse.move(cx, cy)
        self.page.mouse.down()
        self.page.mouse.move(cx + 3 * slot + 1.0, cy)
        self.page.mouse.up()
        self.page.wait_for_timeout(90)
        s = self.snap()
        v2 = s and s["viewport"]
        if not s or v2 != {"first": 239, "last": 296}:
            bad.append("right drag: vp=%s" % (v2,))
        return (not bad), "drag left vp=%s, drag right vp=%s" % (json.dumps(v1), json.dumps(v2)) if not bad else "; ".join(bad)

    def f10(self):
        self.reload()
        bad = []
        rows = []
        for sym in oracle.SYMBOLS:
            code = sym["code"]
            eng = oracle.Engine()
            s = eng.reset(20260228, {"symbol": code, "timeframe": "1"})
            lg = s["legend"]
            exp = {"name": sym["name"], "last": fmt_price(lg["last"]["c"], 2), "chg": signed_price(lg["change"], 2),
                   "pct": signed_pct(lg["changePct"]), "vol": fmt_large(lg["last"]["v"])}
            d = self.page.evaluate(r"""(code) => {
              const t = (id) => { const el = document.getElementById(id); return el ? el.textContent.trim() : null; };
              const el = document.getElementById('q-' + code + '-chg');
              return { name: t('q-' + code + '-name'), last: t('q-' + code + '-last'), chg: t('q-' + code + '-chg'), pct: t('q-' + code + '-pct'), vol: t('q-' + code + '-vol'),
                       cls: el ? Array.from(el.classList) : [], pctCls: document.getElementById('q-' + code + '-pct') ? Array.from(document.getElementById('q-' + code + '-pct').classList) : [] };
            }""", code)
            rows.append(code + ":" + str(d.get("last")))
            for k in ("name", "last", "chg", "pct", "vol"):
                if d.get(k) != exp[k]:
                    bad.append("%s.%s=%r != %r" % (code, k, d.get(k), exp[k]))
            c = class_of(lg["change"])
            if c not in d["cls"] or c not in d["pctCls"]:
                bad.append("%s color class expected %s got %s/%s" % (code, c, d["cls"], d["pctCls"]))
        return (not bad), ("quote rows vs oracle: " + " ".join(rows)) if not bad else "; ".join(bad[:6])

    def f11(self):
        self.reload()
        bad = []
        self.page.click("#btn-live")
        self.page.wait_for_timeout(1000)
        s1 = self.snap()
        btn1 = self.page.evaluate("() => { const b = document.getElementById('btn-live'); return { text: b.textContent.trim(), active: b.classList.contains('active'), disabled: b.disabled }; }")
        if not s1:
            return False, "no snapshot while live"
        delta1 = s1["revealedBars"] - 300
        if not (2 <= delta1 <= 6):
            bad.append("1s delta=%d not in [2,6]" % delta1)
        if s1["tickIndex"] != s1["revealedBars"] * 60:
            bad.append("tickIndex=%s != revealed*60" % s1["tickIndex"])
        if btn1["text"] != "暂停实时" or not btn1["active"]:
            bad.append("running button %s" % json.dumps(btn1, ensure_ascii=False))
        self.page.click("#btn-live")
        self.page.wait_for_timeout(90)
        s2 = self.snap()
        btn2 = self.page.evaluate("() => { const b = document.getElementById('btn-live'); return { text: b.textContent.trim(), active: b.classList.contains('active') }; }")
        self.page.wait_for_timeout(700)
        s3 = self.snap()
        if s3["revealedBars"] != s2["revealedBars"]:
            bad.append("paused but revealed changed %s -> %s" % (s2["revealedBars"], s3["revealedBars"]))
        if btn2["text"] != "开始实时" or btn2["active"]:
            bad.append("paused button %s" % json.dumps(btn2, ensure_ascii=False))
        self.page.click("#btn-live")
        self.page.wait_for_timeout(650)
        s4 = self.snap()
        if s4["revealedBars"] <= s3["revealedBars"]:
            bad.append("resume did not advance: %s -> %s" % (s3["revealedBars"], s4["revealedBars"]))
        self.page.click("#btn-live")
        self.page.wait_for_timeout(80)
        return (not bad), ("live +%d in 1s, paused at %d stable 700ms, resumed to %d" % (delta1, s2["revealedBars"], s4["revealedBars"])) if not bad else "; ".join(bad)

    def f12(self):
        self.reload()
        self.page.select_option("#symbol-select", "HSE")
        self.page.wait_for_timeout(60)
        self.page.select_option("#tf-select", "30")
        self.page.wait_for_timeout(60)
        self.page.click("#chk-boll")
        self.page.wait_for_timeout(60)
        self.page.select_option("#sub-select", "macd")
        self.page.wait_for_timeout(80)
        raw = self.page.evaluate("() => { try { return localStorage.getItem('ms_board_layout'); } catch (e) { return null; } }")
        bad = []
        stored = None
        try:
            stored = json.loads(raw) if raw else None
        except Exception:
            stored = None
        if not isinstance(stored, dict) or stored.get("symbol") != "HSE" or str(stored.get("timeframe")) != "30" or stored.get("sub") != "macd" or stored.get("boll") is not True or stored.get("ma5") is not True or stored.get("ma20") is not True:
            bad.append("localStorage ms_board_layout=%r" % (raw,))
        self.reload(clear_storage=False)
        s = self.snap()
        if not s:
            return False, "no snapshot after reload"
        d = self.page.evaluate(r"""() => ({
          sym: document.getElementById('symbol-select').value, tf: document.getElementById('tf-select').value, sub: document.getElementById('sub-select').value,
          ma5: document.getElementById('chk-ma5').checked, ma20: document.getElementById('chk-ma20').checked, boll: document.getElementById('chk-boll').checked,
          vis: (id) => { const el = document.getElementById(id); if (!el) return false; return getComputedStyle(el).display !== 'none' && el.getBoundingClientRect().height > 0; },
          v: { rBoll: (function(){ const el = document.getElementById('r-boll-mid'); return !!el && getComputedStyle(el).display !== 'none'; })(),
               rMacd: (function(){ const el = document.getElementById('r-macd'); return !!el && getComputedStyle(el).display !== 'none'; })(),
               rRsi: (function(){ const el = document.getElementById('r-rsi14'); return !!el && getComputedStyle(el).display !== 'none'; })() }
        })""")
        if s["symbol"] != "HSE" or s["timeframe"] != "30" or s["seed"] != 20260228 or s["revealedBars"] != 300:
            bad.append("restored snapshot: symbol=%s tf=%s seed=%s revealed=%s" % (s["symbol"], s["timeframe"], s["seed"], s["revealedBars"]))
        if not (d["sym"] == "HSE" and d["tf"] == "30" and d["sub"] == "macd" and d["ma5"] and d["ma20"] and d["boll"] and d["v"]["rBoll"] and d["v"]["rMacd"] and not d["v"]["rRsi"]):
            bad.append("restored controls: %s" % json.dumps(d, ensure_ascii=False))
        if not raw:
            bad.append("nothing stored")
        return (not bad), ("stored=%s restored HSE/30/macd/boll rows ok" % (raw or "")[:110]) if not bad else "; ".join(bad)

    def f13(self):
        self.reload()
        bad = []
        eng = oracle.Engine()
        eng.reset(20260228, {"symbol": "XHG", "timeframe": "1"})
        dom_ids = ["st-day", "st-open", "st-high", "st-low", "st-prevclose", "st-vol", "st-chg", "st-pct"]
        got = []
        for step in (1, 180):
            py = eng.advance(step)
            ds = py["dayStats"]
            res = self.page.evaluate(r"""(step) => {
              window.__scope.advance(step);
              const out = {}; for (const id of ['st-day','st-open','st-high','st-low','st-prevclose','st-vol','st-chg','st-pct']) { const el = document.getElementById(id); out[id] = el ? el.textContent.trim() : null; }
              const cg = document.getElementById('st-chg'), cp = document.getElementById('st-pct');
              return { dom: out, cls: cg ? Array.from(cg.classList) : [], pcls: cp ? Array.from(cp.classList) : [] };
            }""", step)
            dom = res["dom"]
            exp = {
                "st-day": "第 %d 日" % ds["day"], "st-open": fmt_price(ds["open"], 2), "st-high": fmt_price(ds["high"], 2),
                "st-low": fmt_price(ds["low"], 2), "st-prevclose": fmt_price(ds["prevClose"], 2), "st-vol": fmt_large(ds["vol"]),
                "st-chg": signed_price(ds["change"], 2), "st-pct": signed_pct(ds["changePct"]),
            }
            for k in dom_ids:
                if dom.get(k) != exp[k]:
                    bad.append("+%d %s=%r != %r" % (step, k, dom.get(k), exp[k]))
            if class_of(ds["change"]) not in res["cls"] or class_of(ds["changePct"]) not in res["pcls"]:
                bad.append("+%d color class expected %s got %s/%s" % (step, class_of(ds["change"]), res["cls"], res["pcls"]))
            got.append("day=%d close=%s chg=%s vol=%s" % (ds["day"], fmt_price(ds["close"], 2), exp["st-chg"], exp["st-vol"]))
        return (not bad), ("stats vs oracle: " + " | ".join(got)) if not bad else "; ".join(bad[:6])

    def f14(self):
        self.reload()
        bad = []

        def check(dom, legend, symbol_label):
            exp = {
                "lg-symbol": symbol_label, "lg-last": fmt_price(legend["last"]["c"], 2),
                "lg-change": signed_price(legend["change"], 2), "lg-change-pct": signed_pct(legend["changePct"]),
                "lg-open": fmt_price(legend["last"]["o"], 2), "lg-high": fmt_price(legend["last"]["h"], 2),
                "lg-low": fmt_price(legend["last"]["l"], 2), "lg-vol": fmt_large(legend["last"]["v"]),
                "lg-sma5": fmt_price(legend["sma5"], 2), "lg-sma20": fmt_price(legend["sma20"], 2),
                "lg-ema12": fmt_price(legend["ema12"], 2), "lg-ema26": fmt_price(legend["ema26"], 2),
                "lg-rsi14": fmt_price(legend["rsi14"], 2), "lg-macd": fmt_price(legend["macd"], 3),
                "lg-macd-signal": fmt_price(legend["macdSignal"], 3), "lg-macd-hist": fmt_price(legend["macdHist"], 3),
                "lg-boll-mid": fmt_price(legend["bollMid"], 2), "lg-boll-up": fmt_price(legend["bollUp"], 2),
                "lg-boll-down": fmt_price(legend["bollDown"], 2), "lg-vwap": fmt_price(legend["vwap"], 2),
            }
            for k, v in exp.items():
                if dom.get(k) != v:
                    bad.append("%s=%r != %r" % (k, dom.get(k), v))
            if class_of(legend["change"]) not in (dom.get("cls") or []) or class_of(legend["changePct"]) not in (dom.get("pcls") or []):
                bad.append("change class mismatch expected %s" % class_of(legend["change"]))
            return len(exp)

        d0 = self.page.evaluate(r"""() => { const ids = ['lg-symbol','lg-last','lg-change','lg-change-pct','lg-open','lg-high','lg-low','lg-vol','lg-sma5','lg-sma20','lg-ema12','lg-ema26','lg-rsi14','lg-macd','lg-macd-signal','lg-macd-hist','lg-boll-mid','lg-boll-up','lg-boll-down','lg-vwap'];
          const dom = {}; for (const id of ids) { const el = document.getElementById(id); dom[id] = el ? el.textContent : null; }
          const cg = document.getElementById('lg-change'), cp = document.getElementById('lg-change-pct');
          dom.cls = cg ? Array.from(cg.classList) : []; dom.pcls = cp ? Array.from(cp.classList) : [];
          return { dom, legend: window.__scope.snapshot().legend }; }""")
        n0 = check(d0["dom"], d0["legend"], "XHG · 星港综合指数")
        d1 = self.page.evaluate(r"""() => { window.__scope.loadSymbol('BLE'); const s = window.__scope.snapshot();
          const ids = ['lg-symbol','lg-last','lg-change','lg-change-pct','lg-open','lg-high','lg-low','lg-vol','lg-sma5','lg-sma20','lg-ema12','lg-ema26','lg-rsi14','lg-macd','lg-macd-signal','lg-macd-hist','lg-boll-mid','lg-boll-up','lg-boll-down','lg-vwap'];
          const dom = {}; for (const id of ids) { const el = document.getElementById(id); dom[id] = el ? el.textContent : null; }
          const cg = document.getElementById('lg-change'), cp = document.getElementById('lg-change-pct');
          dom.cls = cg ? Array.from(cg.classList) : []; dom.pcls = cp ? Array.from(cp.classList) : [];
          return { dom, legend: s.legend }; }""")
        n1 = check(d1["dom"], d1["legend"], "BLE · 蓝湾科技")
        return (not bad), ("legend DOM matched XHG (%d/20) and BLE (%d/20), last XHG=%s BLE=%s" % (n0, n1, d0["dom"]["lg-last"], d1["dom"]["lg-last"])) if not bad else "; ".join(bad[:6])

    # ================================================================ S group
    def s01(self):
        self.reload()
        d = self.page.evaluate(r"""() => {
          const g = window.__scope;
          if (!g || typeof g.snapshot !== 'function') return { error: 'window.__scope is missing' };
          try {
            g.reset(20260228);
            g.advance(30);
            g.loadSymbol('WVN');
            g.setTimeframe('5');
            g.advance(10);
            g.setOverlays({ boll: true, sub: 'macd' });
            g.zoomIn();
            g.zoomOut();
            g.panBar(-10);
            g.setCrosshair(20);
            g.setCrosshair(-1);
            g.setViewport(0, 10);
            g.setTimeframe('1');
            g.loadSymbol('XHG');
            g.reset(20260228);
            const s = g.snapshot();
            return { error: null, format: s.format, revealed: s.revealedBars };
          } catch (e) { return { error: 'exception: ' + (e && e.message ? e.message : String(e)) }; }
        }""")
        self.page.wait_for_timeout(150)
        bad = []
        if d.get("error"):
            bad.append(d["error"])
        if bad or d.get("format") != "ms-snapshot-v1" or d.get("revealed") != 300:
            bad.append("final snapshot format=%r revealed=%r" % (d.get("format"), d.get("revealed")))
        if self.errs:
            bad.append("errors: " + json.dumps(self.errs[:3], ensure_ascii=False)[:200])
        return (not bad), ("0 console/page/request errors across 14-step script (errs=%d reqs=%d)" % (len(self.errs), len(self.reqs))) if not bad else "; ".join(bad)

    def s02(self):
        self.reload()
        self.page.wait_for_timeout(120)
        reqs = list(self.reqs)
        bad = []
        ext = [u for u in reqs if not u.startswith(self.origin + "/")]
        if not reqs:
            bad.append("no requests captured")
        if ext:
            bad.append("external requests: " + ", ".join(ext[:3]))
        paths = sorted(set(u[len(self.origin):] for u in reqs if u.startswith(self.origin)))
        if "http://" in self.origin and any(u.startswith("http://") and not u.startswith(self.origin) for u in reqs):
            bad.append("other http host")
        return (not bad), ("all %d requests same-origin: %s" % (len(reqs), ",".join(paths))) if not bad else "; ".join(bad)

    def s03(self):
        self.reload()
        d = self.page.evaluate(r"""() => {
          const g = window.__scope;
          if (!g || typeof g.snapshot !== 'function') return { error: 'window.__scope is missing' };
          try {
            g.reset(20260228);
            const t0 = performance.now();
            for (let i = 0; i < 60; i++) { g.advance(1); g.setCrosshair(290 + (i % 10)); }
            const elapsed = performance.now() - t0;
            const s1 = g.snapshot();
            const xh = s1.crosshair ? s1.crosshair.index : null;
            g.setCrosshair(-1);
            return { error: null, elapsed, revealed: s1.revealedBars, tickIndex: s1.tickIndex, bars: s1.barCount, xh, vp: s1.viewport };
          } catch (e) { return { error: 'exception: ' + (e && e.message ? e.message : String(e)) }; }
        }""")
        if d.get("error"):
            return False, d["error"]
        bad = []
        if d["revealed"] != 360:
            bad.append("revealed=%s != 360" % d["revealed"])
        if d["tickIndex"] != 21600:
            bad.append("tickIndex=%s != 21600" % d["tickIndex"])
        if d["bars"] != 360:
            bad.append("barCount=%s != 360" % d["bars"])
        if not (290 <= (d["xh"] or -1) <= 299):
            bad.append("crosshair=%r not in 290..299" % d["xh"])
        if not (0 <= d["elapsed"] < 3000):
            bad.append("elapsed %.1fms outside budget 3000ms" % d["elapsed"])
        st = self.shot("s03-replay-1440.png")
        if not shot_ok(st):
            bad.append("replay screenshot weak: %s" % json.dumps(st))
        return (not bad), ("60 advances+renders+setCrosshair in %.1fms (<3000ms), revealed=360, tickIndex=21600, shot=%s" % (d["elapsed"], json.dumps(st))) if not bad else "; ".join(bad)

    def s04(self):
        uri = (self.target / "index.html").as_uri()
        ctx2 = self.browser.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
        try:
            p2 = ctx2.new_page()
            errs2 = []
            p2.on("console", lambda m: errs2.append("console:" + m.text) if m.type == "error" else None)
            p2.on("pageerror", lambda e: errs2.append("pageerror:" + str(e)))
            p2.goto(uri, wait_until="load")
            p2.wait_for_timeout(350)
            try:
                p2.wait_for_function("() => (typeof window.__scope === 'object' && window.__scope !== null) || !document.querySelector('script')", timeout=4000)
            except Exception:
                pass
            d = p2.evaluate(r"""() => {
              const g = window.__scope;
              if (!g || typeof g.snapshot !== 'function') return { scope: typeof g };
              const s = g.snapshot();
              return { scope: typeof g, format: s.format, revealed: s.revealedBars, symbol: s.symbol, seed: s.seed, bars: s.barCount, vp: s.viewport };
            }""")
            ok = d.get("scope") == "object" and d.get("format") == "ms-snapshot-v1" and d.get("revealed") == 300 and d.get("symbol") == "XHG" and d.get("seed") == 20260228 and d.get("bars") == 300 and d.get("vp") == {"first": 240, "last": 299} and not errs2
            return ok, ("file:// loaded: %s errs=%s" % (json.dumps(d, ensure_ascii=False), json.dumps(errs2[:2], ensure_ascii=False)[:160]))
        finally:
            ctx2.close()

    def s05(self):
        ops = [["reset", 20260228, {"symbol": "HSE", "timeframe": "15"}], ["advance", 777], ["zoomIn"], ["crosshair", 20], ["setOverlays", {"boll": True, "sub": "macd"}]]
        js = r"""(ops) => {
          const g = window.__scope;
          if (!g || typeof g.snapshot !== 'function') return { error: 'window.__scope is missing' };
          try {
            for (const op of ops) {
              const n = op[0];
              if (n === 'reset') g.reset(op[1], op[2]);
              else if (n === 'advance') g.advance(op[1]);
              else if (n === 'zoomIn') g.zoomIn();
              else if (n === 'crosshair') g.setCrosshair(op[1]);
              else if (n === 'setOverlays') g.setOverlays(op[1]);
              else throw new Error('unknown op ' + n);
            }
            return { snap: g.snapshot(), error: null };
          } catch (e) { return { error: 'exception: ' + (e && e.message ? e.message : String(e)) }; }
        }"""
        self.reload()
        r1 = self.page.evaluate(js, ops)
        if r1.get("error"):
            return False, r1["error"]
        self.reload()
        r2 = self.page.evaluate(js, ops)
        if r2.get("error"):
            return False, r2["error"]
        d = snap_diff(r1["snap"], r2["snap"], "replay1_vs_replay2")
        if d:
            return False, d
        _, eng = oracle.run_ops(20260228, ops)
        py = eng.snapshot()
        d = snap_diff(r1["snap"], py, "js_vs_oracle")
        if d:
            return False, d
        s = py
        return True, "2 independent loads identical & == oracle | symbol=%s tf=%s bars=%d vp=%s crosshair=%s" % (
            s["symbol"], s["timeframe"], s["barCount"], s["viewport"], s["crosshair"]["index"] if s["crosshair"] else None)

    def s06(self):
        self.reload()
        d = self.page.evaluate(r"""() => {
          const g = window.__scope;
          if (!g || typeof g.snapshot !== 'function') return { error: 'window.__scope is missing' };
          try {
            const out = {};
            out.c1 = g.setCrosshair(-5).crosshair;
            out.c2 = g.setCrosshair(999999).crosshair;
            out.a0 = g.advance(0).revealedBars;
            g.panBar(0);
            for (let i = 0; i < 6; i++) g.zoomOut();
            const s = g.snapshot();
            out.vp = s.viewport; out.len = s.viewport.last - s.viewport.first + 1; out.barCount = s.barCount;
            const s1 = g.setViewport(0, 0);
            out.single = { vp: s1.viewport, bars: s1.bars.length, ymin: s1.ymin, ymax: s1.ymax };
            g.reset(20260228);
            return { error: null, out };
          } catch (e) { return { error: 'exception: ' + (e && e.message ? e.message : String(e)) }; }
        }""")
        if d.get("error"):
            return False, d["error"]
        o = d["out"]
        bad = []
        if o["c1"] is not None or o["c2"] is not None:
            bad.append("out-of-range crosshair not null: %r/%r" % (o["c1"], o["c2"]))
        if o["a0"] != 300:
            bad.append("advance(0) revealed=%s" % o["a0"])
        if o["vp"] != {"first": 0, "last": 299} or o["len"] != 300 or o["barCount"] != 300:
            bad.append("zoomOut full viewport=%s len=%s barCount=%s" % (o["vp"], o["len"], o["barCount"]))
        if o["single"]["vp"] != {"first": 0, "last": 0} or o["single"]["bars"] != 1 or not (o["single"]["ymin"] <= o["single"]["ymax"]):
            bad.append("single-bar viewport=%s" % json.dumps(o["single"]))
        # corrupt localStorage -> reload -> default state, no errors
        self.page.evaluate("() => { try { localStorage.setItem('ms_board_layout', '{broken json'); } catch (e) {} }")
        self.reload(clear_storage=False, clear_errors=True)
        c = self.page.evaluate(r"""() => {
          const g = window.__scope;
          if (!g || typeof g.snapshot !== 'function') return null;
          const s = g.snapshot();
          return { format: s.format, symbol: s.symbol, tf: s.timeframe, revealed: s.revealedBars, seed: s.seed,
                   boll: document.getElementById('chk-boll') ? document.getElementById('chk-boll').checked : null,
                   sub: document.getElementById('sub-select') ? document.getElementById('sub-select').value : null };
        }""")
        if not c:
            bad.append("corrupt localStorage: scope unavailable after reload")
        else:
            if c["format"] != "ms-snapshot-v1" or c["symbol"] != "XHG" or c["tf"] != "1" or c["revealed"] != 300 or c["seed"] != 20260228 or c["boll"] is not False or c["sub"] != "rsi":
                bad.append("corrupt localStorage fallback wrong: %s" % json.dumps(c))
        if self.errs:
            bad.append("errors after corrupt-storage reload: " + json.dumps(self.errs[:2], ensure_ascii=False)[:160])
        try:
            self.page.evaluate("() => { try { localStorage.clear(); } catch (e) {} }")
        except Exception:
            pass
        return (not bad), ("edge cases ok: crosshair nulls, advance(0)=300, zoomOut->{0,299}, single viewport, corrupt localStorage -> defaults, errs=0") if not bad else "; ".join(bad)


def expand_only(only):
    if not only:
        return None
    out = set()
    for tok in only.split(","):
        tok = tok.strip()
        if not tok:
            continue
        if len(tok) == 1 and tok in "VFQS":
            out.update(x for x in EXPECTED_IDS if x.startswith(tok))
        else:
            out.add(tok)
    return out


def ensure_all(runner, wanted):
    for cid in wanted:
        if cid not in runner.results:
            runner.results[cid] = {"id": cid, "group": cid[0], "title": CHECK_TITLES.get(cid, cid), "ok": False, "detail": "check did not run"}


def build_report(target, results, elapsed, wanted):
    checks = [results[cid] for cid in EXPECTED_IDS if cid in wanted]
    passed = sum(1 for c in checks if c["ok"])
    groups = {}
    for g in ("V", "F", "Q", "S"):
        gc = [c for c in checks if c["group"] == g]
        groups[g] = {"title": GROUP_TITLES[g], "passed": sum(1 for c in gc if c["ok"]), "total": len(gc)}
    return {
        "format": "ms-verifier-report-v1",
        "target": str(target),
        "task": "10753 星港行情走势数据看板 · Visual Coding 数据看板（困难 · #02028）",
        "summary": {
            "total": len(checks), "passed": passed, "failed": len(checks) - passed,
            "overall": "PASS" if passed == len(checks) and len(checks) > 0 else "FAIL",
            "groups": groups, "elapsed_seconds": round(elapsed, 1),
        },
        "checks": checks,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", default=str(HERE.parent / "solution" / "reference"))
    ap.add_argument("--out", default="")
    ap.add_argument("--evidence", default=str(HERE / "evidence"))
    ap.add_argument("--goldens", default=str(HERE / "goldens.json"))
    ap.add_argument("--only", default="")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    target = Path(args.target).resolve()
    if not (target / "index.html").is_file():
        print("ERROR: target has no index.html:", target)
        sys.exit(2)
    goldens = json.loads(Path(args.goldens).read_text(encoding="utf-8"))
    evidence = Path(args.evidence)
    evidence.mkdir(parents=True, exist_ok=True)

    chrome = find_chrome()
    if not chrome:
        print("ERROR: no Chrome/Edge executable found (set CHROME_PATH)")
        sys.exit(2)

    only = expand_only(args.only)
    wanted = [cid for cid in EXPECTED_IDS if only is None or cid in only]
    if not wanted:
        print("ERROR: --only matched no check ids")
        sys.exit(2)

    server = Server(target)
    t0 = time.time()
    runner = None
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=chrome, headless=True,
                                         args=["--no-sandbox", "--disable-dev-shm-usage", "--hide-scrollbars", "--mute-audio"])
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
            ctx.set_default_timeout(2500)
            page = ctx.new_page()
            runner = Runner(page, browser, server.url, server.origin, evidence, goldens, target)
            page.goto(server.url, wait_until="load")
            page.wait_for_timeout(200)
            runner.wait_ready()
            runner.loaded = True

            def guarded(cid, fn, *a):
                try:
                    ok, detail = fn(*a)
                    runner.record(cid, ok, detail)
                except Exception as exc:
                    runner.record(cid, False, "exception: " + str(exc)[:200])

            # Q group first (pure scope + zero-tolerance oracle)
            gm = {c["id"]: c for c in goldens["checks"]}
            for cid in wanted:
                if cid.startswith("Q"):
                    try:
                        ok, detail = runner.q_check(gm[cid])
                        runner.record(cid, ok, detail)
                    except Exception as exc:
                        runner.record(cid, False, "exception: " + str(exc)[:200])
            for cid in wanted:
                if cid.startswith("V"):
                    guarded(cid, getattr(runner, cid.lower()))
            for cid in wanted:
                if cid.startswith("F"):
                    guarded(cid, getattr(runner, cid.lower()))
            for cid in wanted:
                if cid.startswith("S"):
                    guarded(cid, getattr(runner, cid.lower()))
            ensure_all(runner, wanted)
            browser.close()
    except Exception:
        traceback.print_exc()
    finally:
        server.close()

    if runner is None:
        print("ERROR: runner failed to start")
        sys.exit(2)
    report = build_report(target, runner.results, time.time() - t0, wanted)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    s = report["summary"]
    if not args.quiet:
        print("target: %s" % target)
        for c in report["checks"]:
            mark = "PASS" if c["ok"] else "FAIL"
            print("  %s %s %s | %s" % (mark, c["id"], c["title"], c["detail"][:160]))
        print("groups: " + " ".join("%s=%d/%d" % (g, s["groups"][g]["passed"], s["groups"][g]["total"]) for g in ("V", "F", "Q", "S")))
    print("SUMMARY: %d/%d PASS -> %s (%.1fs)" % (s["passed"], s["total"], s["overall"], s["elapsed_seconds"]))
    sys.exit(0 if s["overall"] == "PASS" else 1)


if __name__ == "__main__":
    main()
