#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate deterministic input assets for #10753「星港行情走势数据看板」(MARKET_SPEC v1).

Generated files (byte-identical on every run):
  task/data/market-config.json                      合成行情配置（标的/权重/除数/布局/配色）
  task/data/inputs/scenarios.json                   8 段公开样例脚本（ms-scenario-v1，不含期望值）
  task/docs/wireframes/{overview,crosshair,indicators}.{svg,png}   3 组原创设计稿（SVG + PNG）
  solution/reference/tests/fixtures/engine-goldens.json  4 个 Node 自测固定快照（来自独立 oracle）

Usage:
    python tools/gen_assets.py           # write all assets
    python tools/gen_assets.py --check   # verify existing files match regeneration
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "verifier"))
import oracle as O  # noqa: E402

WIRES = ROOT / "task" / "docs" / "wireframes"
FIX = ROOT / "solution" / "reference" / "tests" / "fixtures"

COLORS = {
    "bg": "#0B1220", "panel": "#0F172A", "grid": "#1E293B", "axis": "#64748B",
    "text": "#E2E8F0", "muted": "#94A3B8",
    "up": "#E53935", "down": "#2EA043", "volUp": "#C15448", "volDown": "#4E9A63",
    "ma5": "#F59E0B", "ma20": "#38BDF8", "bollMid": "#A78BFA", "bollBand": "#64748B",
    "lastLine": "#F8FAFC", "rsi": "#F472B6", "macd": "#F472B6", "signal": "#38BDF8",
    "histUp": "#C15448", "histDown": "#4E9A63", "cross": "#94A3B8",
}


def rgb(hexs):
    h = hexs.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# ------------------------------------------------------------------ config
def build_config():
    syms = []
    for s in O.SYMBOLS:
        d = {k: s[k] for k in ("code", "name", "kind", "startPrice")}
        for k in ("weight", "mu", "sigma", "baseVol", "volSpan"):
            if k in s:
                d[k] = s[k]
        syms.append(d)
    doc = {
        "format": "ms-config-v1",
        "task": "星港行情走势数据看板（#02028 · Visual Coding 数据看板 · 困难）",
        "constants": {
            "SEED_BASE": O.SEED_BASE, "SEED_BASE_HEX": "0x5EED2028",
            "TICKS_PER_BAR": O.TICKS_PER_BAR, "MIN_PER_DAY": O.MIN_PER_DAY,
            "MORNING": O.MORNING, "WARMUP_BARS": O.WARMUP_BARS, "DAYS": O.DAYS,
            "BASE_MS": O.BASE_MS, "TOTAL_BARS": O.TOTAL_BARS,
            "DIVISOR": O.DIVISOR, "DEFAULT_SEED": 20260228,
            "DEFAULT_REVEALED_BARS": 300, "DEFAULT_VIEW_BARS": 60,
            "LUNCH_GAP_MINUTES": 90, "PRNG": "mulberry32(0x6D2B79F5)",
        },
        "symbols": syms,
        "timeframes": ["1", "5", "30", "60"],
        "layout": O.LAYOUT,
        "colors": COLORS,
        "dom": {
            "canvases": {"cv-main": [1200, 640], "cv-vol": [1200, 140], "cv-sub": [1200, 180]},
            "selects": {"symbol-select": "XHG|BLE|HSE|JGA|QLM|WVN", "tf-select": "1|5|30|60", "sub-select": "rsi|macd|off"},
            "checkboxes": ["chk-ma5", "chk-ma20", "chk-boll"],
            "buttons": ["btn-zoomin", "btn-zoomout", "btn-left", "btn-right", "btn-live"],
            "legend_ids": ["lg-symbol", "lg-last", "lg-change", "lg-change-pct", "lg-xhair", "lg-sma5", "lg-sma20",
                           "lg-ema12", "lg-ema26", "lg-rsi14", "lg-macd", "lg-macd-signal", "lg-macd-hist",
                           "lg-boll-mid", "lg-boll-up", "lg-boll-down", "lg-vwap", "lg-open", "lg-high", "lg-low", "lg-vol"],
            "stat_ids": ["st-day", "st-open", "st-high", "st-low", "st-prevclose", "st-vol", "st-chg", "st-pct"],
            "quote_rows": ["XHG", "BLE", "HSE", "JGA", "QLM", "WVN"],
            "local_storage_key": "ms_board_layout",
        },
        "api": {
            "global": "window.__scope",
            "methods": ["reset", "loadSymbol", "setTimeframe", "advance", "snapshot", "setViewport",
                        "panBar", "zoomIn", "zoomOut", "setCrosshair", "setOverlays"],
            "snapshot_format": "ms-snapshot-v1",
        },
    }
    return json.dumps(doc, ensure_ascii=False, indent=1) + "\n"


