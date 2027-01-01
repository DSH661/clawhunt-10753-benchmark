/* ============================================================
 * ms-data.js — deterministic synthetic market tick engine
 * （「行情走势数据看板」基准题 · MARKET_SPEC v1）
 *
 * 契约：本文件是数据生成的唯一权威（与 verifier/oracle.py 独立实现
 * 逐位一致）。数据路径只允许 + - * / floor 与 √ ，禁止随机数函数/
 * 系统时间/三角/对数/指数，保证 JS 与 Python (IEEE-754 double) 零容差一致。
 * ============================================================ */
(function (root) {
  'use strict';

  var SEED_BASE = 0x5EED2028; /* 固定种子基准（题号 #02028 的纪念值） */

  var TICKS_PER_BAR = 60;   /* 每根 1 分钟 bar 60 个 tick（每秒 1 个） */
  var MIN_PER_DAY = 240;    /* 上午 120 分钟 + 下午 120 分钟 */
  var MORNING = 120;        /* 09:30–11:30：p ∈ [0,120) */
  var WARMUP_BARS = 120;    /* 隐藏预热：第 0 个交易日（完整上下午），可见行情从第 1 个交易日 09:30 开始 */
  var DAYS = 10;            /* 可见行情 10 个交易日 */
  var BASE_MS = 1776695400000; /* 第 1 根预热 bar（epoch 分钟 0）的开盘时刻（合成日历） */

  /* 60 档分钟下标 p → 相对 09:30 的分钟偏移（午休 90 分钟跳空：13:00 = +210） */
  function minuteOffset(p) { return (p < MORNING ? p : p + 90); }

  /* 六只合成行情标的。XHG 为加权指数：成分股收盘路径不存在于本表，指数由成分逐 tick 合成。 */
  var SYMBOLS = [
    { code: 'XHG', name: '星港综合指数', kind: 'index', startPrice: 1000.00 },
    { code: 'BLE', name: '蓝湾科技',   kind: 'stock', startPrice: 88.40,  weight: 9, mu: 0.0000035,  sigma: 0.00060, baseVol: 1200, volSpan: 900 },
    { code: 'HSE', name: '红杉能源',   kind: 'stock', startPrice: 54.20,  weight: 7, mu: -0.0000012, sigma: 0.00045, baseVol: 1800, volSpan: 1400 },
    { code: 'JGA', name: '金谷农业',   kind: 'stock', startPrice: 21.75,  weight: 5, mu: 0.0000010,  sigma: 0.00038, baseVol: 900,  volSpan: 700 },
    { code: 'QLM', name: '青林制造',   kind: 'stock', startPrice: 132.60, weight: 4, mu: 0.0000006,  sigma: 0.00052, baseVol: 600,  volSpan: 500 },
    { code: 'WVN', name: '万维网络',   kind: 'stock', startPrice: 47.90,  weight: 6, mu: 0.0000022,  sigma: 0.00070, baseVol: 1500, volSpan: 1200 }
  ];

  /* 指数除数：使成分股基期加权均值 = 1000.00。与 oracle.py 公式逐位一致。 */
  var W = SYMBOLS.filter(function (s) { return s.kind === 'stock'; });
  var DIVISOR = (W[0].weight * W[0].startPrice + W[1].weight * W[1].startPrice + W[2].weight * W[2].startPrice +
                 W[3].weight * W[3].startPrice + W[4].weight * W[4].startPrice) / 1000.0;

  var TOTAL_BARS = WARMUP_BARS + DAYS * MIN_PER_DAY;

  /* ---------------- PRNG：mulberry32（0x6D2B79F5 版本，31 位整数状态） ---------------- */
  function mulberry32(seed) {
    var a = (seed | 0) >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) | 0;
      var t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  /* 种子表：XHG=基准, BLE..WVN=基准+1..+5 */
  function seedFor(code) {
    for (var i = 0; i < SYMBOLS.length; i++) {
      if (SYMBOLS[i].code === code) return (SEED_BASE + i) >>> 0;
    }
    throw new Error('unknown symbol ' + code);
  }

  /* 合成标准正态近似：4 个均匀之和缩放（仅 + - *，无超越函数，跨语言逐位一致） */
  var Z_K = 1.7320508075688772; /* √3 常数 */
  function zScore(u) {
    return (u[0] + u[1] + u[2] + u[3] - 2.0) * Z_K;
  }

  /* 单 tick 价格推进：p' = max(0.5, p * (1 + mu + sigma*z)) */
  function stepPrice(p, mu, sigma, u) {
    var z = zScore(u);
    var q = p * (1.0 + mu + sigma * z);
    return q < 0.5 ? 0.5 : q;
  }

  /* 生成一条标的的完整 tick 流（含预热），返回 {prices: Float64Array, vols: Float64Array} */
  function genStream(code) {
    var sym = null, si = -1;
    for (var i = 0; i < SYMBOLS.length; i++) {
      if (SYMBOLS[i].code === code) { sym = SYMBOLS[i]; si = i; break; }
    }
    if (!sym) throw new Error('unknown symbol ' + code);
    if (sym.kind === 'index') throw new Error('index has no own stream: use genIndex');
    var rnd = mulberry32(seedFor(code));
    var n = TOTAL_BARS * TICKS_PER_BAR;
    var prices = new Float64Array(n);
    var vols = new Float64Array(n);
    var p = sym.startPrice;
    for (var t = 0; t < n; t++) {
      p = stepPrice(p, sym.mu, sym.sigma, [rnd(), rnd(), rnd(), rnd()]);
      prices[t] = p;
      vols[t] = sym.baseVol + (rnd() * sym.volSpan | 0);
    }
    return { prices: prices, vols: vols };
  }

  /* 指数 stream：逐 tick = (Σ w_i · p_i) / DIVISOR；量 = 成分量之和 */
  function genIndex(streams) {
    var n = TOTAL_BARS * TICKS_PER_BAR;
    var prices = new Float64Array(n);
    var vols = new Float64Array(n);
    for (var t = 0; t < n; t++) {
      var acc = 0.0, vsum = 0.0;
      for (var k = 0; k < W.length; k++) {
        acc = acc + W[k].weight * streams[W[k].code].prices[t];
        vsum = vsum + streams[W[k].code].vols[t];
      }
      prices[t] = acc / DIVISOR;
      vols[t] = vsum;
    }
    return { prices: prices, vols: vols };
  }

  /* ---------------- bar 时间轴 ---------------- */
  function dayOf(i) { return (i / MIN_PER_DAY) | 0; }
  function minuteOf(i) { return i % MIN_PER_DAY; }

  /* 第 i 根 1 分钟 bar 的开盘时刻（ms，合成日历） */
  function openMs(i) {
    return BASE_MS + (dayOf(i) * 86400000) + (minuteOffset(minuteOf(i)) * 60000);
  }

  /* 第 i 根 bar 是否为新交易时段的第一根（上午 09:30 或下午 13:00） */
  function isSessionOpen(i) {
    var p = minuteOf(i);
    return p === 0 || p === MORNING;
  }

  /* ---------------- 1 分钟聚合 ---------------- */
  function makeBar(i, prices, vols, t0) {
    var o = prices[t0], h = prices[t0], l = prices[t0], c = prices[t0], v = vols[t0];
    for (var j = 1; j < TICKS_PER_BAR; j++) {
      var p = prices[t0 + j];
      if (p > h) h = p;
      if (p < l) l = p;
      c = p;
      v = v + vols[t0 + j];
    }
    return { i: i, t: openMs(i), o: o, h: h, l: l, c: c, v: v, so: isSessionOpen(i) };
  }

  /* 前 toTick 个 tick 中，第 i 根 bar 已收到的 tick 数（未完成 bar 的边界） */
  function ticksSeen(i, toTick) {
    var start = i * TICKS_PER_BAR;
    if (toTick <= start) return 0;
    var got = toTick - start;
    return got > TICKS_PER_BAR ? TICKS_PER_BAR : got;
  }

  /* 聚合 1 分钟 bar 流（第 0..nbars-1 根），toTick 截断最后一根未完成 bar */
  function aggregate1m(prices, vols, nbars, toTick) {
    var bars = [];
    for (var i = 0; i < nbars; i++) {
      var got = ticksSeen(i, toTick);
      if (got === 0) break;
      var t0 = i * TICKS_PER_BAR;
      var o = prices[t0], h = prices[t0], l = prices[t0], c = prices[t0], v = vols[t0];
      for (var j = 1; j < got; j++) {
        var p = prices[t0 + j];
        if (p > h) h = p;
        if (p < l) l = p;
        c = p;
        v = v + vols[t0 + j];
      }
      bars.push({ i: i, t: openMs(i), o: o, h: h, l: l, c: c, v: v, so: isSessionOpen(i) });
    }
    return bars;
  }

  /* 时段感知的多周期聚合：从 1 分钟 bars 聚合为 tf 分钟 bars（不跨午休/隔夜） */
  function aggregate(bars1m, tf) {
    var bucketsPerDay = (MIN_PER_DAY / tf) | 0;
    var out = [];
    var curKey = null, cur = null;
    for (var k = 0; k < bars1m.length; k++) {
      var b = bars1m[k];
      var p = minuteOf(b.i);
      var inDay = (p < MORNING ? p : p - MORNING);
      var dayBucket = ((inDay / tf) | 0) + (p < MORNING ? 0 : bucketsPerDay);
      var key = dayOf(b.i) * (2 * bucketsPerDay) + dayBucket;
      if (key !== curKey) {
        if (cur) out.push(cur);
        cur = { i: b.i, t: b.t, o: b.o, h: b.h, l: b.l, c: b.c, v: b.v, so: b.so };
        curKey = key;
      } else {
        if (b.h > cur.h) cur.h = b.h;
        if (b.l < cur.l) cur.l = b.l;
        cur.c = b.c;
        cur.v = cur.v + b.v;
      }
    }
    if (cur) out.push(cur);
    return out;
  }

  /* 3 位小数输出舍入（契约 r3：floor(v*1000+0.5)/1000，与 oracle.py 一致；负数同样适用） */
  function r3(v) { return Math.floor(v * 1000 + 0.5) / 1000; }

  var api = {
    SEED_BASE: SEED_BASE,
    TICKS_PER_BAR: TICKS_PER_BAR,
    MIN_PER_DAY: MIN_PER_DAY,
    MORNING: MORNING,
    WARMUP_BARS: WARMUP_BARS,
    DAYS: DAYS,
    BASE_MS: BASE_MS,
    TOTAL_BARS: TOTAL_BARS,
    SYMBOLS: SYMBOLS,
    DIVISOR: DIVISOR,
    mulberry32: mulberry32,
    seedFor: seedFor,
    genStream: genStream,
    genIndex: genIndex,
    openMs: openMs,
    isSessionOpen: isSessionOpen,
    aggregate1m: aggregate1m,
    aggregate: aggregate,
    r3: r3
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.MSData = api;
})(typeof self !== 'undefined' ? self : this);
