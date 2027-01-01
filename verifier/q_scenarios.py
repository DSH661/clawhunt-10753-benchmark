#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Q-group scenario definitions for #10753「行情走势数据看板」(MARKET_SPEC v1).

20 scripted scenarios (Q01-Q20) executed against window.__scope in headless Chrome
and compared zero-tolerance with the independent Python oracle (verifier/oracle.py).
The same definitions are exported (without expected values) as public sample inputs
in task/data/inputs/scenarios.json (a subset) and baked into verifier/goldens.json.
"""
from __future__ import annotations

SEED = 20260228
SEED2 = 20260302
DEFAULT_OPTS = {"symbol": "XHG", "timeframe": "1"}


def reset(seed=SEED, symbol="XHG", timeframe="1", overlays=None):
    opts = {"symbol": symbol, "timeframe": timeframe}
    if overlays is not None:
        opts["overlays"] = overlays
    return ["reset", seed, opts]


CAP = ["capture"]

SCENARIOS = [
    {"id": "Q01", "title": "默认 reset(20260228)：XHG/1 分/已揭示 300 根/视口 60 根/全套指标与当日统计",
     "ops": [reset()]},
    {"id": "Q02", "title": "流式推进 60 根（revealed 360）：跟随视口右移、当日统计与指标更新",
     "ops": [reset(), ["advance", 60]]},
    {"id": "Q03", "title": "推进 180 根（revealed 480）：第 1 个可见交易日收盘边界（240 根）",
     "ops": [reset(), ["advance", 180]]},
    {"id": "Q04", "title": "推进 181 根（revealed 481）：跨入第 2 个交易日首根（前收/交易日切换）",
     "ops": [reset(), ["advance", 181]]},
    {"id": "Q05", "title": "5 分钟周期 + 推进 120 根（revealed 420）：午休/隔夜不跨段聚合",
     "ops": [reset(timeframe="5"), ["advance", 120]]},
    {"id": "Q06", "title": "30 分钟周期 + 推进 400 根（revealed 700）：多日聚合与指标",
     "ops": [reset(timeframe="30"), ["advance", 400]]},
    {"id": "Q07", "title": "60 分钟周期 + 推进 600 根（revealed 900）：长周期聚合与 VWAP 时段重置",
     "ops": [reset(timeframe="60"), ["advance", 600]]},
    {"id": "Q08", "title": "成分股 BLE/1 分 + 另一 seed 20260302 + 推进 25 根",
     "ops": [reset(seed=SEED2, symbol="BLE"), ["advance", 25]]},
    {"id": "Q09", "title": "HSE/5 分 + 推进 700 根：成分股长流聚合",
     "ops": [reset(symbol="HSE", timeframe="5"), ["advance", 700]]},
    {"id": "Q10", "title": "JGA/15 分 + 推进 1000 根：15 分钟聚合与 MACD/BOLL 指标链",
     "ops": [reset(symbol="JGA", timeframe="15"), ["advance", 1000]]},
    {"id": "Q11", "title": "QLM/30 分 + 推进 1200 根：30 分钟长历史指标",
     "ops": [reset(symbol="QLM", timeframe="30"), ["advance", 1200]]},
    {"id": "Q12", "title": "WVN→切标的 XHG→切 60 分→切回 1 分：四阶段 capture 链",
     "ops": [reset(symbol="WVN"), ["advance", 300], CAP,
             ["loadSymbol", "XHG"], CAP,
             ["setTimeframe", "60"], CAP,
             ["setTimeframe", "1"], CAP]},
    {"id": "Q13", "title": "推进 600 根后 放大×2 / 缩小×2：follow 视口长度与右端锁定",
     "ops": [reset(), ["advance", 600], ["zoomIn"], CAP, ["zoomIn"], CAP,
             ["zoomOut"], CAP, ["zoomOut"], CAP]},
    {"id": "Q14", "title": "平移夹取：panBar(-50) / panBar(-5000) 左界 / panBar(9999) 右界",
     "ops": [reset(), ["advance", 600], ["panBar", -50], CAP,
             ["panBar", -5000], CAP, ["panBar", 9999], CAP]},
    {"id": "Q15", "title": "setViewport(100,333) / 反向 (500,100) 归一为单根 / 再 panBar(30)",
     "ops": [reset(), ["advance", 900], ["setViewport", 100, 333], CAP,
             ["setViewport", 500, 100], CAP, ["panBar", 30], CAP]},
    {"id": "Q16", "title": "十字光标 100 / 450 / 越界 9999 / -1：光标 bar 与指标零容差、越界归 null",
     "ops": [reset(), ["advance", 500], ["crosshair", 100], CAP, ["crosshair", 450], CAP,
             ["crosshair", 9999], CAP, ["crosshair", -1], CAP]},
    {"id": "Q17", "title": "overlays 切换 BOLL+MACD → 关闭 MA/副图 → 推进 1 根并平移",
     "ops": [reset(), ["advance", 300], ["setOverlays", {"boll": True, "sub": "macd"}], CAP,
             ["setOverlays", {"ma5": False, "ma20": False, "sub": "off"}], CAP,
             ["advance", 1], ["panBar", -5], CAP]},
    {"id": "Q18", "title": "推进 1259 根（revealed 1559）：第 6 个可见交易日内长流",
     "ops": [reset(), ["advance", 1259]]},
    {"id": "Q19", "title": "越界推进封顶 2520 根 + 缩小×2：全量数据边界与 seed 记录",
     "ops": [reset(seed=SEED2), ["advance", 1499], ["advance", 1000], ["zoomOut"], ["zoomOut"]]},
    {"id": "Q20", "title": "BLE/60 分 推进 2000 → 切 5 分 推进 100 → 光标 450 → 放大 → 左移 20 → 覆盖层 → 推进 7（两次 capture）",
     "ops": [reset(symbol="BLE", timeframe="60"), ["advance", 2000], ["setTimeframe", "5"],
             ["advance", 100], ["crosshair", 450], ["zoomIn"], ["panBar", -20],
             ["setOverlays", {"boll": True, "sub": "macd"}], CAP, ["advance", 7], CAP]},
]

assert len(SCENARIOS) == 20
assert [s["id"] for s in SCENARIOS] == ["Q%02d" % i for i in range(1, 21)]