def public_scenarios():
    """8 public sample scripts (inputs only, no expected values)."""
    S = lambda **kw: dict({"symbol": "XHG", "timeframe": "1"}, **kw)
    return [
        {"id": "P1", "title": "默认 reset：XHG 1 分 300 根", "ops": [["reset", 20260228, S()]]},
        {"id": "P2", "title": "流式推进 60 根 + 同日", "ops": [["reset", 20260228, S()], ["advance", 60]]},
        {"id": "P3", "title": "跨交易日边界（推进 181 根）", "ops": [["reset", 20260228, S()], ["advance", 181]]},
        {"id": "P4", "title": "5 分钟聚合 + 午休跳空", "ops": [["reset", 20260228, S(timeframe="5")], ["advance", 120]]},
        {"id": "P5", "title": "30 分钟聚合 + 长推进", "ops": [["reset", 20260228, S(timeframe="30")], ["advance", 400]]},
        {"id": "P6", "title": "切标的 BLE + 切 60 分 + 放大", "ops": [["reset", 20260228, S(symbol="BLE")], ["advance", 200], ["setTimeframe", "60"], ["zoomIn"]]},
        {"id": "P7", "title": "平移/夹取 + 十字光标 + 覆盖层", "ops": [["reset", 20260228, S()], ["advance", 500], ["panBar", -30], ["crosshair", 450], ["setOverlays", {"boll": True, "sub": "macd"}]]},
        {"id": "P8", "title": "HSE 5 分 + 多日推进 + 光标越界归 null", "ops": [["reset", 20260228, S(symbol="HSE", timeframe="5")], ["advance", 700], ["crosshair", 5], ["crosshair", 99999]]},
    ]


def build_scenarios():
    doc = {
        "format": "ms-scenario-v1",
        "task": "星港行情走势数据看板（#02028）",
        "note": "公开样例输入脚本（op 语义见 task/docs/MARKET_SPEC.md §4）；不含期望快照，期望值请用你自己实现的 window.__scope.snapshot() 自检，或用契约公式独立推算。",
        "scenarios": public_scenarios(),
    }
    return json.dumps(doc, ensure_ascii=False, indent=1) + "\n"


# ------------------------------------------------------------------ fixture for Node tests
def build_fixture():
    S = lambda **kw: dict({"symbol": "XHG", "timeframe": "1"}, **kw)
    cases = [
        ("R1", "default reset", [["reset", 20260228, S()]]),
        ("R2", "advance 100", [["reset", 20260228, S()], ["advance", 100]]),
        ("R3", "5m + advance 300", [["reset", 20260228, S(timeframe="5")], ["advance", 300]]),
        ("R4", "HSE 30m + advance 700 + zoomIn + crosshair 5",
         [["reset", 20260228, S(symbol="HSE", timeframe="30")], ["advance", 700], ["zoomIn"], ["crosshair", 5]]),
    ]
    checks = []
    for cid, title, ops in cases:
        snaps, eng = O.run_ops(20260228, ops)
        checks.append({"id": cid, "title": title, "ops": ops, "expected_final": eng.snapshot()})
    doc = {
        "format": "ms-engine-fixture-v1",
        "note": "由 verifier/oracle.py（独立 Python 实现）生成的固定快照，供 solution/reference/tests 的 Node 自测零容差比对。",
        "checks": checks,
    }
    return json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n"


