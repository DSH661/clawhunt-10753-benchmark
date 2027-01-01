/* ============================================================
 * engine_alt.js — ALT variant: second correct implementation of the
 * MARKET_SPEC v1 engine (closure + state object style, no prototypes).
 *
 * Replaces js/engine.js (drop-in for MSEngine.Engine / LAYOUT / getStreams).
 * Written independently from the reference engine's prototype structure:
 * all state lives in one plain object `st`, helpers are standalone closures,
 * and snapshots are assembled through a different code path. Semantics are
 * identical to MARKET_SPEC v1 (zero-tolerance snapshots must pass 52/52).
 * ============================================================ */
(function (root) {
  'use strict';

  var LAYOUT = {
    main: { w: 1200, h: 640, plot: { left: 64, top: 8, width: 1116, height: 492 } },
    vol:  { w: 1200, h: 140, plot: { left: 64, top: 10, width: 1116, height: 120 } },
    sub:  { w: 1200, h: 180, plot: { left: 64, top: 8, width: 1116, height: 152 } }
  };

  var cache = {};
  function getStreams(seed) {
    if (Object.prototype.hasOwnProperty.call(cache, seed)) return cache[seed];
    var D = root.MSData, out = {};
    for (var k = 0; k < D.SYMBOLS.length; k++) {
      if (D.SYMBOLS[k].kind === 'stock') out[D.SYMBOLS[k].code] = D.genStream(D.SYMBOLS[k].code);
    }
    out.XHG = D.genIndex(out);
    cache[seed] = out;
    return out;
  }

  function defaultOverlays() { return { ma5: true, ma20: true, boll: false, sub: 'rsi' }; }

  function rebuild(st) {
    var D = root.MSData;
    var S = getStreams(st.seed)[st.symbol];
    st.bars1m = D.aggregate1m(S.prices, S.vols, D.TOTAL_BARS, st.revealed * D.TICKS_PER_BAR);
    if (st.timeframe === '1') { st.bars = st.bars1m; return; }
    st.bars = D.aggregate(st.bars1m, parseInt(st.timeframe, 10));
  }

  function homeViewport(st) {
    var n = st.bars.length;
    st.viewport = { first: n > 60 ? n - 60 : 0, last: n - 1 };
  }

  function span(st) { return st.viewport.last - st.viewport.first + 1; }

  function fmtBar(D, b) {
    return { i: b.i | 0, t: b.t, o: D.r3(b.o), h: D.r3(b.h), l: D.r3(b.l), c: D.r3(b.c), v: D.r3(b.v), so: !!b.so };
  }

  function fmtInd(D, ind) {
    var out = {};
    Object.keys(ind).forEach(function (key) {
      var val = ind[key];
      out[key] = (val === null || val === undefined) ? null : D.r3(val);
    });
    return out;
  }

  function viewExtremes(st) {
    var lo = st.bars[st.viewport.first].l, hi = st.bars[st.viewport.first].h;
    for (var idx = st.viewport.first + 1; idx <= st.viewport.last; idx++) {
      var bar = st.bars[idx];
      if (bar.h > hi) hi = bar.h;
      if (bar.l < lo) lo = bar.l;
    }
    return [lo, hi];
  }

  function daySummary(st) {
    var D = root.MSData;
    var lastMin = st.revealed - 1;
    var today = Math.floor(lastMin / D.MIN_PER_DAY);
    var first = null, hi = null, lo = null, cl = 0, vol = 0, prevCl = null;
    for (var i = 0; i <= lastMin; i++) {
      var b = st.bars1m[i];
      var d = Math.floor(b.i / D.MIN_PER_DAY);
      if (d < today) prevCl = b.c;
      if (d === today) {
        if (first === null) first = b.o;
        if (hi === null || b.h > hi) hi = b.h;
        if (lo === null || b.l < lo) lo = b.l;
        cl = b.c;
        vol += b.v;
      }
    }
    if (first === null) { first = st.bars1m[0].o; hi = st.bars1m[0].h; lo = st.bars1m[0].l; cl = st.bars1m[0].c; }
    if (prevCl === null) prevCl = st.bars1m[0].o;
    var diff = cl - prevCl;
    return {
      day: today, open: D.r3(first), high: D.r3(hi), low: D.r3(lo), close: D.r3(cl), vol: D.r3(vol),
      prevClose: D.r3(prevCl), change: D.r3(diff), changePct: D.r3(prevCl !== 0 ? (diff / prevCl) * 100.0 : 0.0)
    };
  }

  function makeSnapshot(st) {
    var D = root.MSData, I = root.MSInd;
    var visible = [];
    for (var k = st.viewport.first; k <= st.viewport.last; k++) visible.push(fmtBar(D, st.bars[k]));
    var n = st.bars.length;
    var tail = st.bars[n - 1];
    var prev = n >= 2 ? st.bars[n - 2].c : tail.c;
    var delta = tail.c - prev;
    var legend = {
      last: fmtBar(D, tail), prevClose: D.r3(prev), change: D.r3(delta),
      changePct: D.r3(prev !== 0 ? (delta / prev) * 100.0 : 0.0)
    };
    var latestInd = fmtInd(D, I.allAt(st.bars, n - 1));
    Object.keys(latestInd).forEach(function (key) { legend[key] = latestInd[key]; });
    var cursor = null;
    if (st.crosshair !== null) {
      cursor = { index: st.crosshair | 0, bar: fmtBar(D, st.bars[st.crosshair]) };
      var ci = fmtInd(D, I.allAt(st.bars, st.crosshair));
      Object.keys(ci).forEach(function (key) { cursor[key] = ci[key]; });
    }
    var ext = viewExtremes(st);
    return {
      format: 'ms-snapshot-v1', seed: st.seed, symbol: st.symbol, timeframe: st.timeframe,
      tickIndex: st.revealed * D.TICKS_PER_BAR, revealedBars: st.revealed, totalBars: D.TOTAL_BARS,
      barCount: n, viewport: { first: st.viewport.first, last: st.viewport.last }, bars: visible,
      legend: legend, crosshair: cursor, ymin: D.r3(ext[0]), ymax: D.r3(ext[1]),
      dayStats: daySummary(st), layout: LAYOUT
    };
  }

  function Engine(initialSeed) {
    var st = {
      seed: null, symbol: null, timeframe: '1', revealed: 0, follow: true,
      viewport: { first: 0, last: 0 }, crosshair: null, overlays: defaultOverlays(),
      bars1m: [], bars: []
    };

    var api = {
      reset: function (seed, opts) {
        opts = opts || {};
        var D = root.MSData;
        st.seed = (seed | 0) >>> 0;
        st.symbol = opts.symbol || 'XHG';
        st.timeframe = String(opts.timeframe || '1');
        st.revealed = 300;
        st.follow = true;
        st.crosshair = null;
        st.overlays = defaultOverlays();
        if (opts.overlays) {
          Object.keys(opts.overlays).forEach(function (key) { st.overlays[key] = opts.overlays[key]; });
        }
        rebuild(st);
        homeViewport(st);
        return makeSnapshot(st);
      },
      loadSymbol: function (code) {
        st.symbol = code;
        rebuild(st);
        homeViewport(st);
        return makeSnapshot(st);
      },
      setTimeframe: function (tf) {
        st.timeframe = String(tf);
        rebuild(st);
        homeViewport(st);
        return makeSnapshot(st);
      },
      advance: function (steps) {
        var D = root.MSData;
        var before = span(st);
        st.revealed = Math.min(D.TOTAL_BARS, st.revealed + (steps | 0));
        rebuild(st);
        if (st.follow) {
          var n = st.bars.length;
          st.viewport = { first: n > before ? n - before : 0, last: n - 1 };
        }
        return makeSnapshot(st);
      },
      setViewport: function (first, last) {
        var f = Math.max(0, first | 0);
        var l = Math.min(st.bars.length - 1, last | 0);
        if (f > l) f = l;
        st.viewport = { first: f, last: l };
        st.follow = false;
        return makeSnapshot(st);
      },
      panBar: function (delta) {
        var d = delta | 0, lastIdx = st.bars.length - 1;
        var f = st.viewport.first + d, l = st.viewport.last + d;
        if (f < 0) { l -= f; f = 0; }
        if (l > lastIdx) { f -= (l - lastIdx); l = lastIdx; }
        st.viewport = { first: Math.max(0, f), last: Math.min(lastIdx, l) };
        st.follow = false;
        return makeSnapshot(st);
      },
      zoomIn: function () {
        var keep = st.viewport.last;
        var target = Math.max(10, Math.floor(span(st) / 2));
        if (st.follow) st.viewport = { first: Math.max(0, st.bars.length - target), last: st.bars.length - 1 };
        else st.viewport = { first: Math.max(0, keep - target + 1), last: keep };
        return makeSnapshot(st);
      },
      zoomOut: function () {
        var keep = st.viewport.last;
        var target = Math.min(st.bars.length, span(st) * 2);
        if (st.follow) st.viewport = { first: Math.max(0, st.bars.length - target), last: st.bars.length - 1 };
        else st.viewport = { first: Math.max(0, keep - target + 1), last: keep };
        return makeSnapshot(st);
      },
      setCrosshair: function (index) {
        var idx = index | 0;
        st.crosshair = (idx < 0 || idx > st.bars.length - 1) ? null : idx;
        return makeSnapshot(st);
      },
      setOverlays: function (patch) {
        for (var key in patch) if (Object.prototype.hasOwnProperty.call(patch, key)) st.overlays[key] = patch[key];
        return makeSnapshot(st);
      },
      snapshot: function () { return makeSnapshot(st); },
      dayStats: function () { return daySummary(st); },
      _barsFor: function () { rebuild(st); },
      _defaultViewport: function () { homeViewport(st); },
      _yminmax: function () { var e = viewExtremes(st); return { ymin: e[0], ymax: e[1] }; }
    };

    Object.defineProperties(api, {
      seed: { get: function () { return st.seed; }, set: function (v) { st.seed = v; }, enumerable: true },
      symbol: { get: function () { return st.symbol; }, set: function (v) { st.symbol = v; }, enumerable: true },
      timeframe: { get: function () { return st.timeframe; }, set: function (v) { st.timeframe = String(v); }, enumerable: true },
      revealed: { get: function () { return st.revealed; }, set: function (v) { st.revealed = v; }, enumerable: true },
      follow: { get: function () { return st.follow; }, set: function (v) { st.follow = !!v; }, enumerable: true },
      viewport: { get: function () { return st.viewport; }, set: function (v) { st.viewport = v; }, enumerable: true },
      crosshair: { get: function () { return st.crosshair; }, set: function (v) { st.crosshair = v; }, enumerable: true },
      overlays: { get: function () { return st.overlays; }, set: function (v) { st.overlays = v; }, enumerable: true },
      bars1m: { get: function () { return st.bars1m; }, enumerable: true },
      bars: { get: function () { return st.bars; }, enumerable: true }
    });

    if (initialSeed !== undefined && initialSeed !== null) api.reset(initialSeed);
    return api;
  }

  var api = { Engine: Engine, LAYOUT: LAYOUT, getStreams: getStreams };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.MSEngine = api;
})(typeof self !== 'undefined' ? self : this);
