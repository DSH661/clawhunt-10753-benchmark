/* ============================================================
 * ms-engine.js — 行情引擎状态机（MARKET_SPEC v1）
 *
 * 与 verifier/oracle.py 的 Engine 语义逐位一致：
 *   reset(seed, opts) / loadSymbol / setTimeframe / advance /
 *   setViewport / panBar / zoomIn / zoomOut / setCrosshair /
 *   setOverlays / snapshot
 * snapshot 输出 ms-snapshot-v1，全部浮点字段经 r3 舍入。
 * ============================================================ */
(function (root) {
  'use strict';

  var LAYOUT = {
    main: { w: 1200, h: 640, plot: { left: 64, top: 8, width: 1116, height: 492 } },
    vol:  { w: 1200, h: 140, plot: { left: 64, top: 10, width: 1116, height: 120 } },
    sub:  { w: 1200, h: 180, plot: { left: 64, top: 8, width: 1116, height: 152 } }
  };

  var streamCache = {};
  function getStreams(seed) {
    if (streamCache[seed]) return streamCache[seed];
    var streams = {};
    var D = root.MSData;
    for (var i = 0; i < D.SYMBOLS.length; i++) {
      var s = D.SYMBOLS[i];
      if (s.kind === 'stock') streams[s.code] = D.genStream(s.code);
    }
    streams.XHG = D.genIndex(streams);
    streamCache[seed] = streams;
    return streams;
  }

  function Engine(seed) {
    this.seed = null;
    this.symbol = null;
    this.timeframe = '1';
    this.revealed = 0;
    this.follow = true;
    this.viewport = { first: 0, last: 0 };
    this.crosshair = null;
    this.overlays = { ma5: true, ma20: true, boll: false, sub: 'rsi' };
    this.bars1m = [];
    this.bars = [];
    if (seed !== undefined && seed !== null) this.reset(seed);
  }

  Engine.prototype._barsFor = function () {
    var D = root.MSData;
    var streams = getStreams(this.seed);
    var st = streams[this.symbol];
    this.bars1m = D.aggregate1m(st.prices, st.vols, D.TOTAL_BARS, this.revealed * D.TICKS_PER_BAR);
    this.bars = (this.timeframe === '1') ? this.bars1m : D.aggregate(this.bars1m, parseInt(this.timeframe, 10));
  };

  Engine.prototype._vlen = function () {
    return this.viewport.last - this.viewport.first + 1;
  };

  Engine.prototype._defaultViewport = function () {
    this.viewport = {
      first: Math.max(0, this.bars.length - 60),
      last: this.bars.length - 1
    };
  };

  Engine.prototype.reset = function (seed, opts) {
    opts = opts || {};
    var D = root.MSData;
    this.seed = (seed | 0) >>> 0;
    this.symbol = opts.symbol || 'XHG';
    this.timeframe = String(opts.timeframe || '1');
    this.revealed = 300;
    this.follow = true;
    this.crosshair = null;
    this.overlays = {
      ma5: opts.overlays && opts.overlays.ma5 !== undefined ? !!opts.overlays.ma5 : true,
      ma20: opts.overlays && opts.overlays.ma20 !== undefined ? !!opts.overlays.ma20 : true,
      boll: opts.overlays && opts.overlays.boll !== undefined ? !!opts.overlays.boll : false,
      sub: (opts.overlays && opts.overlays.sub) || 'rsi'
    };
    void D;
    this._barsFor();
    this._defaultViewport();
    return this.snapshot();
  };

  Engine.prototype.loadSymbol = function (code) {
    this.symbol = code;
    this._barsFor();
    this._defaultViewport();
    return this.snapshot();
  };

  Engine.prototype.setTimeframe = function (tf) {
    this.timeframe = String(tf);
    this._barsFor();
    this._defaultViewport();
    return this.snapshot();
  };

  Engine.prototype.advance = function (n) {
    var D = root.MSData;
    this.revealed = Math.min(D.TOTAL_BARS, this.revealed + (n | 0));
    this._barsFor();
    if (this.follow) {
      this.viewport = {
        first: Math.max(0, this.bars.length - this._vlen()),
        last: this.bars.length - 1
      };
    }
    return this.snapshot();
  };

  Engine.prototype.setViewport = function (first, last) {
    var f = Math.max(0, first | 0);
    var l = Math.min(this.bars.length - 1, last | 0);
    if (f > l) f = l;
    this.viewport = { first: f, last: l };
    this.follow = false;
    return this.snapshot();
  };

  Engine.prototype.panBar = function (delta) {
    var d = delta | 0;
    var f = this.viewport.first + d;
    var l = this.viewport.last + d;
    if (f < 0) { l = l - f; f = 0; }
    if (l > this.bars.length - 1) { f = f - (l - (this.bars.length - 1)); l = this.bars.length - 1; }
    f = Math.max(0, f);
    l = Math.min(this.bars.length - 1, l);
    this.viewport = { first: f, last: l };
    this.follow = false;
    return this.snapshot();
  };

  Engine.prototype.zoomIn = function () {
    var ln = this._vlen();
    var nl = Math.max(10, Math.floor(ln / 2));
    if (this.follow) this.viewport = { first: Math.max(0, this.bars.length - nl), last: this.bars.length - 1 };
    else { var last = this.viewport.last; this.viewport = { first: Math.max(0, last - nl + 1), last: last }; }
    return this.snapshot();
  };

  Engine.prototype.zoomOut = function () {
    var ln = this._vlen();
    var nl = Math.min(this.bars.length, ln * 2);
    if (this.follow) this.viewport = { first: Math.max(0, this.bars.length - nl), last: this.bars.length - 1 };
    else { var last = this.viewport.last; this.viewport = { first: Math.max(0, last - nl + 1), last: last }; }
    return this.snapshot();
  };

  Engine.prototype.setCrosshair = function (index) {
    var idx = index | 0;
    this.crosshair = (idx < 0 || idx > this.bars.length - 1) ? null : idx;
    return this.snapshot();
  };

  Engine.prototype.setOverlays = function (o) {
    var k;
    for (k in o) if (o.hasOwnProperty(k)) this.overlays[k] = o[k];
    return this.snapshot();
  };

  Engine.prototype._barOut = function (b) {
    var D = root.MSData;
    return {
      i: b.i | 0, t: b.t,
      o: D.r3(b.o), h: D.r3(b.h), l: D.r3(b.l), c: D.r3(b.c),
      v: D.r3(b.v), so: !!b.so
    };
  };

  Engine.prototype._yminmax = function () {
    var f = this.viewport.first, l = this.viewport.last;
    var ymax = this.bars[f].h, ymin = this.bars[f].l;
    for (var k = f + 1; k <= l; k++) {
      if (this.bars[k].h > ymax) ymax = this.bars[k].h;
      if (this.bars[k].l < ymin) ymin = this.bars[k].l;
    }
    return { ymin: ymin, ymax: ymax };
  };

  Engine.prototype._indOut = function (ind) {
    var D = root.MSData;
    var out = {};
    for (var k in ind) {
      out[k] = (ind[k] === null || ind[k] === undefined) ? null : D.r3(ind[k]);
    }
    return out;
  };

  /* 当日（最后一个已揭示 bar 所属交易日）统计：开/高/低/收/量/前收/涨跌 */
  Engine.prototype.dayStats = function () {
    var D = root.MSData;
    var last1m = this.revealed - 1;
    var day = Math.floor(last1m / D.MIN_PER_DAY);
    var o = null, h = null, l = null, c = 0, v = 0;
    var prev = null;
    for (var i = 0; i <= last1m; i++) {
      var b = this.bars1m[i];
      if (Math.floor(b.i / D.MIN_PER_DAY) < day) prev = b.c;
      if (Math.floor(b.i / D.MIN_PER_DAY) === day) {
        if (o === null) o = b.o;
        if (h === null || b.h > h) h = b.h;
        if (l === null || b.l < l) l = b.l;
        c = b.c;
        v = v + b.v;
      }
    }
    if (o === null) { o = this.bars1m[0].o; h = this.bars1m[0].h; l = this.bars1m[0].l; c = this.bars1m[0].c; }
    if (prev === null) prev = this.bars1m[0].o;
    var chg = c - prev;
    return {
      day: day,
      open: D.r3(o), high: D.r3(h), low: D.r3(l), close: D.r3(c),
      vol: D.r3(v), prevClose: D.r3(prev),
      change: D.r3(chg), changePct: D.r3((prev !== 0) ? (chg / prev) * 100.0 : 0.0)
    };
  };

  Engine.prototype.snapshot = function () {
    var D = root.MSData, I = root.MSInd;
    var vb = [];
    for (var k = this.viewport.first; k <= this.viewport.last; k++) vb.push(this._barOut(this.bars[k]));
    var lastIdx = this.bars.length - 1;
    var prevClose = (lastIdx >= 1) ? this.bars[lastIdx - 1].c : this.bars[lastIdx].c;
    var lastc = this.bars[lastIdx].c;
    var change = lastc - prevClose;
    var changePct = (prevClose !== 0) ? (change / prevClose) * 100.0 : 0.0;
    var legend = {
      last: this._barOut(this.bars[lastIdx]),
      prevClose: D.r3(prevClose),
      change: D.r3(change),
      changePct: D.r3(changePct)
    };
    var ind = this._indOut(I.allAt(this.bars, lastIdx));
    var kk;
    for (kk in ind) legend[kk] = ind[kk];
    var ch = null;
    if (this.crosshair !== null && this.crosshair !== undefined) {
      ch = { index: this.crosshair | 0, bar: this._barOut(this.bars[this.crosshair]) };
      var ci = this._indOut(I.allAt(this.bars, this.crosshair));
      for (kk in ci) ch[kk] = ci[kk];
    }
    var ym = this._yminmax();
    return {
      format: 'ms-snapshot-v1',
      seed: this.seed,
      symbol: this.symbol,
      timeframe: this.timeframe,
      tickIndex: this.revealed * D.TICKS_PER_BAR,
      revealedBars: this.revealed,
      totalBars: D.TOTAL_BARS,
      barCount: this.bars.length,
      viewport: { first: this.viewport.first, last: this.viewport.last },
      bars: vb,
      legend: legend,
      crosshair: ch,
      ymin: D.r3(ym.ymin),
      ymax: D.r3(ym.ymax),
      dayStats: this.dayStats(),
      layout: LAYOUT
    };
  };

  var api = { Engine: Engine, LAYOUT: LAYOUT, getStreams: getStreams };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.MSEngine = api;
})(typeof self !== 'undefined' ? self : this);
