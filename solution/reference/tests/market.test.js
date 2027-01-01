/* Node self-tests for #10753「星港行情走势数据看板」reference (MARKET_SPEC v1).
 * Run: node --test tests/market.test.js   (Node >= 22, no dependencies)
 */
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');

globalThis.self = globalThis;
globalThis.MSData = require('../js/data.js');
globalThis.MSInd = require('../js/indicators.js');
const MOD = require('../js/engine.js');
const D = globalThis.MSData;
const I = globalThis.MSInd;
const SEED = 20260228;
const FIX = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'engine-goldens.json'), 'utf8'));

test('T01 constants match MARKET_SPEC v1', () => {
  assert.equal(D.SEED_BASE, 0x5EED2028);
  assert.equal(D.TICKS_PER_BAR, 60);
  assert.equal(D.MIN_PER_DAY, 240);
  assert.equal(D.MORNING, 120);
  assert.equal(D.WARMUP_BARS, 120);
  assert.equal(D.DAYS, 10);
  assert.equal(D.TOTAL_BARS, 2520);
  assert.equal(D.BASE_MS, 1776695400000);
  assert.equal(D.SYMBOLS.length, 6);
  assert.equal(D.DIVISOR, 2.10155);
  assert.deepEqual(Object.keys(MOD.LAYOUT), ['main', 'vol', 'sub']);
  assert.deepEqual(MOD.LAYOUT.main.plot, { left: 64, top: 8, width: 1116, height: 492 });
});

test('T02 mulberry32 fixed vector (0x5EED2028)', () => {
  const r = D.mulberry32(0x5EED2028);
  const got = [r(), r(), r(), r()];
  const exp = [0.35749922040849924, 0.16248430404812098, 0.2427838845178485, 0.21547448192723095];
  assert.deepEqual(got, exp);
  const r2 = D.mulberry32(0x5EED2028);
  assert.equal(r2(), got[0]);
});

test('T03 stock stream deterministic first ticks (BLE)', () => {
  const a = D.genStream('BLE');
  const b = D.genStream('BLE');
  assert.equal(a.prices.length, D.TOTAL_BARS * D.TICKS_PER_BAR);
  assert.equal(D.r3(a.prices[0]), 88.308);
  assert.equal(D.r3(a.prices[1]), 88.299);
  assert.equal(D.r3(a.prices[2]), 88.352);
  assert.equal(a.vols[0], 1439);
  assert.equal(a.vols[1], 1769);
  assert.equal(a.prices[12345], b.prices[12345]);
});

test('T04 synthetic index XHG is weighted average / divisor', () => {
  const streams = {};
  for (const s of D.SYMBOLS) if (s.kind === 'stock') streams[s.code] = D.genStream(s.code);
  const idx = D.genIndex(streams);
  assert.equal(D.r3(idx.prices[0]), 999.747);
  const t = 777;
  let acc = 0;
  for (const s of D.SYMBOLS) if (s.kind === 'stock') acc += s.weight * streams[s.code].prices[t];
  assert.equal(idx.prices[t], acc / D.DIVISOR);
  let vsum = 0;
  for (const s of D.SYMBOLS) if (s.kind === 'stock') vsum += streams[s.code].vols[t];
  assert.equal(idx.vols[t], vsum);
});

test('T05 session calendar: lunch gap is 91 minutes between 11:29 and 13:00 bars', () => {
  assert.equal(D.openMs(0), 1776695400000);
  assert.equal(D.openMs(119), 1776702540000);
  assert.equal(D.openMs(120), 1776708000000);
  assert.equal((D.openMs(120) - D.openMs(119)) / 60000, 91);
  assert.equal(D.isSessionOpen(0), true);
  assert.equal(D.isSessionOpen(1), false);
  assert.equal(D.isSessionOpen(119), false);
  assert.equal(D.isSessionOpen(120), true);
  assert.equal(D.isSessionOpen(239), false);
  assert.equal(D.isSessionOpen(240), true);
});

