/* ============================================================
 * ms-app.js — DOM 装配 / 交互 / window.__scope 测试接口
 * （MARKET_SPEC v1 DOM 契约：所有 id 见 task/docs/MARKET_SPEC.md §6）
 * ============================================================ */
(function () {
  'use strict';

  var DEFAULT_SEED = 20260228;
  var LS_KEY = 'ms_board_layout';
  var engine = null;
  var liveTimer = null;
  var lastLiveTs = 0;
  var LIVE_INTERVAL_MS = 300;

  function $(id) { return document.getElementById(id); }

  function fmtTime(ms) {
    var totalMin = Math.floor(ms / 60000);
    var hh = Math.floor(totalMin / 60) % 24;
    var mm = totalMin % 60;
    return (hh < 10 ? '0' + hh : String(hh)) + ':' + (mm < 10 ? '0' + mm : String(mm));
  }

  function fmtDay(day) { return '第 ' + day + ' 日'; }

  function setText(id, txt) {
    var el = $(id);
    if (el) el.textContent = txt;
  }

  function colorize(el, signed) {
    if (!el) return;
    el.classList.remove('up', 'down', 'flat');
    if (signed > 0) el.classList.add('up');
    else if (signed < 0) el.classList.add('down');
    else el.classList.add('flat');
  }

  function persist() {
    try {
      var st = {
        symbol: engine.symbol, timeframe: engine.timeframe, sub: engine.overlays.sub,
        ma5: !!engine.overlays.ma5, ma20: !!engine.overlays.ma20, boll: !!engine.overlays.boll
      };
      window.localStorage.setItem(LS_KEY, JSON.stringify(st));
    } catch (e) { /* localStorage 不可用时静默降级 */ }
  }

  function restore() {
    try {
      var raw = window.localStorage.getItem(LS_KEY);
      if (!raw) return;
      var st = JSON.parse(raw);
      if (st && typeof st === 'object') {
        if (st.symbol) engine.symbol = st.symbol;
        if (st.timeframe) engine.timeframe = String(st.timeframe);
        engine.overlays.sub = (st.sub === 'macd' || st.sub === 'off') ? st.sub : 'rsi';
        engine.overlays.ma5 = st.ma5 !== false;
        engine.overlays.ma20 = st.ma20 !== false;
        engine.overlays.boll = !!st.boll;
        engine._barsFor();
        engine._defaultViewport();
      }
    } catch (e) { /* ignore */ }
  }

  function uiFromEngine() {
    var D = window.MSData, I = window.MSInd, CH = window.MSChart;
    var s = engine.snapshot();
    var lg = s.legend;
    setText('lg-symbol', s.symbol + ' · ' + (D.SYMBOLS.find(function (x) { return x.code === s.symbol; }) || {}).name);
    if (lg) {
      setText('lg-last', CH.fmtPrice(lg.last.c, 2));
      setText('lg-change', (lg.change >= 0 ? '+' : '') + CH.fmtPrice(lg.change, 2));
      setText('lg-change-pct', (lg.changePct >= 0 ? '+' : '') + CH.fmtPct(lg.changePct));
      colorize($('lg-change'), lg.change);
      colorize($('lg-change-pct'), lg.changePct);
      /* 十字光标激活时，OHLCV 与指标行跟随光标 bar；否则显示最新 bar 的 legend */
      var src = s.crosshair ? s.crosshair : lg;
      var srcBar = s.crosshair ? s.crosshair.bar : lg.last;
      setText('lg-open', CH.fmtPrice(srcBar.o, 2));
      setText('lg-high', CH.fmtPrice(srcBar.h, 2));
      setText('lg-low', CH.fmtPrice(srcBar.l, 2));
      setText('lg-vol', CH.fmtLarge(srcBar.v));
      var put = function (id, v, digits) {
        var el = $(id);
        if (!el) return;
        el.textContent = (v === null || v === undefined) ? '—' : CH.fmtPrice(v, digits === undefined ? 3 : digits);
        el.classList.remove('hidden');
      };
      put('lg-sma5', src.sma5, 2);
      put('lg-sma20', src.sma20, 2);
      put('lg-ema12', src.ema12, 2);
      put('lg-ema26', src.ema26, 2);
      put('lg-rsi14', src.rsi14, 2);
      put('lg-macd', src.macd, 3);
      put('lg-macd-signal', src.macdSignal, 3);
      put('lg-macd-hist', src.macdHist, 3);
      put('lg-boll-mid', src.bollMid, 2);
      put('lg-boll-up', src.bollUp, 2);
      put('lg-boll-down', src.bollDown, 2);
      put('lg-vwap', src.vwap, 2);
    }
    if (s.crosshair) {
      setText('lg-xhair', '第 ' + s.crosshair.index + ' 根 @ ' + fmtTime(s.crosshair.bar.t) + '（十字光标）');
      $('lg-xhair').classList.remove('hidden');
    } else {
      setText('lg-xhair', '');
      $('lg-xhair').classList.add('hidden');
    }
    var ds = s.dayStats;
    if (ds) {
      setText('st-day', fmtDay(ds.day));
      setText('st-open', CH.fmtPrice(ds.open, 2));
      setText('st-high', CH.fmtPrice(ds.high, 2));
      setText('st-low', CH.fmtPrice(ds.low, 2));
      setText('st-prevclose', CH.fmtPrice(ds.prevClose, 2));
      setText('st-vol', CH.fmtLarge(ds.vol));
      setText('st-chg', (ds.change >= 0 ? '+' : '') + CH.fmtPrice(ds.change, 2));
      setText('st-pct', (ds.changePct >= 0 ? '+' : '') + CH.fmtPct(ds.changePct));
      colorize($('st-chg'), ds.change);
      colorize($('st-pct'), ds.changePct);
    }
    renderQuotes();
    /* 指标行按 overlay 显隐 */
    var rows = {
      'r-sma5': engine.overlays.ma5, 'r-sma20': engine.overlays.ma20,
      'r-boll-mid': engine.overlays.boll, 'r-boll-up': engine.overlays.boll, 'r-boll-down': engine.overlays.boll,
      'r-rsi14': engine.overlays.sub === 'rsi',
      'r-macd': engine.overlays.sub === 'macd', 'r-macd-signal': engine.overlays.sub === 'macd', 'r-macd-hist': engine.overlays.sub === 'macd'
    };
    for (var rid in rows) {
      var el = $(rid);
      if (!el) continue;
      if (rows[rid]) el.classList.remove('hidden'); else el.classList.add('hidden');
    }
    selectSync();
  }

  function renderQuotes() {
    var D = window.MSData, CH = window.MSChart;
    var quotes = [];
    for (var q = 0; q < D.SYMBOLS.length; q++) {
      var sym = D.SYMBOLS[q];
      var streams = window.MSEngine.getStreams(engine.seed);
      var st = streams[sym.code];
      var tot = engine.revealed;
      var bars = D.aggregate1m(st.prices, st.vols, D.TOTAL_BARS, tot * D.TICKS_PER_BAR);
      var last = bars[bars.length - 1];
      var prev = bars.length >= 2 ? bars[bars.length - 2] : null;
      var c = last.c;
      var pc = prev ? prev.c : last.o;
      var chg = c - pc;
      var pct = (pc !== 0) ? (chg / pc) * 100.0 : 0.0;
      quotes.push({ code: sym.code, name: sym.name, last: c, chg: chg, pct: pct, vol: last.v, idx: q });
    }
    if (window.__quoteSort) {
      var sc = window.__quoteSort;
      var dir = sc.dir;
      quotes.sort(function (a, b) {
        var va = a[sc.key], vb = b[sc.key];
        if (sc.key === 'code' || sc.key === 'name') {
          return dir * (va < vb ? -1 : va > vb ? 1 : 0);
        }
        return dir * (va - vb);
      });
    }
    for (var i = 0; i < quotes.length; i++) {
      var q2 = quotes[i];
      /* 与快照 legend 同口径：先 r3 舍入再格式化（零容差） */
      var qc = D.r3(q2.last), qchg = D.r3(q2.chg), qpct = D.r3(q2.pct), qvol = D.r3(q2.vol);
      setText('q-' + q2.code + '-name', q2.name);
      setText('q-' + q2.code + '-last', CH.fmtPrice(qc, 2));
      var chgEl = $('q-' + q2.code + '-chg');
      setText('q-' + q2.code + '-chg', (qchg >= 0 ? '+' : '') + CH.fmtPrice(qchg, 2));
      setText('q-' + q2.code + '-pct', (qpct >= 0 ? '+' : '') + CH.fmtPct(qpct));
      setText('q-' + q2.code + '-vol', CH.fmtLarge(qvol));
      colorize(chgEl, qchg);
      colorize($('q-' + q2.code + '-pct'), qpct);
    }
  }

  function selectSync() {
    var ss = $('symbol-select'), ts = $('tf-select'), sub = $('sub-select');
    if (ss) ss.value = engine.symbol;
    if (ts) ts.value = engine.timeframe;
    if (sub) sub.value = engine.overlays.sub;
    if ($('chk-ma5')) $('chk-ma5').checked = !!engine.overlays.ma5;
    if ($('chk-ma20')) $('chk-ma20').checked = !!engine.overlays.ma20;
    if ($('chk-boll')) $('chk-boll').checked = !!engine.overlays.boll;
    var live = $('btn-live');
    if (live) {
      if (liveTimer) {
        live.textContent = '暂停实时';
        live.classList.add('active');
      } else {
        live.textContent = '开始实时';
        live.classList.remove('active');
      }
      if (engine.revealed >= window.MSData.TOTAL_BARS && !liveTimer) live.disabled = true;
      else live.disabled = false;
    }
  }

  function sync() {
    window.MSChart.render(engine);
    uiFromEngine();
  }

  function crosshairFromEvent(ev) {
    var cv = $('cv-main');
    if (!cv) return;
    var rect = cv.getBoundingClientRect();
    if (rect.width <= 0) return;
    var px = (ev.clientX - rect.left) * (1200 / rect.width);
    var layout = window.MSEngine.LAYOUT.main.plot;
    var vp = engine.viewport;
    var count = vp.last - vp.first + 1;
    var slot = layout.width / count;
    var rel = px - layout.left;
    var k = vp.first + Math.floor(rel / slot);
    if (k < vp.first) k = vp.first;
    if (k > vp.last) k = vp.last;
    engine.setCrosshair(k);
    sync();
  }

  function bindEvents() {
    var ss = $('symbol-select');
    if (ss) ss.addEventListener('change', function () {
      engine.loadSymbol(ss.value); persist(); sync();
    });
    var ts = $('tf-select');
    if (ts) ts.addEventListener('change', function () {
      engine.setTimeframe(ts.value); persist(); sync();
    });
    var sub = $('sub-select');
    if (sub) sub.addEventListener('change', function () {
      engine.setOverlays({ sub: sub.value }); persist(); sync();
    });
    var bindChk = function (id, key) {
      var el = $(id);
      if (el) el.addEventListener('change', function () {
        var o = {}; o[key] = el.checked;
        engine.setOverlays(o); persist(); sync();
      });
    };
    bindChk('chk-ma5', 'ma5');
    bindChk('chk-ma20', 'ma20');
    bindChk('chk-boll', 'boll');
    var zi = $('btn-zoomin');
    if (zi) zi.addEventListener('click', function () { engine.zoomIn(); persist(); sync(); });
    var zo = $('btn-zoomout');
    if (zo) zo.addEventListener('click', function () { engine.zoomOut(); persist(); sync(); });
    var bl = $('btn-left');
    if (bl) bl.addEventListener('click', function () { engine.panBar(-10); sync(); });
    var br = $('btn-right');
    if (br) br.addEventListener('click', function () { engine.panBar(10); sync(); });
    var live = $('btn-live');
    if (live) live.addEventListener('click', function () { toggleLive(); });
    var cv = $('cv-main');
    if (cv) {
      cv.addEventListener('mousemove', crosshairFromEvent);
      cv.addEventListener('mouseleave', function () { engine.setCrosshair(-1); sync(); });
      cv.addEventListener('mousedown', function (ev) {
        var startX = ev.clientX;
        var startF = engine.viewport.first;
        function onMove(e2) {
          var rect = cv.getBoundingClientRect();
          var dxPx = e2.clientX - startX;
          var dxBars = Math.round(-dxPx / Math.max(1, (rect.width / (engine.viewport.last - engine.viewport.first + 1))));
          engine.setViewport(startF + dxBars, engine.viewport.last + dxBars);
          window.MSChart.render(engine);
          uiFromEngine();
        }
        function onUp() {
          window.removeEventListener('mousemove', onMove);
          window.removeEventListener('mouseup', onUp);
          sync();
        }
        window.addEventListener('mousemove', onMove);
        window.addEventListener('mouseup', onUp);
      });
    }
    /* 报价表列头排序 */
    var thead = document.querySelector('#quote-list thead tr');
    if (thead) {
      var cells = thead.querySelectorAll('th[data-sort]');
      for (var i = 0; i < cells.length; i++) {
        cells[i].addEventListener('click', function (ev) {
          var key = ev.currentTarget.getAttribute('data-sort');
          if (window.__quoteSort && window.__quoteSort.key === key) {
            window.__quoteSort.dir = -window.__quoteSort.dir;
          } else {
            window.__quoteSort = { key: key, dir: 1 };
          }
          renderQuotes();
        });
      }
    }
  }

  function toggleLive() {
    if (liveTimer) {
      window.clearInterval(liveTimer);
      liveTimer = null;
      selectSync();
      return;
    }
    if (engine.revealed >= window.MSData.TOTAL_BARS) engine.reset(DEFAULT_SEED);
    var D = window.MSData;
    liveTimer = window.setInterval(function () {
      if (engine.revealed >= D.TOTAL_BARS) {
        window.clearInterval(liveTimer);
        liveTimer = null;
        selectSync();
        sync();
        return;
      }
      engine.advance(1);
      window.MSChart.render(engine);
      uiFromEngine();
    }, LIVE_INTERVAL_MS);
    selectSync();
  }

  /* ---------------- window.__scope（测试/自动化验收接口） ---------------- */
  function makeScope() {
    function wrap(fn) {
      return function () {
        var r = fn.apply(null, arguments);
        sync();
        return r;
      };
    }
    return {
      reset: wrap(function (seed, opts) { return engine.reset(seed, opts); }),
      loadSymbol: wrap(function (code) { return engine.loadSymbol(code); }),
      setTimeframe: wrap(function (tf) { return engine.setTimeframe(tf); }),
      advance: wrap(function (n) { return engine.advance(n); }),
      snapshot: function () { return engine.snapshot(); },
      setViewport: wrap(function (f, l) { return engine.setViewport(f, l); }),
      panBar: wrap(function (d) { return engine.panBar(d); }),
      zoomIn: wrap(function () { return engine.zoomIn(); }),
      zoomOut: wrap(function () { return engine.zoomOut(); }),
      setCrosshair: wrap(function (idx) { return engine.setCrosshair(idx); }),
      setOverlays: wrap(function (o) { return engine.setOverlays(o); }),
      get engine() { return engine; }
    };
  }

  function boot() {
    engine = new window.MSEngine.Engine();
    engine.reset(DEFAULT_SEED);
    restore();
    bindEvents();
    window.__scope = makeScope();
    sync();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})();