# ------------------------------------------------------------------ wireframes
def svg_wire(kind):
    W, H = 1440, 900
    bg, panel, line, txt, muted, axis = "#0B1220", "#0F172A", "#1E293B", "#E2E8F0", "#94A3B8", "#64748B"
    up, down, ma5, ma20, boll, rsi, macd, sig = "#E53935", "#2EA043", "#F59E0B", "#38BDF8", "#A78BFA", "#F472B6", "#F472B6", "#38BDF8"
    title = {"overview": "星港行情走势数据看板 · 总览稿（1440×900）",
             "crosshair": "星港行情走势数据看板 · 十字光标联动稿（1440×900）",
             "indicators": "星港行情走势数据看板 · BOLL + MACD 覆盖层稿（1440×900）"}[kind]
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Microsoft YaHei, Segoe UI, sans-serif">',
         f'<rect width="{W}" height="{H}" fill="{bg}"/>',
         f'<rect x="0" y="0" width="{W}" height="84" fill="#0D1526"/>',
         f'<text x="16" y="28" fill="#F8FAFC" font-size="18" font-weight="700">{title}</text>',
         f'<text x="16" y="58" fill="{muted}" font-size="13">标的 [XHG 星港综合指数 ▾]   周期 [1 分 ▾]   ☑ MA5  ☑ MA20  ☐ BOLL   副图 [RSI(14) ▾]   [放大] [缩小] [‹] [›] [开始实时]</text>',
         f'<line x1="0" y1="84" x2="{W}" y2="84" stroke="{line}"/>']
    # stats panel
    stats = [("交易日", "第 1 日"), ("开盘", "1004.21"), ("最高", "1012.88"), ("最低", "999.37"),
             ("前收", "1000.00"), ("成交量", "1,284,560"), ("涨跌", "+6.42"), ("涨跌幅", "+0.64%")]
    p.append(f'<rect x="16" y="94" width="1288" height="48" rx="6" fill="{panel}" stroke="{line}"/>')
    for i, (k, v) in enumerate(stats):
        x = 32 + i * 158
        p.append(f'<text x="{x}" y="112" fill="{muted}" font-size="11">{k}</text>')
        col = up if v.startswith("+") else txt
        p.append(f'<text x="{x}" y="131" fill="{col}" font-size="14">{v}</text>')
    # main chart panel
    MX, MY, MW, MH = 22, 152, 1276, 470
    p.append(f'<rect x="{MX}" y="{MY}" width="{MW}" height="{MH}" rx="6" fill="{panel}" stroke="{line}"/>')
    px0, py0, pw, ph = MX + 58, MY + 10, MW - 72, MH - 54
    p.append(f'<rect x="{px0}" y="{py0}" width="{pw}" height="{ph}" fill="#0F172A"/>')
    for g in range(5):
        y = py0 + ph * g / 4
        p.append(f'<line x1="{px0}" y1="{y:.1f}" x2="{px0 + pw}" y2="{y:.1f}" stroke="{line}"/>')
        p.append(f'<text x="{px0 - 6}" y="{y + 4:.1f}" fill="{axis}" font-size="10" text-anchor="end">{1015 - g * 12 if kind != "overview" else 1012 - g * 10}</text>')
    # candles
    import math
    seed = {"overview": 11, "crosshair": 23, "indicators": 37}[kind]
    n = 60
    slot = pw / n
    base = 1000.0
    closes = []
    for i in range(n):
        base = base + math.sin((i + seed) * 0.37) * 2.1 + math.cos((i + seed) * 0.11) * 0.9
        closes.append(base)
    def ymap(v):
        return py0 + (1016 - v) / 50.0 * ph
    for i, c in enumerate(closes):
        o = closes[i - 1] if i else c - 0.8
        hi = max(o, c) + 1.4 + (i % 3) * 0.4
        lo = min(o, c) - 1.3 - (i % 2) * 0.5
        col = up if c >= o else down
        x = px0 + (i + 0.5) * slot
        p.append(f'<line x1="{x:.1f}" y1="{ymap(hi):.1f}" x2="{x:.1f}" y2="{ymap(lo):.1f}" stroke="{col}" stroke-width="1"/>')
        y1, y2 = sorted((ymap(o), ymap(c)))
        p.append(f'<rect x="{x - slot * 0.31:.1f}" y="{y1:.1f}" width="{slot * 0.62:.1f}" height="{max(1.0, y2 - y1):.1f}" fill="{col}"/>')
    def path(vals, color, dash=None):
        pts = " ".join(f"{px0 + (i + 0.5) * slot:.1f},{ymap(v):.1f}" for i, v in enumerate(vals) if v is not None)
        d = f' stroke-dasharray="{dash}"' if dash else ""
        return f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="1.5"{d}/>'
    ma5 = [None if i < 4 else sum(closes[i - 4:i + 1]) / 5 for i in range(n)]
    ma20 = [None if i < 19 else sum(closes[i - 19:i + 1]) / 20 for i in range(n)]
    p.append(path(ma5, ma5))
    p.append(path(ma20, ma20))
    if kind == "indicators":
        mid = ma20
        upb = [None if v is None else v + 2.2 for v in mid]
        dnb = [None if v is None else v - 2.2 for v in mid]
        p.append(path(upb, boll, "5 4"))
        p.append(path(dnb, boll, "5 4"))
        p.append(path(mid, boll))
    p.append(f'<line x1="{px0}" y1="{ymap(closes[-1]):.1f}" x2="{px0 + pw}" y2="{ymap(closes[-1]):.1f}" stroke="#F8FAFC" stroke-dasharray="2 3"/>')
    if kind == "crosshair":
        cx = px0 + 30.5 * slot
        p.append(f'<line x1="{cx:.1f}" y1="{py0}" x2="{cx:.1f}" y2="{py0 + ph}" stroke="#94A3B8" stroke-dasharray="3 3"/>')
        p.append(f'<rect x="{cx + 6:.1f}" y="{py0 + 8}" width="182" height="24" rx="4" fill="#0B1220" stroke="#94A3B8"/>')
        p.append(f'<text x="{cx + 14:.1f}" y="{py0 + 25}" fill="#E2E8F0" font-size="12">第 280 根 @ 10:10（十字光标）</text>')
    # volume panel
    VX, VY, VW, VH = 22, 628, 1276, 110
    p.append(f'<rect x="{VX}" y="{VY}" width="{VW}" height="{VH}" rx="6" fill="{panel}" stroke="{line}"/>')
    for i in range(n):
        h = 12 + ((i * 37 + seed * 11) % 58)
        col = "#C15448" if closes[i] >= (closes[i - 1] if i else closes[i]) else "#4E9A63"
        x = px0 + (i + 0.5) * slot
        p.append(f'<rect x="{x - slot * 0.31:.1f}" y="{VY + VH - 8 - h}" width="{slot * 0.62:.1f}" height="{h}" fill="{col}"/>')
    p.append(f'<text x="{px0 - 6}" y="{VY + 18}" fill="{axis}" font-size="10" text-anchor="end">1.2M</text>')
    # sub panel
    SX, SY, SW, SH = 22, 744, 1276, 92
    p.append(f'<rect x="{SX}" y="{SY}" width="{SW}" height="{SH}" rx="6" fill="{panel}" stroke="{line}"/>')
    spy0, sph = SY + 8, SH - 16
    p.append(f'<text x="{px0 - 6}" y="{SY + 18}" fill="{axis}" font-size="10" text-anchor="end">{"100/0" if kind != "indicators" else "MACD"}</text>')
    if kind == "indicators":
        zy = spy0 + sph / 2
        p.append(f'<line x1="{px0}" y1="{zy:.1f}" x2="{px0 + pw}" y2="{zy:.1f}" stroke="{line}"/>')
        for i in range(n):
            hv = math.sin((i + 3) * 0.5) * 18
            x = px0 + (i + 0.5) * slot
            col = "#C15448" if hv >= 0 else "#4E9A63"
            p.append(f'<rect x="{x - 2:.1f}" y="{min(zy, zy - hv):.1f}" width="4" height="{max(1.0, abs(hv)):.1f}" fill="{col}"/>')
        mline = [math.sin((i + 3) * 0.5) * 20 for i in range(n)]
        sline = [math.sin((i + 1) * 0.5) * 15 for i in range(n)]
        pts = " ".join(f"{px0 + (i + 0.5) * slot:.1f},{spy0 + sph / 2 - mline[i]:.1f}" for i in range(n))
        p.append(f'<polyline points="{pts}" fill="none" stroke="{macd}" stroke-width="1.5"/>')
        pts = " ".join(f"{px0 + (i + 0.5) * slot:.1f},{spy0 + sph / 2 - sline[i]:.1f}" for i in range(n))
        p.append(f'<polyline points="{pts}" fill="none" stroke="{sig}" stroke-width="1.5"/>')
    else:
        rv = [50 + 32 * math.sin((i + seed) * 0.23) for i in range(n)]
        pts = " ".join(f"{px0 + (i + 0.5) * slot:.1f},{spy0 + (100 - rv[i]) / 100 * sph:.1f}" for i in range(n))
        p.append(f'<polyline points="{pts}" fill="none" stroke="{rsi}" stroke-width="1.5"/>')
    # legend strip
    p.append(f'<rect x="16" y="846" width="1288" height="40" rx="6" fill="{panel}" stroke="{line}"/>')
    p.append(f'<text x="28" y="871" fill="{txt}" font-size="12">XHG · 星港综合指数  1006.42  +6.42 (+0.64%)   MA5 1004.11  MA20 1001.73  EMA12 1003.02  EMA26 1000.88  RSI14 58.27  MACD 0.412 / 信号 0.301 / 柱 0.111  BOLL 1001.73 / 1005.9 / 997.5  VWAP 1002.64</text>')
    p.append('</svg>')
    return "\n".join(p) + "\n"


