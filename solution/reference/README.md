# 星港行情走势数据看板 — 参考成品（solution/reference）

零依赖静态站点：原生 HTML/CSS/JS + Canvas 2D，**无任何外部请求、无构建步骤、无第三方库**，离线可运行。
严格实现 `task/docs/MARKET_SPEC.md`（MARKET_SPEC v1）。

## 启动

```bash
# 方式一：本地静态服务（推荐）
python -m http.server 8080
# 浏览器打开 http://127.0.0.1:8080/

# 方式二：直接双击 index.html（file:// 亦可运行，localStorage 不可用时自动降级）
```

## 操作说明

- **标的**：XHG 星港综合指数（加权指数，由 5 只成分股逐 tick 合成）+ BLE/HSE/JGA/QLM/WVN 5 只成分股。
- **周期**：1 / 5 / 30 / 60 分钟（由 1 分钟 bar 按交易时段聚合，午休 90 分钟不跨段）。
- **覆盖层**：MA5 / MA20 / BOLL(20,2) 复选框；副图切换 RSI(14) / MACD(12,26,9) / 关闭。
- **缩放/平移**：放大、缩小、‹ › 按钮；在 K 线主图上按住拖动可平移；十字光标随鼠标移动并在图例条给出该 bar 的 OHLCV 与全部指标。
- **实时回放**：「开始实时」按钮每 300ms 揭示 1 根新的 1 分钟 bar（跟随右端）；再次点击暂停。
- **布局持久化**：标的/周期/覆盖层写入 `localStorage['ms_board_layout']`，刷新后恢复（损坏 JSON 自动忽略）。
- 顶部 8 项当日统计（交易日/开盘/最高/最低/前收/成交量/涨跌/涨跌幅）与下方行情列表（6 行）随状态同步。

## 自动化验收接口 `window.__scope`

`reset(seed, opts)`、`loadSymbol(code)`、`setTimeframe(tf)`、`advance(n)`、`snapshot()`、`setViewport(first, last)`、
`panBar(delta)`、`zoomIn()`、`zoomOut()`、`setCrosshair(index)`、`setOverlays(obj)`。快照格式 `ms-snapshot-v1`
（所有浮点经 `r3 = floor(v*1000+0.5)/1000` 舍入）。完整语义见 `task/docs/MARKET_SPEC.md`。

## 自测（Node 22，无需浏览器）

```bash
node --test tests/market.test.js
```

- 15 项断言：PRNG 向量、合成指数除数、午休 91 分钟跳空、多周期聚合计数、舍入、指标 null 边界、
  `tests/fixtures/engine-goldens.json`（独立 Python oracle 生成）4 个场景逐字段零容差比对等。

## 文件

| 文件 | 职责 |
|---|---|
| `index.html` | DOM 契约（工具栏/统计/3 画布/图例/行情列表 + 全部 id） |
| `css/style.css` | 深色金融风布局与配色（正文对比度 ≥ 4.5:1） |
| `js/data.js` | mulberry32 PRNG、6 条标的 tick 流、指数除数、1m/多周期聚合、r3 |
| `js/indicators.js` | SMA / EMA(播种) / RSI(Wilder) / MACD(12,26,9) / BOLL(20,2) / VWAP(时段重置) |
| `js/engine.js` | 状态机：reset/loadSymbol/setTimeframe/advance/viewport/pan/zoom/crosshair/overlays/snapshot |
| `js/chart.js` | Canvas 渲染器（主图 K 线+均线+BOLL+最新价线+十字光标；量副图；RSI/MACD 副图） |
| `js/app.js` | DOM 装配、交互事件、localStorage 持久化、`window.__scope` |
| `tests/market.test.js` | Node 自测（15 项） |
| `tests/fixtures/engine-goldens.json` | 4 场景固定快照（由 oracle 生成，勿手改） |
