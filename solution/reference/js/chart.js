/* ============================================================
 * ms-chart.js — Canvas 渲染器（MARKET_SPEC v1 布局与配色契约）
 *
 * 三个画布各以固定逻辑分辨率绘制（main 1200×640 / vol 1200×140 / sub 1200×180），
 * CSS 只做缩放。颜色常量为规格的一部分：
 *   bg #0B1220 · grid #1E293B · 轴文字 #64748B
 *   涨 #E53935 · 跌 #2EA043 · 量涨 #C15448 · 量跌 #4E9A63
 *   MA5 #F59E0B · MA20 #38BDF8 · 布林中轨 #A78BFA · 布林带 #64748B
 *   最新价虚线 #F8FAFC · RSI #F472B6 · MACD #F472B6 / 信号 #38BDF8
 * ============================================================ */
(function (root) {
  'use strict';

  var COL = {
    bg: '#0B1220', grid: '#1E293B', axis: '#64748B',
    up: '#E53935', down: '#2EA043', volUp: '#C15448', volDown: '#4E9A63',
    ma5: '#F59E0B', ma20: '#38BDF8', bollMid: '#A78BFA', bollBand: '#64748B',
    lastLine: '#F8FAFC', rsi: '#F472B6', macd: '#F472B6', signal: '#38BDF8', histUp: '#C15448', histDown: '#4E9A63',
    cross: '#94A3B8'
  };

  var FONT = '11px "Segoe UI", "Microsoft YaHei", sans-serif';

  function priceToY(p, ymin, ymax, plot) {
    return plot.top + ((ymax - p) / (ymax - ymin)) * plot.height;
  }

  function xOf(k, first, count, plot) {
    var slot = plot.width / count;
    return plot.left + (k - first + 0.5) * slot;
  }

  function fmtPrice(v, digits) {
    if (digits === undefined) digits = 2;
    var scale = digits === 2 ? 100 : digits === 3 ? 1000 : Math.pow(10, digits);
    var neg = v < 0;
    var a = neg ? -v : v;
    var scaled = Math.floor(a * scale + 0.5);
    var ip = Math.floor(scaled / scale);
    var fp = scaled % scale;
    var fs = String(fp);
    while (fs.length < digits) fs = '0' + fs;
    return (neg ? '-' : '') + ip + '.' + fs;
  }

  function fmtLarge(v) {
    var n = Math.floor(v + 0.5);
    var neg = n < 0;
    var s = String(neg ? -n : n);
    var out = '';
    var cnt = 0;
    for (var i = s.length - 1; i >= 0; i--) {
      out = s[i] + out;
      cnt++;
      if (cnt % 3 === 0 && i > 0) out = ',' + out;
    }
    return (neg ? '-' : '') + out;
  }

  function fmtPct(v) { return fmtPrice(v, 2) + '%'; }

  function line(ctx, x0, y0, x1, y1, color, width, dash) {
    ctx.save();
    ctx.strokeStyle = color;
    ctx.lineWidth = width || 1;
    if (dash) ctx.setLineDash(dash);
    ctx.beginPath();
    ctx.moveTo(x0, y0);
    ctx.lineTo(x1, y1);
    ctx.stroke();
    ctx.restore();
  }

  function gridAndAxis(ctx, plot, ymin, ymax, yLabeler) {
    ctx.save();
    ctx.font = FONT;
    ctx.textAlign = 'right';
    ctx.textBaseline = 'middle';
    var n = 4;
    for (var g = 0; g <= n; g++) {
      var p = ymin + (ymax - ymin) * (1 - g / n);
      var y = plot.top + (g / n) * plot.height;
      line(ctx, plot.left, y, plot.left + plot.width, y, COL.grid, 1);
      ctx.fillStyle = COL.axis;
      ctx.fillText(yLabeler(p), plot.left - 6, y);
    }
    ctx.restore();
  }

  function drawCandles(ctx, eng, plot, ymin, ymax) {
    var bars = eng.bars, vp = eng.viewport;
    var count = vp.last - vp.first + 1;
    var slot = plot.width / count;
    for (var k = vp.first; k <= vp.last; k++) {
      var b = bars[k];
      var x = plot.left + (k - vp.first + 0.5) * slot;
      var up = b.c >= b.o;
      var color = up ? COL.up : COL.down;
      ctx.fillStyle = color;
      ctx.fillRect(x - 0.5, priceToY(Math.max(b.o, b.c), ymin, ymax, plot),
        Math.max(1, slot * 0.62), Math.max(1, Math.abs(priceToY(b.o, ymin, ymax, plot) - priceToY(b.c, ymin, ymax, plot))));
      ctx.fillRect(x - 0.5, priceToY(b.h, ymin, ymax, plot), 1, Math.max(1, priceToY(b.l, ymin, ymax, plot) - priceToY(b.h, ymin, ymax, plot)));
    }
  }

  function drawLines(ctx, eng, plot, ymin, ymax) {
    var bars = eng.bars, vp = eng.viewport, ov = eng.overlays;
    if (!ov.ma5 && !ov.ma20 && !ov.boll) return;
    var count = vp.last - vp.first + 1;
    function path(key, n, color, width) {
      if (!ov[key]) return;
      var I = root.MSInd;
      ctx.save();
      ctx.strokeStyle = color;
      ctx.lineWidth = width || 1.5;
      ctx.beginPath();
      var started = false;
      for (var k = vp.first; k <= vp.last; k++) {
        var v = I.sma(bars, n, k);
        if (v === null || v === undefined) continue;
        var x = xOf(k, vp.first, count, plot);
        var y = priceToY(v, ymin, ymax, plot);
        if (!started) { ctx.moveTo(x, y); started = true; }
        else ctx.lineTo(x, y);
      }
      ctx.stroke();
      ctx.restore();
    }
    path('ma5', 5, COL.ma5, 1.5);
    path('ma20', 20, COL.ma20, 1.5);
    if (ov.boll) {
      var I = root.MSInd;
      for (var kk = 0; kk < 3; kk++) {
        ctx.save();
        ctx.strokeStyle = kk === 1 ? COL.bollMid : COL.bollBand;
        ctx.lineWidth = kk === 1 ? 1.5 : 1;
        if (kk !== 1) ctx.setLineDash([4, 4]);
        ctx.beginPath();
        var started2 = false;
        for (var j = vp.first; j <= vp.last; j++) {
          var bb = I.bollAt(bars, 20, 2.0, j);
          if (!bb) continue;
          var x2 = xOf(j, vp.first, count, plot);
          var y2 = priceToY(bb[kk], ymin, ymax, plot);
          if (!started2) { ctx.moveTo(x2, y2); started2 = true; }
          else ctx.lineTo(x2, y2);
        }
        ctx.stroke();
        ctx.restore();
      }
    }
  }

  function drawCrosshair(ctx, eng, plot, ymin, ymax) {
    if (eng.crosshair === null || eng.crosshair === undefined) return;
    var vp = eng.viewport;
    var count = vp.last - vp.first + 1;
    var x = xOf(eng.crosshair, vp.first, count, plot);
    line(ctx, x, plot.top, x, plot.top + plot.height, COL.cross, 1, [3, 3]);
  }

  function render(engine) {
    var layout = root.MSEngine.LAYOUT;
    var m = document.getElementById('cv-main');
    var v = document.getElementById('cv-vol');
    var s = document.getElementById('cv-sub');
    if (!m || !v || !s) return;
    var mctx = m.getContext('2d');
    var vctx = v.getContext('2d');
    var sctx = s.getContext('2d');
    var plot = layout.main.plot, vplot = layout.vol.plot, splot = layout.sub.plot;

    var ymin = engine._yminmax().ymin;
    var ymax = engine._yminmax().ymax;
    var vp = engine.viewport;
    var bars = engine.bars;
    var count = vp.last - vp.first + 1;

    /* ---- main ---- */
    mctx.fillStyle = COL.bg;
    mctx.fillRect(0, 0, layout.main.w, layout.main.h);
    mctx.fillStyle = '#0F172A';
    mctx.fillRect(plot.left, plot.top, plot.width, plot.height);
    gridAndAxis(mctx, plot, ymin, ymax, function (p) { return fmtPrice(p, 2); });
    drawLines(mctx, engine, plot, ymin, ymax);
    drawCandles(mctx, engine, plot, ymin, ymax);
    var lastBar = bars[vp.last];
    var lastY = priceToY(lastBar.c, ymin, ymax, plot);
    line(mctx, plot.left, lastY, plot.left + plot.width, lastY, COL.lastLine, 1, [2, 3]);
    /* 最新价标签（右侧小牌子） */
    mctx.save();
    mctx.fillStyle = COL.lastLine;
    mctx.font = '12px "Segoe UI", "Microsoft YaHei", sans-serif';
    mctx.textAlign = 'left';
    mctx.textBaseline = 'bottom';
    var tag = fmtPrice(lastBar.c, 2);
    var tw = mctx.measureText(tag).width;
    mctx.fillRect(plot.left + plot.width - tw - 8, lastY - 16, tw + 8, 16);
    mctx.fillStyle = COL.bg;
    mctx.fillText(tag, plot.left + plot.width - tw - 4, lastY - 2);
    mctx.restore();
    drawCrosshair(mctx, engine, plot, ymin, ymax);
    /* x 轴时间标签 */
    mctx.save();
    mctx.font = FONT;
    mctx.textAlign = 'center';
    mctx.textBaseline = 'middle';
    mctx.fillStyle = COL.axis;
    var I2 = root.MSData;
    function timeStr(ms) {
      var totalMin = Math.floor(ms / 60000);
      var hh = Math.floor(totalMin / 60) % 24;
      var mm = totalMin % 60;
      return (hh < 10 ? '0' + hh : String(hh)) + ':' + (mm < 10 ? '0' + mm : String(mm));
    }
    var ticks = Math.max(2, Math.min(8, Math.floor(count / 20)));
    for (var tk = 0; tk <= ticks; tk++) {
      var bi = vp.first + Math.round(((vp.last - vp.first) * tk) / ticks);
      if (bi > vp.last) bi = vp.last;
      var xl = xOf(bi, vp.first, count, plot);
      var ms = I2.openMs(bars[bi].i);
      mctx.fillText(timeStr(ms + 60000), xl, plot.top + plot.height + 14);
      line(mctx, xl, plot.top + plot.height, xl, plot.top + plot.height + 4, COL.axis, 1);
    }
    mctx.restore();

    /* ---- volume ---- */
    vctx.fillStyle = COL.bg;
    vctx.fillRect(0, 0, layout.vol.w, layout.vol.h);
    vctx.fillStyle = '#0F172A';
    vctx.fillRect(vplot.left, vplot.top, vplot.width, vplot.height);
    var vmax = 0;
    for (var i2 = vp.first; i2 <= vp.last; i2++) if (bars[i2].v > vmax) vmax = bars[i2].v;
    var slot = vplot.width / count;
    for (var j2 = vp.first; j2 <= vp.last; j2++) {
      var b2 = bars[j2];
      var hh = vmax > 0 ? (b2.v / vmax) * vplot.height : 0;
      var x2 = vplot.left + (j2 - vp.first + 0.5) * slot;
      vctx.fillStyle = b2.c >= b2.o ? COL.volUp : COL.volDown;
      vctx.fillRect(x2 - slot * 0.31, vplot.top + vplot.height - hh, Math.max(1, slot * 0.62), Math.max(1, hh));
    }
    vctx.fillStyle = COL.axis;
    vctx.font = FONT;
    vctx.textAlign = 'right';
    vctx.textBaseline = 'middle';
    vctx.fillText(fmtLarge(vmax), vplot.left - 6, vplot.top + 6);

    /* ---- sub panel ---- */
    sctx.fillStyle = COL.bg;
    sctx.fillRect(0, 0, layout.sub.w, layout.sub.h);
    sctx.fillStyle = '#0F172A';
    sctx.fillRect(splot.left, splot.top, splot.width, splot.height);
    var ov2 = engine.overlays;
    if (ov2.sub === 'rsi') {
      var I = root.MSInd;
      var rang = [0, 25, 50, 75, 100];
      var gi = 0;
      var by2 = function (k) {
        if (ov2.sub === 'rsi') {
          var rv = I.rsiAt(bars, 14, k);
          return rv === null || rv === undefined ? null : splot.top + ((100 - rv) / 100) * splot.height;
        }
        return null;
      };
      for (gi = 0; gi < rang.length; gi++) {
        var yy = splot.top + ((100 - rang[gi]) / 100) * splot.height;
        line(sctx, splot.left, yy, splot.left + splot.width, yy, COL.grid, 1);
        sctx.fillStyle = COL.axis;
        sctx.font = FONT;
        sctx.textAlign = 'right';
        sctx.textBaseline = 'middle';
        sctx.fillText(String(rang[gi]), splot.left - 6, yy);
      }
      sctx.strokeStyle = COL.rsi;
      sctx.lineWidth = 1.5;
      sctx.beginPath();
      var st = false;
      for (var q = vp.first; q <= vp.last; q++) {
        var yv = by2(q);
        if (yv === null) continue;
        var xv = xOf(q, vp.first, count, splot);
        if (!st) { sctx.moveTo(xv, yv); st = true; }
        else sctx.lineTo(xv, yv);
      }
      sctx.stroke();
    } else if (ov2.sub === 'macd') {
      var I3 = root.MSInd;
      var m3 = I3.macdSeries(bars);
      var line3 = m3[0], sig3 = m3[1], hist3 = m3[2];
      var lo = Infinity, hi = -Infinity;
      for (var a = vp.first; a <= vp.last; a++) {
        var lv = line3[a], sv = sig3[a], hv3 = hist3[a];
        if (lv !== null && lv !== undefined) { if (lv < lo) lo = lv; if (lv > hi) hi = lv; }
        if (sv !== null && sv !== undefined) { if (sv < lo) lo = sv; if (sv > hi) hi = sv; }
        if (hv3 !== null && hv3 !== undefined) { if (hv3 < lo) lo = hv3; if (hv3 > hi) hi = hv3; }
      }
      if (!isFinite(lo)) { lo = -1; hi = 1; }
      if (hi - lo < 1e-9) { lo = lo - 0.5; hi = hi + 0.5; }
      var zeroY = splot.top + ((hi) / (hi - lo)) * splot.height;
      line(sctx, splot.left, zeroY, splot.left + splot.width, zeroY, COL.grid, 1);
      var yy2 = function (val) { return splot.top + ((hi - val) / (hi - lo)) * splot.height; };
      for (var z = vp.first; z <= vp.last; z++) {
        var hv = hist3[z];
        if (hv === null || hv === undefined) continue;
        var xz = xOf(z, vp.first, count, splot);
        sctx.fillStyle = hv >= 0 ? COL.histUp : COL.histDown;
        var yz1 = zeroY, yz2 = yy2(hv);
        sctx.fillRect(xz - 2, Math.min(yz1, yz2), 4, Math.max(1, Math.abs(yz2 - yz1)));
      }
      var drawSeries = function (arr, color) {
        sctx.strokeStyle = color;
        sctx.lineWidth = 1.5;
        sctx.beginPath();
        var begun = false;
        for (var w = vp.first; w <= vp.last; w++) {
          var val = arr[w];
          if (val === null || val === undefined) continue;
          var xw = xOf(w, vp.first, count, splot);
          var yw = yy2(val);
          if (!begun) { sctx.moveTo(xw, yw); begun = true; }
          else sctx.lineTo(xw, yw);
        }
        sctx.stroke();
      };
      drawSeries(line3, COL.macd);
      drawSeries(sig3, COL.signal);
    } else {
      sctx.fillStyle = COL.axis;
      sctx.font = '13px "Segoe UI", "Microsoft YaHei", sans-serif';
      sctx.textAlign = 'center';
      sctx.textBaseline = 'middle';
      sctx.fillText('副图关闭（工具栏选择 RSI / MACD）', splot.left + splot.width / 2, splot.top + splot.height / 2);
    }
  }

  var api = { COL: COL, render: render, fmtPrice: fmtPrice, fmtLarge: fmtLarge, fmtPct: fmtPct, priceToY: priceToY, xOf: xOf };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.MSChart = api;
})(typeof self !== 'undefined' ? self : this);
