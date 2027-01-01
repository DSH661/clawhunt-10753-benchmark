# 星港行情走势数据看板 · Visual Coding 数据看板（Harbor 指令）

你是一名前端/数据可视化工程师。工作区 `/workspace` 是 **「星港行情走势数据看板」** 的起始骨架
（仅占位 `index.html`）以及任务文档与素材。请在这个工作区交付一个**离线可运行、零第三方依赖**的行情走势看板。

## 你要做的

通读 `TASK.md`（三轮委托原文）与 `docs/MARKET_SPEC.md`（MARKET_SPEC v1，判分唯一依据），实现完整站点：

1. **合成行情引擎**：`SEED_BASE=0x5EED2028` + `mulberry32(0x6D2B79F5)`；6 只标的（加权指数 XHG + BLE/HSE/JGA/QLM/WVN 5 只成分股）；
   1 分钟源数据 151200 tick/标的；合成日历含 90 分钟午休跳空；1m → 5/30/60 分钟按交易时段聚合；所有浮点经
   `r3=floor(v*1000+0.5)/1000` 舍入；数据路径仅允许 `+ - * / floor sqrt`。
2. **指标链**：SMA5/20、EMA12/26（SMA 播种）、RSI(14)（Wilder 平滑）、MACD(12,26,9)（信号线 SMA9 播种）、BOLL(20,2)（总体标准差）、
   VWAP（每交易时段重置），空值边界见规格 §2。
3. **Canvas 看板**：三块画布 `#cv-main` 1200×640 / `#cv-vol` 1200×140 / `#cv-sub` 1200×180；主图 K 线（红涨绿跌 #E53935/#2EA043）、
   MA5 #F59E0B / MA20 #38BDF8 / BOLL #A78BFA、最新价虚线、十字光标虚线 #94A3B8；量副图涨跌量色；副图可切 RSI / MACD / 关闭。
4. **DOM 与交互**：工具栏（标的/周期/MA5/MA20/BOLL/副图/缩放/平移/开始实时）、8 项当日统计、图例条 20+ 个值、6 行行情列表；
   十字光标联动图例（OHLCV + 全部指标跟随光标 bar）；缩放/平移按钮与拖动平移；300ms 流式回放；`localStorage['ms_board_layout']` 持久化。
5. **自动化接口 `window.__scope`**：`reset/loadSymbol/setTimeframe/advance/snapshot/setViewport/panBar/zoomIn/zoomOut/setCrosshair/setOverlays`，
   快照格式 `ms-snapshot-v1`（规格 §3/§4，逐字段零容差）。

**完整可执行规格见 `docs/MARKET_SPEC.md`。先读它。**

## 约束

- 只修改工作区内的站点文件（`index.html`、`css/`、`js/`、`README.md` 等）；**禁止**修改 `TASK.md`、`docs/`、`data/`。
- 仅原生 HTML/CSS/JavaScript + Canvas 2D；不得引入 npm 依赖、图表库、构建工具、CDN、外部字体/图片；不得联网；零外部请求。
- 不得使用 `Math.random` / 系统时间生成数据；不得硬编码快照或绕过 `window.__scope`。
- 必须离线可运行（`file://` 直接打开亦可），控制台 0 报错。

## 判分

- 独立判分器在题包 `verifier/run_verifier.py`（真实无头 Chrome + 独立 Python oracle），共 **52 项**：
  V 视觉 12 / F 功能 14 / Q 定量 20（20 个脚本场景 43 个快照零容差）/ S 冒烟 6。
- 起始骨架基线：**2/52 FAIL**（仅 V02 无横向溢出、S02 零外部请求通过）；参考解 52/52 PASS。
- 建议自检：按 `docs/repro.md` 的命令运行；公开样例脚本见 `data/inputs/scenarios.json`；里程碑拆解见 `milestones/`。
