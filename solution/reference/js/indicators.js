/* ============================================================
 * ms-indicators.js — 技术指标库（MARKET_SPEC v1 公式，与 oracle.py 逐位一致）
 *
 * 全部输入为 bar 数组（{o,h,l,c,v}）。指标在允许索引之外返回 null。
 * 规则：求和/迭代顺序固定升序；EMA 用 `prev + (x-prev)*k`；RSI 用 Wilder 平滑；
 * √ 为 IEEE 正确舍入（JS 与 CPython 一致）。仅 + - * / floor sqrt。
 * ============================================================ */
(function (root) {
  'use strict';

  /* SMA(n)：含第 end 根 bar、窗口长度 n 的简单均值；索引不足返回 null */
  function sma(bars, n, end) {
    if (end === undefined) end = bars.length - 1;
    if (end < n - 1 || n <= 0) return null;
    var sum = 0.0;
    for (var i = end - n + 1; i <= end; i++) sum = sum + bars[i].c;
    return sum / n;
  }

  /* EMA(n)：以 SMA(n) 播种，此后 prev + (c - prev) * (2/(n+1))。
     series = 整段 EMA 序列（含播种点），长度 = bars.length */
  function emaSeries(bars, n) {
    var out = new Array(bars.length);
    if (bars.length < n) return out;
    var sum = 0.0;
    for (var i = 0; i < n; i++) sum = sum + bars[i].c;
    var val = sum / n;
    out[n - 1] = val;
    var k = 2.0 / (n + 1.0);
    for (var i = n; i < bars.length; i++) {
      val = val + (bars[i].c - val) * k;
      out[i] = val;
    }
    return out;
  }

  function emaAt(bars, n, end) {
    if (end === undefined) end = bars.length - 1;
    var s = emaSeries(bars, n);
    return s[end] === undefined ? null : s[end];
  }

  /* RSI(n, Wilder)：自 i=1 迭代到 end（与 oracle.py 同序同式）：
       gain=max(c[i]-c[i-1],0), loss=max(c[i-1]-c[i],0)
       首个窗口 i=1..n 取均值；此后 avg=(prev*(n-1)+cur)/n
       avgL=0 且 avgG>0 → 100；avgG=0 且 avgL>0 → 0；两者皆 0 → 50 */
  function rsiAt(bars, n, end) {
    if (end === undefined) end = bars.length - 1;
    if (end < n || n <= 0 || n > bars.length) return null;
    var avgG = 0.0, avgL = 0.0;
    for (var i = 1; i <= end; i++) {
      var d = bars[i].c - bars[i - 1].c;
      var g = d > 0 ? d : 0.0;
      var l = d < 0 ? -d : 0.0;
      if (i <= n) {
        avgG = avgG + g;
        avgL = avgL + l;
        if (i === n) { avgG = avgG / n; avgL = avgL / n; }
      } else {
        avgG = (avgG * (n - 1) + g) / n;
        avgL = (avgL * (n - 1) + l) / n;
      }
    }
    if (avgL === 0.0 && avgG === 0.0) return 50.0;
    if (avgL === 0.0) return 100.0;
    return 100.0 - 100.0 / (1.0 + avgG / avgL);
  }

  /* MACD(12,26,9) series → [macdLine, signal, hist] 数组（长度 = bars.length，无效处 null） */
  function macdSeries(bars) {
    var n = bars.length;
    var fast = emaSeries(bars, 12);
    var slow = emaSeries(bars, 26);
    var line = new Array(n);
    for (var i = 0; i < n; i++) {
      if (fast[i] === undefined || slow[i] === undefined) line[i] = null;
      else line[i] = fast[i] - slow[i];
    }
    /* signal = EMA9 of line，自 line 首个有效值(25)起以 SMA9 播种 */
    var signal = new Array(n);
    var hist = new Array(n);
    var firstValid = 25;
    var sum = 0.0, cnt = 0, val = null;
    var k = 2.0 / (9.0 + 1.0);
    for (var j = firstValid; j < n; j++) {
      if (line[j] === null) { signal[j] = null; hist[j] = null; continue; }
      if (cnt < 9) {
        sum = sum + line[j];
        cnt++;
        if (cnt === 9) { val = sum / 9.0; signal[j] = val; hist[j] = line[j] - val; }
        else { signal[j] = null; hist[j] = null; }
      } else {
        val = val + (line[j] - val) * k;
        signal[j] = val;
        hist[j] = line[j] - val;
      }
    }
    return [line, signal, hist];
  }

  function macdAt(bars, end) {
    if (end === undefined) end = bars.length - 1;
    var s = macdSeries(bars);
    return (s[0][end] === null || s[0][end] === undefined) ? null : [s[0][end], s[1][end], s[2][end]];
  }

  /* BOLL(20, 2)：mid = SMA20，band = mid ± 2·σ（总体标准差：Σ(x-mid)²/n 的平方根） */
  function bollAt(bars, n, mult, end) {
    if (end === undefined) end = bars.length - 1;
    if (n === undefined) n = 20;
    if (mult === undefined) mult = 2.0;
    if (end < n - 1) return null;
    var sum = 0.0;
    for (var i = end - n + 1; i <= end; i++) sum = sum + bars[i].c;
    var mid = sum / n;
    var acc = 0.0;
    for (var j = end - n + 1; j <= end; j++) {
      var d = bars[j].c - mid;
      acc = acc + d * d;
    }
    var sd = Math.sqrt(acc / n);
    return [mid - mult * sd, mid, mid + mult * sd];
  }

  /* VWAP：Σ(tp·v)/Σ(v)，tp=(h+l+c)/3（视窗 = 当个交易时段，首根 bar 起累计） */
  function vwapSeries(bars) {
    var n = bars.length;
    var out = new Array(n);
    var num = 0.0, den = 0.0;
    for (var i = 0; i < n; i++) {
      if (bars[i].so) { num = 0.0; den = 0.0; }
      var tp = (bars[i].h + bars[i].l + bars[i].c) / 3.0;
      num = num + tp * bars[i].v;
      den = den + bars[i].v;
      out[i] = den === 0.0 ? null : num / den;
    }
    return out;
  }

  function vwapAt(bars, end) {
    if (end === undefined) end = bars.length - 1;
    var s = vwapSeries(bars);
    return s[end] === null || s[end] === undefined ? null : s[end];
  }

  function allAt(bars, end) {
    if (end === undefined) end = bars.length - 1;
    var m = macdAt(bars, end);
    var b = bollAt(bars, 20, 2.0, end);
    return {
      sma5: sma(bars, 5, end),
      sma20: sma(bars, 20, end),
      ema12: emaAt(bars, 12, end),
      ema26: emaAt(bars, 26, end),
      rsi14: rsiAt(bars, 14, end),
      macd: m ? m[0] : null,
      macdSignal: m ? m[1] : null,
      macdHist: m ? m[2] : null,
      bollMid: b ? b[1] : null,
      bollUp: b ? b[2] : null,
      bollDown: b ? b[0] : null,
      vwap: vwapAt(bars, end)
    };
  }

  var api = { sma: sma, emaSeries: emaSeries, emaAt: emaAt, rsiAt: rsiAt,
              macdSeries: macdSeries, macdAt: macdAt, bollAt: bollAt,
              vwapSeries: vwapSeries, vwapAt: vwapAt, allAt: allAt };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.MSInd = api;
})(typeof self !== 'undefined' ? self : this);