def png_wire(kind, path):
    from PIL import Image, ImageDraw, ImageFont
    W, H = 1440, 900
    img = Image.new("RGB", (W, H), rgb(COLORS["bg"]))
    d = ImageDraw.Draw(img)
    try:
        f12 = ImageFont.load_default(size=12)
        f14 = ImageFont.load_default(size=14)
        f18 = ImageFont.load_default(size=18)
    except Exception:
        f12 = f14 = f18 = ImageFont.load_default()
    d.rectangle([0, 0, W, 84], fill=rgb("#0D1526"))
    d.line([0, 84, W, 84], fill=rgb(COLORS["grid"]))
    titles = {"overview": "XHG Market Board - overview wireframe (1440x900)",
              "crosshair": "XHG Market Board - crosshair wireframe (1440x900)",
              "indicators": "XHG Market Board - BOLL + MACD wireframe (1440x900)"}
    d.text((16, 12), titles[kind], fill=rgb("#F8FAFC"), font=f18)
    d.text((16, 48), "Symbol [XHG]  TF [1m]  [x]MA5  [x]MA20  [ ]BOLL  Sub [RSI(14)]  [Zoom+] [Zoom-] [<] [>] [Live]", fill=rgb(COLORS["muted"]), font=f12)
    stats = ["Day 1", "Open 1004.21", "High 1012.88", "Low 999.37", "Prev 1000.00", "Vol 1,284,560", "Chg +6.42", "Pct +0.64%"]
    d.rounded_rectangle([16, 94, 1304, 142], radius=6, fill=rgb(COLORS["panel"]), outline=rgb(COLORS["grid"]))
    for i, s in enumerate(stats):
        d.text((30 + i * 158, 110), s, fill=rgb(COLORS["up"]) if s.startswith("Chg +") or s.startswith("Pct +") else rgb(COLORS["text"]), font=f14)
    MX, MY, MW, MH = 22, 152, 1276, 470
    d.rounded_rectangle([MX, MY, MX + MW, MY + MH], radius=6, fill=rgb(COLORS["panel"]), outline=rgb(COLORS["grid"]))
    px0, py0, pw, ph = MX + 58, MY + 12, MW - 74, MH - 58
    d.rectangle([px0, py0, px0 + pw, py0 + ph], fill=rgb(COLORS["panel"]))
    for g in range(5):
        y = int(py0 + ph * g / 4)
        d.line([px0, y, px0 + pw, y], fill=rgb(COLORS["grid"]))
        d.text((px0 - 46, y - 6), "%d" % (1016 - g * 12), fill=rgb(COLORS["axis"]), font=f12)
    import math
    seed = {"overview": 11, "crosshair": 23, "indicators": 37}[kind]
    n = 60
    slot = pw / n
    base = 1000.0
    closes = []
    for i in range(n):
        base = base + math.sin((i + seed) * 0.37) * 2.1 + math.cos((i + seed) * 0.11) * 0.9
        closes.append(base)
    def ymap(v):
        return py0 + (1016 - v) / 50.0 * ph
    for i, c in enumerate(closes):
        o = closes[i - 1] if i else c - 0.8
        hi = max(o, c) + 1.4 + (i % 3) * 0.4
        lo = min(o, c) - 1.3 - (i % 2) * 0.5
        col = rgb(COLORS["up"] if c >= o else COLORS["down"])
        x = px0 + (i + 0.5) * slot
        d.line([x, ymap(hi), x, ymap(lo)], fill=col)
        y1, y2 = sorted((ymap(o), ymap(c)))
        d.rectangle([x - slot * 0.31, y1, x + slot * 0.31, max(y1 + 1, y2)], fill=col)
    def draw_line(vals, color, width=2):
        col = rgb(color)
        prev = None
        for i, v in enumerate(vals):
            if v is None:
                prev = None
                continue
            pt = (px0 + (i + 0.5) * slot, ymap(v))
            if prev:
                d.line([prev, pt], fill=col, width=width)
            prev = pt
    draw_line([None if i < 4 else sum(closes[i - 4:i + 1]) / 5 for i in range(n)], COLORS["ma5"])
    ma20 = [None if i < 19 else sum(closes[i - 19:i + 1]) / 20 for i in range(n)]
    draw_line(ma20, COLORS["ma20"])
    if kind == "indicators":
        draw_line([None if v is None else v + 2.2 for v in ma20], COLORS["bollBand"])
        draw_line([None if v is None else v - 2.2 for v in ma20], COLORS["bollBand"])
        draw_line(ma20, COLORS["bollMid"])
    ly = int(ymap(closes[-1]))
    d.line([px0, ly, px0 + pw, ly], fill=rgb(COLORS["lastLine"]))
    if kind == "crosshair":
        cx = int(px0 + 30.5 * slot)
        for yy in range(py0, py0 + ph, 6):
            d.line([cx, yy, cx, yy + 3], fill=rgb(COLORS["cross"]) )
        d.rectangle([cx + 6, py0 + 8, cx + 190, py0 + 32], fill=rgb(COLORS["bg"]), outline=rgb(COLORS["cross"]))
        d.text((cx + 12, py0 + 13), "bar 280 @ 10:10 crosshair", fill=rgb(COLORS["text"]), font=f12)
    # volume
    VY, VH = 628, 110
    d.rounded_rectangle([22, VY, 1298, VY + VH], radius=6, fill=rgb(COLORS["panel"]), outline=rgb(COLORS["grid"]))
    for i in range(n):
        h = 12 + ((i * 37 + seed * 11) % 58)
        col = rgb(COLORS["volUp"] if closes[i] >= (closes[i - 1] if i else closes[i]) else COLORS["volDown"])
        x = px0 + (i + 0.5) * slot
        d.rectangle([x - slot * 0.31, VY + VH - 8 - h, x + slot * 0.31, VY + VH - 8], fill=col)
    d.text((px0 - 46, VY + 12), "1.2M", fill=rgb(COLORS["axis"]), font=f12)
    # sub
    SY, SH = 744, 92
    d.rounded_rectangle([22, SY, 1298, SY + SH], radius=6, fill=rgb(COLORS["panel"]), outline=rgb(COLORS["grid"]))
    spy0, sph = SY + 10, SH - 20
    if kind == "indicators":
        zy = spy0 + sph / 2
        d.line([px0, zy, px0 + pw, zy], fill=rgb(COLORS["grid"]))
        for i in range(n):
            hv = math.sin((i + 3) * 0.5) * 18
            x = px0 + (i + 0.5) * slot
            col = rgb(COLORS["histUp"] if hv >= 0 else COLORS["histDown"])
            d.rectangle([x - 2, min(zy, zy - hv), x + 2, max(zy + 1, zy - hv)], fill=col)
        for scale, color in ((20, COLORS["macd"]), (15, COLORS["signal"])):
            prev = None
            for i in range(n):
                pt = (px0 + (i + 0.5) * slot, spy0 + sph / 2 - math.sin((i + (3 if scale == 20 else 1)) * 0.5) * scale)
                if prev:
                    d.line([prev, pt], fill=rgb(color), width=2)
                prev = pt
        d.text((px0 - 46, SY + 12), "MACD", fill=rgb(COLORS["axis"]), font=f12)
    else:
        prev = None
        for i in range(n):
            rv = 50 + 32 * math.sin((i + seed) * 0.23)
            pt = (px0 + (i + 0.5) * slot, spy0 + (100 - rv) / 100 * sph)
            if prev:
                d.line([prev, pt], fill=rgb(COLORS["rsi"]), width=2)
            prev = pt
        d.text((px0 - 46, SY + 12), "RSI 50", fill=rgb(COLORS["axis"]), font=f12)
    d.rounded_rectangle([16, 846, 1304, 886], radius=6, fill=rgb(COLORS["panel"]), outline=rgb(COLORS["grid"]))
    d.text((28, 860), "XHG 1006.42 +6.42 (+0.64%)  MA5 1004.11  MA20 1001.73  EMA12 1003.02  EMA26 1000.88  RSI14 58.27  MACD 0.412/0.301/0.111  BOLL 1001.73  VWAP 1002.64", fill=rgb(COLORS["text"]), font=f12)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, format="PNG", optimize=False)