test('T06 aggregate1m truncates partial last bar and aggregates OHLCV', () => {
  const st = D.genStream('HSE');
  const bars = D.aggregate1m(st.prices, st.vols, D.TOTAL_BARS, 123 * D.TICKS_PER_BAR + 17);
  assert.equal(bars.length, 124);
  const full = D.aggregate1m(st.prices, st.vols, D.TOTAL_BARS, 123 * D.TICKS_PER_BAR);
  assert.equal(full.length, 123);
  assert.equal(bars[123].v > 0, true);
  assert.equal(full[122].v > bars[123].v, true);
  const b = bars[5];
  let hi = -Infinity, lo = Infinity, vol = 0;
  for (let j = 0; j < 60; j++) {
    const p = st.prices[5 * 60 + j];
    if (p > hi) hi = p; if (p < lo) lo = p; vol += st.vols[5 * 60 + j];
  }
  assert.equal(b.h, hi); assert.equal(b.l, lo); assert.equal(b.v, vol);
  assert.equal(b.o, st.prices[5 * 60]); assert.equal(b.c, st.prices[5 * 60 + 59]);
});

test('T07 session-aware multi-timeframe aggregation counts (300 bars)', () => {
  const streams = {};
  for (const s of D.SYMBOLS) if (s.kind === 'stock') streams[s.code] = D.genStream(s.code);
  const st = D.genIndex(streams);
  const b300 = D.aggregate1m(st.prices, st.vols, D.TOTAL_BARS, 300 * D.TICKS_PER_BAR);
  assert.equal(b300.length, 300);
  assert.equal(D.aggregate(b300, 5).length, 60);
  assert.equal(D.aggregate(b300, 30).length, 10);
  assert.equal(D.aggregate(b300, 60).length, 5);
  const a5 = D.aggregate(b300, 5);
  assert.equal(a5[0].i, 0);
  assert.equal(a5[24].i, 120);
  assert.equal(a5[59].i, 295);
  assert.equal(a5[24].so, true);
  const a30 = D.aggregate(b300, 30);
  assert.equal(a30[4].i, 120);
  assert.equal(a30[4].so, true);
  const a60 = D.aggregate(b300, 60);
  assert.deepEqual(a60.map((x) => x.i), [0, 60, 120, 180, 240]);
});

test('T08 r3 rounding contract (floor(v*1000+0.5)/1000)', () => {
  assert.equal(D.r3(1.2345), 1.235);
  assert.equal(D.r3(1.2344), 1.234);
  assert.equal(D.r3(-0.0006), -0.001);
  assert.equal(D.r3(0), 0);
  assert.equal(D.r3(1000.0005), 1000.001);
});

test('T09 indicators null boundaries (SMA20 / EMA26 / RSI14 / BOLL20 / MACD signal)', () => {
  const st = D.genStream('JGA');
  const bars = D.aggregate1m(st.prices, st.vols, D.TOTAL_BARS, 60 * D.TICKS_PER_BAR);
  assert.equal(I.sma(bars, 20, 18), null);
  assert.notEqual(I.sma(bars, 20, 19), null);
  assert.equal(I.emaAt(bars, 26, 24), null);
  assert.notEqual(I.emaAt(bars, 26, 25), null);
  assert.equal(I.rsiAt(bars, 14, 13), null);
  assert.notEqual(I.rsiAt(bars, 14, 14), null);
  assert.equal(I.bollAt(bars, 20, 2.0, 18), null);
  assert.notEqual(I.bollAt(bars, 20, 2.0, 19), null);
  assert.equal(I.macdAt(bars, 24), null);
  assert.notEqual(I.macdAt(bars, 25)[0], null);
  assert.equal(I.macdAt(bars, 25)[1], null);
  assert.notEqual(I.macdAt(bars, 33)[1], null);
});

test('T10 VWAP resets at every session open (p=0 and p=120)', () => {
  const st = D.genStream('QLM');
  const bars = D.aggregate1m(st.prices, st.vols, D.TOTAL_BARS, 130 * D.TICKS_PER_BAR);
  const vw = I.vwapSeries(bars);
  assert.equal(vw[119] !== null, true);
  const tp = (bars[120].h + bars[120].l + bars[120].c) / 3;
  assert.equal(Math.abs(vw[120] - tp) < 1e-9, true);
  assert.notEqual(D.r3(vw[119]), D.r3(vw[120]));
  assert.notEqual(D.r3(vw[121]), D.r3(vw[120]));
});

