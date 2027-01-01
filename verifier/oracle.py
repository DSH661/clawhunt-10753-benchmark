#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Independent Python oracle for the #10753「行情走势数据看板」task (MARKET_SPEC v1).

Implements the market data generator, session-aware multi-timeframe aggregation,
indicator library, engine state machine and ms-snapshot-v1 semantics *from scratch*
(no code shared with the JS reference). Pure standard library, deterministic.

Data-path parity contract: only + - * / floor and sqrt (IEEE correctly rounded);
no transcendental functions, no wall clock, no random module.
"""

from __future__ import annotations

import math

SEED_BASE = 0x5EED2028
TICKS_PER_BAR = 60
MIN_PER_DAY = 240
MORNING = 120
WARMUP_BARS = 120
DAYS = 10
BASE_MS = 1776695400000
TOTAL_BARS = WARMUP_BARS + DAYS * MIN_PER_DAY

SYMBOLS = [
    {"code": "XHG", "name": "星港综合指数", "kind": "index", "startPrice": 1000.00},
    {"code": "BLE", "name": "蓝湾科技", "kind": "stock", "startPrice": 88.40, "weight": 9, "mu": 0.0000035, "sigma": 0.00060, "baseVol": 1200, "volSpan": 900},
    {"code": "HSE", "name": "红杉能源", "kind": "stock", "startPrice": 54.20, "weight": 7, "mu": -0.0000012, "sigma": 0.00045, "baseVol": 1800, "volSpan": 1400},
    {"code": "JGA", "name": "金谷农业", "kind": "stock", "startPrice": 21.75, "weight": 5, "mu": 0.0000010, "sigma": 0.00038, "baseVol": 900, "volSpan": 700},
    {"code": "QLM", "name": "青林制造", "kind": "stock", "startPrice": 132.60, "weight": 4, "mu": 0.0000006, "sigma": 0.00052, "baseVol": 600, "volSpan": 500},
    {"code": "WVN", "name": "万维网络", "kind": "stock", "startPrice": 47.90, "weight": 6, "mu": 0.0000022, "sigma": 0.00070, "baseVol": 1500, "volSpan": 1200},
]
_STOCKS = [s for s in SYMBOLS if s["kind"] == "stock"]
DIVISOR = sum(s["weight"] * s["startPrice"] for s in _STOCKS) / 1000.0

MASK32 = 0xFFFFFFFF


def _u32(v: int) -> int:
    return v & MASK32


def mulberry32(seed: int):
    """mulberry32 (0x6D2B79F5) — 逐位复刻 JS 版本（Math.imul 有符号 32 位乘法）。"""
    a = _u32(seed)

    def imul(x: int, y: int) -> int:
        # JS Math.imul：C-like 32 位有符号乘法
        x = x & MASK32
        y = y & MASK32
        if x >= 0x80000000:
            x -= 0x100000000
        if y >= 0x80000000:
            y -= 0x100000000
        r = (x * y) & MASK32
        return r if r < 0x80000000 else r - 0x100000000

    def step() -> float:
        nonlocal a
        a = _u32(a + 0x6D2B79F5)
        t = imul(a ^ (a >> 15), 1 | a)                          # a 无符号：>> 15 零填充，同 JS >>>
        t2 = imul((t & MASK32) ^ ((t & MASK32) >> 7), 61 | t)   # t 有符号：移位前用位型
        t = ((t + t2) & MASK32) ^ (t & MASK32)                  # (t + imul(...)) 经 ToInt32 后 ^ t
        if t >= 0x80000000:
            t -= 0x100000000
        return _u32(t ^ ((t & MASK32) >> 14)) / 4294967296.0

    return step


def seed_for(code: str) -> int:
    for i, s in enumerate(SYMBOLS):
        if s["code"] == code:
            return _u32(SEED_BASE + i)


Z_K = 1.7320508075688772


def z_score(u) -> float:
    return (u[0] + u[1] + u[2] + u[3] - 2.0) * Z_K


def step_price(p: float, mu: float, sigma: float, u) -> float:
    z = z_score(u)
    q = p * (1.0 + mu + sigma * z)
    return q if q >= 0.5 else 0.5


def gen_stream(code: str):
    sym = next(s for s in SYMBOLS if s["code"] == code)
    if sym["kind"] == "index":
        raise ValueError("index has no own stream")
    rnd = mulberry32(seed_for(code))
    n = TOTAL_BARS * TICKS_PER_BAR
    prices = [0.0] * n
    vols = [0.0] * n
    p = sym["startPrice"]
    for t in range(n):
        p = step_price(p, sym["mu"], sym["sigma"], (rnd(), rnd(), rnd(), rnd()))
        prices[t] = p
        vols[t] = float(sym["baseVol"] + int(rnd() * sym["volSpan"]))
    return prices, vols


def gen_index(streams):
    n = TOTAL_BARS * TICKS_PER_BAR
    prices = [0.0] * n
    vols = [0.0] * n
    for t in range(n):
        acc = 0.0
        vsum = 0.0
        for s in _STOCKS:
            acc = acc + s["weight"] * streams[s["code"]][0][t]
            vsum = vsum + streams[s["code"]][1][t]
        prices[t] = acc / DIVISOR
        vols[t] = vsum
    return prices, vols


def day_of(i: int) -> int:
    return i // MIN_PER_DAY


def minute_of(i: int) -> int:
    return i % MIN_PER_DAY


def minute_offset(p: int) -> int:
    return p if p < MORNING else p + 90


def open_ms(i: int) -> int:
    return BASE_MS + day_of(i) * 86400000 + minute_offset(minute_of(i)) * 60000


def is_session_open(i: int) -> bool:
    p = minute_of(i)
    return p == 0 or p == MORNING


def ticks_seen(i: int, to_tick: int) -> int:
    start = i * TICKS_PER_BAR
    if to_tick <= start:
        return 0
    got = to_tick - start
    return TICKS_PER_BAR if got > TICKS_PER_BAR else got


def aggregate1m(prices, vols, nbars: int, to_tick: int):
    bars = []
    for i in range(nbars):
        got = ticks_seen(i, to_tick)
        if got == 0:
            break
        t0 = i * TICKS_PER_BAR
        o = h = l = c = prices[t0]
        v = vols[t0]
        for j in range(1, got):
            p = prices[t0 + j]
            if p > h:
                h = p
            if p < l:
                l = p
            c = p
            v = v + vols[t0 + j]
        bars.append({"i": i, "t": open_ms(i), "o": o, "h": h, "l": l, "c": c, "v": v, "so": is_session_open(i)})
    return bars


def aggregate(bars1m, tf: int):
    buckets = (MIN_PER_DAY // tf)
    out = []
    cur_key = None
    cur = None
    for b in bars1m:
        p = minute_of(b["i"])
        in_day = p if p < MORNING else p - MORNING
        day_bucket = (in_day // tf) + (0 if p < MORNING else buckets)
        key = day_of(b["i"]) * (2 * buckets) + day_bucket
        if key != cur_key:
            if cur is not None:
                out.append(cur)
            cur = {"i": b["i"], "t": b["t"], "o": b["o"], "h": b["h"], "l": b["l"], "c": b["c"], "v": b["v"], "so": b["so"]}
            cur_key = key
        else:
            if b["h"] > cur["h"]:
                cur["h"] = b["h"]
            if b["l"] < cur["l"]:
                cur["l"] = b["l"]
            cur["c"] = b["c"]
            cur["v"] = cur["v"] + b["v"]
    if cur is not None:
        out.append(cur)
    return out


def r3(v: float) -> float:
    return math.floor(v * 1000.0 + 0.5) / 1000.0


# ---------------------------------------------------------------- indicators
def sma(bars, n: int, end=None):
    end = len(bars) - 1 if end is None else end
    if end < n - 1 or n <= 0:
        return None
    s = 0.0
    for i in range(end - n + 1, end + 1):
        s = s + bars[i]["c"]
    return s / n


def ema_series(bars, n: int):
    out = [None] * len(bars)
    if len(bars) < n:
        return out
    s = 0.0
    for i in range(n):
        s = s + bars[i]["c"]
    val = s / n
    out[n - 1] = val
    k = 2.0 / (n + 1.0)
    for i in range(n, len(bars)):
        val = val + (bars[i]["c"] - val) * k
        out[i] = val
    return out


def ema_at(bars, n: int, end=None):
    end = len(bars) - 1 if end is None else end
    s = ema_series(bars, n)
    return s[end]


def rsi_at(bars, n: int, end=None):
    end = len(bars) - 1 if end is None else end
    if end < n or n <= 0 or n > len(bars):
        return None
    avg_g = 0.0
    avg_l = 0.0
    for i in range(1, end + 1):
        d = bars[i]["c"] - bars[i - 1]["c"]
        g = d if d > 0 else 0.0
        l = -d if d < 0 else 0.0
        if i <= n:
            avg_g = avg_g + g
            avg_l = avg_l + l
            if i == n:
                avg_g = avg_g / n
                avg_l = avg_l / n
        else:
            avg_g = (avg_g * (n - 1) + g) / n
            avg_l = (avg_l * (n - 1) + l) / n
    if avg_l == 0.0 and avg_g == 0.0:
        return 50.0
    if avg_l == 0.0:
        return 100.0
    return 100.0 - 100.0 / (1.0 + avg_g / avg_l)


def macd_series(bars):
    n = len(bars)
    fast = ema_series(bars, 12)
    slow = ema_series(bars, 26)
    line = [None] * n
    for i in range(n):
        if fast[i] is None or slow[i] is None:
            line[i] = None
        else:
            line[i] = fast[i] - slow[i]
    signal = [None] * n
    hist = [None] * n
    first_valid = 25
    s = 0.0
    cnt = 0
    val = None
    k = 2.0 / (9.0 + 1.0)
    for j in range(first_valid, n):
        if line[j] is None:
            signal[j] = None
            hist[j] = None
            continue
        if cnt < 9:
            s = s + line[j]
            cnt += 1
            if cnt == 9:
                val = s / 9.0
                signal[j] = val
                hist[j] = line[j] - val
            else:
                signal[j] = None
                hist[j] = None
        else:
            val = val + (line[j] - val) * k
            signal[j] = val
            hist[j] = line[j] - val
    return line, signal, hist


def macd_at(bars, end=None):
    end = len(bars) - 1 if end is None else end
    m = macd_series(bars)
    if m[0][end] is None:
        return None
    return [m[0][end], m[1][end], m[2][end]]


def boll_at(bars, n=20, mult=2.0, end=None):
    end = len(bars) - 1 if end is None else end
    if end < n - 1:
        return None
    s = 0.0
    for i in range(end - n + 1, end + 1):
        s = s + bars[i]["c"]
    mid = s / n
    acc = 0.0
    for j in range(end - n + 1, end + 1):
        d = bars[j]["c"] - mid
        acc = acc + d * d
    sd = math.sqrt(acc / n)
    return [mid - mult * sd, mid, mid + mult * sd]


def vwap_series(bars):
    n = len(bars)
    out = [None] * n
    num = 0.0
    den = 0.0
    for i in range(n):
        if bars[i]["so"]:
            num = 0.0
            den = 0.0
        tp = (bars[i]["h"] + bars[i]["l"] + bars[i]["c"]) / 3.0
        num = num + tp * bars[i]["v"]
        den = den + bars[i]["v"]
        out[i] = None if den == 0.0 else num / den
    return out


def vwap_at(bars, end=None):
    end = len(bars) - 1 if end is None else end
    return vwap_series(bars)[end]


def _ind(bars, end=None):
    end = len(bars) - 1 if end is None else end
    m = macd_at(bars, end)
    b = boll_at(bars, 20, 2.0, end)
    return {
        "sma5": sma(bars, 5, end),
        "sma20": sma(bars, 20, end),
        "ema12": ema_at(bars, 12, end),
        "ema26": ema_at(bars, 26, end),
        "rsi14": rsi_at(bars, 14, end),
        "macd": m[0] if m else None,
        "macdSignal": m[1] if m else None,
        "macdHist": m[2] if m else None,
        "bollMid": b[1] if b else None,
        "bollUp": b[2] if b else None,
        "bollDown": b[0] if b else None,
        "vwap": vwap_at(bars, end),
    }


# ---------------------------------------------------------------- engine
STREAM_CACHE = {}


def get_streams(seed: int):
    key = seed
    if key in STREAM_CACHE:
        return STREAM_CACHE[key]
    streams = {s["code"]: gen_stream(s["code"]) for s in _STOCKS}
    streams["XHG"] = gen_index(streams)
    STREAM_CACHE[key] = streams
    return streams


LAYOUT = {
    "main": {"w": 1200, "h": 640, "plot": {"left": 64, "top": 8, "width": 1116, "height": 492}},
    "vol": {"w": 1200, "h": 140, "plot": {"left": 64, "top": 10, "width": 1116, "height": 120}},
    "sub": {"w": 1200, "h": 180, "plot": {"left": 64, "top": 8, "width": 1116, "height": 152}},
}


class Engine:
    def __init__(self, seed=None):
        self.seed = None
        self.symbol = None
        self.timeframe = "1"
        self.revealed = 0
        self.follow = True
        self.viewport = {"first": 0, "last": 0}
        self.crosshair = None
        self.overlays = {"ma5": True, "ma20": True, "boll": False, "sub": "rsi"}
        self.bars1m = []
        self.bars = []
        if seed is not None:
            self.reset(seed)

    def _bars_for(self):
        streams = get_streams(self.seed)
        prices, vols = streams[self.symbol]
        self.bars1m = aggregate1m(prices, vols, TOTAL_BARS, self.revealed * TICKS_PER_BAR)
        self.bars = self.bars1m if self.timeframe == "1" else aggregate(self.bars1m, int(self.timeframe))

    def _viewport_len(self):
        return self.viewport["last"] - self.viewport["first"] + 1

    def reset(self, seed, opts=None):
        opts = opts or {}
        self.seed = int(seed)
        self.symbol = opts.get("symbol", "XHG")
        self.timeframe = str(opts.get("timeframe", "1"))
        self.revealed = 300
        self.follow = True
        self.crosshair = None
        self.overlays = {"ma5": True, "ma20": True, "boll": False, "sub": "rsi"}
        self.overlays.update(opts.get("overlays") or {})
        self._bars_for()
        self.viewport = {"first": max(0, len(self.bars) - 60), "last": len(self.bars) - 1}
        return self.snapshot()

    def load_symbol(self, code):
        self.symbol = code
        self._bars_for()
        self.viewport = {"first": max(0, len(self.bars) - 60), "last": len(self.bars) - 1}
        return self.snapshot()

    def set_timeframe(self, tf):
        self.timeframe = str(tf)
        self._bars_for()
        self.viewport = {"first": max(0, len(self.bars) - 60), "last": len(self.bars) - 1}
        return self.snapshot()

    def advance(self, n):
        self.revealed = min(TOTAL_BARS, self.revealed + int(n))
        self._bars_for()
        if self.follow:
            self.viewport = {"first": max(0, len(self.bars) - self._viewport_len()), "last": len(self.bars) - 1}
        return self.snapshot()

    def set_viewport(self, first, last):
        f = max(0, int(first))
        l = min(len(self.bars) - 1, int(last))
        if f > l:
            f = l
        self.viewport = {"first": f, "last": l}
        self.follow = False
        return self.snapshot()

    def pan_bar(self, delta):
        d = int(delta)
        f = self.viewport["first"] + d
        l = self.viewport["last"] + d
        if f < 0:
            l = l - f
            f = 0
        if l > len(self.bars) - 1:
            f = f - (l - (len(self.bars) - 1))
            l = len(self.bars) - 1
        f = max(0, f)
        l = min(len(self.bars) - 1, l)
        self.viewport = {"first": f, "last": l}
        self.follow = False
        return self.snapshot()

    def zoom_in(self):
        ln = self._viewport_len()
        nl = max(10, int(ln / 2))
        if self.follow:
            self.viewport = {"first": max(0, len(self.bars) - nl), "last": len(self.bars) - 1}
        else:
            last = self.viewport["last"]
            first = max(0, last - nl + 1)
            self.viewport = {"first": first, "last": last}
        return self.snapshot()

    def zoom_out(self):
        ln = self._viewport_len()
        nl = min(len(self.bars), ln * 2)
        if self.follow:
            self.viewport = {"first": max(0, len(self.bars) - nl), "last": len(self.bars) - 1}
        else:
            last = self.viewport["last"]
            first = max(0, last - nl + 1)
            self.viewport = {"first": first, "last": last}
        return self.snapshot()

    def set_crosshair(self, index):
        idx = int(index)
        if idx < 0 or idx > len(self.bars) - 1:
            idx = None
        self.crosshair = idx
        return self.snapshot()

    def set_overlays(self, o):
        self.overlays = dict(self.overlays)
        self.overlays.update(o)
        return self.snapshot()

    def _bar_out(self, b):
        return {"i": int(b["i"]), "t": int(b["t"]), "o": r3(b["o"]), "h": r3(b["h"]),
                "l": r3(b["l"]), "c": r3(b["c"]), "v": r3(b["v"]), "so": bool(b["so"])}

    def _yminmax(self):
        f, l = self.viewport["first"], self.viewport["last"]
        ymax = self.bars[f]["h"]
        ymin = self.bars[f]["l"]
        for k in range(f + 1, l + 1):
            if self.bars[k]["h"] > ymax:
                ymax = self.bars[k]["h"]
            if self.bars[k]["l"] < ymin:
                ymin = self.bars[k]["l"]
        return ymin, ymax

    snapshot_cache = None

    def _ind_out(self, end):
        d = _ind(self.bars, end)
        return {k: (None if v is None else r3(float(v))) for k, v in d.items()}

    def day_stats(self):
        last1m = self.revealed - 1
        day = last1m // MIN_PER_DAY
        o = h = l = None
        c = 0.0
        v = 0.0
        prev = None
        for i in range(0, last1m + 1):
            b = self.bars1m[i]
            if b["i"] // MIN_PER_DAY < day:
                prev = b["c"]
            if b["i"] // MIN_PER_DAY == day:
                if o is None:
                    o = b["o"]
                if h is None or b["h"] > h:
                    h = b["h"]
                if l is None or b["l"] < l:
                    l = b["l"]
                c = b["c"]
                v = v + b["v"]
        if o is None:
            o = h = l = c = self.bars1m[0]["o"]
        if prev is None:
            prev = self.bars1m[0]["o"]
        chg = c - prev
        return {
            "day": int(day),
            "open": r3(o), "high": r3(h), "low": r3(l), "close": r3(c),
            "vol": r3(v), "prevClose": r3(prev),
            "change": r3(chg), "changePct": r3((chg / prev) * 100.0 if prev != 0 else 0.0),
        }

    def snapshot(self):
        vb = []
        for k in range(self.viewport["first"], self.viewport["last"] + 1):
            vb.append(self._bar_out(self.bars[k]))
        last_idx = len(self.bars) - 1
        prev_close = self.bars[last_idx - 1]["c"] if last_idx >= 1 else self.bars[last_idx]["c"]
        lastc = self.bars[last_idx]["c"]
        change = lastc - prev_close
        changepct = (change / prev_close) * 100.0 if prev_close != 0 else 0.0
        legend = {
            "last": self._bar_out(self.bars[last_idx]),
            "prevClose": r3(prev_close),
            "change": r3(change),
            "changePct": r3(changepct),
        }
        ind = self._ind_out(last_idx)
        for k, v in ind.items():
            legend[k] = v
        ch = None
        if self.crosshair is not None:
            b = self.bars[self.crosshair]
            ch_ind = self._ind_out(self.crosshair)
            ch = {"index": int(self.crosshair), "bar": self._bar_out(b)}
            for k, v in ch_ind.items():
                ch[k] = v
        ymin, ymax = self._yminmax()
        return {
            "format": "ms-snapshot-v1",
            "seed": int(self.seed),
            "symbol": str(self.symbol),
            "timeframe": str(self.timeframe),
            "tickIndex": int(self.revealed * TICKS_PER_BAR),
            "revealedBars": int(self.revealed),
            "totalBars": int(TOTAL_BARS),
            "barCount": int(len(self.bars)),
            "viewport": {"first": int(self.viewport["first"]), "last": int(self.viewport["last"])},
            "bars": vb,
            "legend": legend,
            "crosshair": ch,
            "ymin": r3(ymin),
            "ymax": r3(ymax),
            "dayStats": self.day_stats(),
            "layout": LAYOUT,
        }


def run_ops(seed, ops):
    """Execute a scenario script against a fresh engine; return (captured_snaps, final_snap)."""
    eng = Engine()
    captures = {i for i, op in enumerate(ops) if op[0] == "capture"}
    snaps = {}
    out_index = 0
    final = None
    for op in ops:
        name = op[0]
        if name == "capture":
            snaps[out_index] = eng.snapshot()
            out_index += 1
            continue
        if name == "reset":
            eng.reset(op[1], op[2] if len(op) > 2 else None)
        elif name == "advance":
            eng.advance(op[1])
        elif name == "loadSymbol":
            eng.load_symbol(op[1])
        elif name == "setTimeframe":
            eng.set_timeframe(op[1])
        elif name == "setViewport":
            eng.set_viewport(op[1], op[2])
        elif name == "panBar":
            eng.pan_bar(op[1])
        elif name == "zoomIn":
            eng.zoom_in()
        elif name == "zoomOut":
            eng.zoom_out()
        elif name == "crosshair":
            eng.set_crosshair(op[1])
        elif name == "setOverlays":
            eng.set_overlays(op[1])
        else:
            raise ValueError("unknown op %s" % name)
        final = eng
    return snaps, final