def assets():
    out = {
        "task/data/market-config.json": build_config().encode("utf-8"),
        "task/data/inputs/scenarios.json": build_scenarios().encode("utf-8"),
        "solution/reference/tests/fixtures/engine-goldens.json": build_fixture().encode("utf-8"),
    }
    for kind in ("overview", "crosshair", "indicators"):
        out["task/docs/wireframes/%s.svg" % kind] = svg_wire(kind).encode("utf-8")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    files = assets()
    WIRES.mkdir(parents=True, exist_ok=True)
    FIX.mkdir(parents=True, exist_ok=True)
    if args.check:
        bad = []
        for rel, data in sorted(files.items()):
            p = ROOT / rel
            if not p.is_file() or p.read_bytes() != data:
                bad.append(rel)
        for kind in ("overview", "crosshair", "indicators"):
            p = WIRES / ("%s.png" % kind)
            if not p.is_file() or p.stat().st_size < 3000:
                bad.append("task/docs/wireframes/%s.png" % kind)
        print("gen_assets check: %s (%d text assets + 3 PNG wireframes)" % ("OK" if not bad else "FAIL", len(files)))
        if bad:
            print("  bad:", ", ".join(bad))
        sys.exit(0 if not bad else 1)
    for rel, data in sorted(files.items()):
        p = ROOT / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    for kind in ("overview", "crosshair", "indicators"):
        png_wire(kind, WIRES / ("%s.png" % kind))
    print("gen_assets: wrote %d text assets + 3 PNG wireframes" % len(files))
    for rel in sorted(files):
        print("  %8d  %s" % ((ROOT / rel).stat().st_size, rel))
    for kind in ("overview", "crosshair", "indicators"):
        rel = "task/docs/wireframes/%s.png" % kind
        print("  %8d  %s" % ((ROOT / rel).stat().st_size, rel))


if __name__ == "__main__":
    main()