test('T11 reset default state snapshot metadata', () => {
  const e = new MOD.Engine();
  const s = e.reset(SEED);
  assert.equal(s.format, 'ms-snapshot-v1');
  assert.equal(s.seed, SEED);
  assert.equal(s.symbol, 'XHG');
  assert.equal(s.timeframe, '1');
  assert.equal(s.revealedBars, 300);
  assert.equal(s.tickIndex, 18000);
  assert.equal(s.totalBars, 2520);
  assert.equal(s.barCount, 300);
  assert.deepEqual(s.viewport, { first: 240, last: 299 });
  assert.equal(s.bars.length, 60);
  assert.equal(s.legend.last.i, 299);
  assert.equal(s.dayStats.day, 1);
  assert.equal(s.crosshair, null);
});

test('T12 zoomIn / zoomOut follow-mode viewport lengths', () => {
  const e = new MOD.Engine();
  e.reset(SEED);
  assert.deepEqual(e.zoomIn().viewport, { first: 270, last: 299 });
  assert.deepEqual(e.zoomIn().viewport, { first: 285, last: 299 });
  assert.deepEqual(e.zoomIn().viewport, { first: 290, last: 299 });
  assert.deepEqual(e.zoomOut().viewport, { first: 280, last: 299 });
  const s = e.advance(5);
  assert.equal(s.revealedBars, 305);
  assert.deepEqual(s.viewport, { first: 285, last: 304 });
  assert.equal(e.follow, true);
});

test('T13 panBar clamps at both ends and disables follow', () => {
  const e = new MOD.Engine();
  e.reset(SEED);
  e.advance(600);
  assert.deepEqual(e.panBar(-50).viewport, { first: 790, last: 849 });
  assert.deepEqual(e.panBar(-5000).viewport, { first: 0, last: 59 });
  assert.deepEqual(e.panBar(9999).viewport, { first: 840, last: 899 });
  assert.equal(e.follow, false);
});

test('T14 crosshair bounds and overlay toggles', () => {
  const e = new MOD.Engine();
  e.reset(SEED);
  e.advance(500);
  assert.equal(e.setCrosshair(100).crosshair.index, 100);
  assert.equal(e.setCrosshair(9999).crosshair, null);
  assert.equal(e.setCrosshair(-1).crosshair, null);
  e.setOverlays({ boll: true, sub: 'macd' });
  assert.equal(e.overlays.boll, true);
  assert.equal(e.overlays.sub, 'macd');
  assert.equal(typeof e.snapshot().overlays, 'undefined');
  assert.equal(e.setTimeframe('60').timeframe, '60');
  assert.equal(e.setTimeframe('60').barCount > 0, true);
});

test('T15 oracle fixture zero-tolerance for R1..R4', () => {
  for (const chk of FIX.checks) {
    const e = new MOD.Engine();
    for (const op of chk.ops) {
      const n = op[0];
      if (n === 'reset') e.reset(op[1], op[2]);
      else if (n === 'advance') e.advance(op[1]);
      else if (n === 'loadSymbol') e.loadSymbol(op[1]);
      else if (n === 'setTimeframe') e.setTimeframe(op[1]);
      else if (n === 'setViewport') e.setViewport(op[1], op[2]);
      else if (n === 'panBar') e.panBar(op[1]);
      else if (n === 'zoomIn') e.zoomIn();
      else if (n === 'zoomOut') e.zoomOut();
      else if (n === 'crosshair') e.setCrosshair(op[1]);
      else if (n === 'setOverlays') e.setOverlays(op[1]);
      else throw new Error('unknown op ' + n);
    }
    const got = JSON.parse(JSON.stringify(e.snapshot()));
    assert.deepStrictEqual(got, chk.expected_final, chk.id + ' mismatch');
  }
});
