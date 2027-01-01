# UNIQUENESS.md — 指定场景与题型专属声明

## 1. 归属

- **订单**：ClawHunt #10753（`[客户代发] B1 Visual Coding 数据看板·行情走势·困难·#02028`）
- **题型**：B1 Visual Coding 数据看板（给定参考图、自然语言需求、文档与数据，用代码交付可运行、可交互、可渲染的网页作品；含原始需求 / 输入素材 / 参考成品 / rubric 四部分）
- **场景**：行情走势（合成行情的 K 线看板：多标的、多周期、指标链、十字光标、缩放平移、流式回放）
- **难度**：困难（6 标的合成行情引擎 + 时段感知多周期聚合 + 6 类指标精确公式 + 十字光标/图例零容差联动 + 缩放再聚合跨面板一致 + 流式回放确定性 + 渲染性能预算；无后端/构建链）

## 2. 专属设计（与队列内其他单不重复）

| 维度 | 本题（星港行情走势数据看板）的专属设计 |
|---|---|
| 世界观与命名 | 原创虚构市场「星港」：加权指数 `XHG 星港综合指数`（成分逐 tick 加权合成）+ 5 只成分股 `BLE 蓝湾科技 / HSE 红杉能源 / JGA 金谷农业 / QLM 青林制造 / WVN 万维网络`；委托方「星港数据实验室」为虚构 |
| 数值表 | `SEED_BASE=0x5EED2028`；默认 seed 20260228；`TICKS_PER_BAR=60`、`MIN_PER_DAY=240`、`MORNING=120`、`WARMUP_BARS=120`、`DAYS=10`、`TOTAL_BARS=2520`、`BASE_MS=1776695400000`；6 标的起始价/权重(9,7,5,4,6)/mu/sigma/baseVol/volSpan；`DIVISOR=2.10155`；初始 revealed=300、默认视口 60 根 |
| 聚合与时间轴 | 午休 90 分钟跳空（11:29→13:00 相差 91 分钟）；09:30/13:00 `isSessionOpen`；session-aware 5/15/30/60 分钟桶；300 根→5m 60 / 30m 10 / 60m 5；`aggregate1m` 支持未完成末根截断 |
| 指标链 | 自定 SMA5/20、EMA12/26（SMA 播种 `prev+(x-prev)*2/(n+1)`）、RSI14（Wilder 平滑 + 0/50/100 边界）、MACD(12,26,9)（信号线 SMA9 播种于 i=33）、BOLL(20,2)（总体标准差）、VWAP（每交易时段重置）；全部 3 位小数 `r3=floor(v*1000+0.5)/1000` |
| 接口与界面契约 | `window.__scope` 11 方法（reset/loadSymbol/setTimeframe/advance/snapshot/setViewport/panBar/zoomIn/zoomOut/setCrosshair/setOverlays）；快照 `ms-snapshot-v1` 16 个顶层字段 + `legend` 17 字段 + `crosshair` + `dayStats` 9 字段；DOM 契约 50 个 id（`#cv-main/vol/sub` 1200×640/140/180、`#st-*`、`#lg-*`、`#q-<code>-*`、`#chk-*`、`#btn-*`）；`localStorage['ms_board_layout']`；配色常量（涨 #E53935 / 跌 #2EA043 / MA5 #F59E0B / MA20 #38BDF8 / BOLL #A78BFA / RSI·MACD #F472B6 …） |
| 判分设计 | 独立 Python oracle（20 场景 43 快照零容差）+ 真实无头 Chrome 像素/交互黑盒（V12/F14/S6）+ 9 个定点偷懒变体 S1–S9 + 闭包/状态对象式第二套正确实现 ALT + 9 个变异体 |
| 参考成品 | 11 文件（HTML/CSS/5 JS/README/Node 测试+fixture）、零第三方依赖、离线可运行；Node 自测 15 项；60 步回放渲染约 75ms |

## 3. 不重复核查

- 队列内其他 Visual Coding / 数据看板订单（如 11122 招聘漏斗看板，专家难度，静态漏斗/KPI 场景）题材、数据模型、指标、交互、快照 schema 与本题完全不同；
  本题不引用、不复用任何其他订单的题面、数据或代码。
- 本题所有文件为本次订单从零创建（`solution/reference/`、`verifier/`、`task/`、`tools/`、设计稿、数据）；
  `task/docs/wireframes/*` 由 `tools/gen_assets.py` 程序化生成，生成参数（1440×900、配色、布局）为本题专属。
- 种子基准 `0x5EED2028`（默认会话 seed 20260228、辅助 20260302）与虚构标的代码 `XHG/BLE/HSE/JGA/QLM/WVN` 为本题专属。

## 4. 结论

本题（行情走势 · Visual Coding 数据看板 · 困难 · #02028）为 ClawHunt 订单 #10753 专属原创题目，属指定场景与题型，不与其他单重复。
