# DESIGN.md — 参考成品设计说明（#10753「星港行情走势数据看板」）

> 对应交付物 `solution/reference/`（纯静态零依赖站点）与独立判分器 `verifier/` 的架构、关键设计决策与取舍。
> 规格以 `task/docs/MARKET_SPEC.md`（MARKET_SPEC v1）为准，本文件解释「为什么这样做」。

## 1. 目标与约束

| 要求 | 设计响应 |
|---|---|
| 行情走势数据看板（困难） | 6 标的（加权指数 XHG + 5 成分股）× 4 周期（1/5/30/60 分）× 6 类指标（SMA/EMA/RSI/MACD/BOLL/VWAP）+ 十字光标/缩放/平移/流式回放 |
| 零第三方依赖、离线可运行 | 原生 HTML/CSS/JS + Canvas 2D；无 `package.json`；`index.html` 直接 `file://` 可开；favicon 为空 data URL 避免额外请求 |
| 零容差自动判分 | 数据路径只用 `+ - * / floor sqrt`；JS `Number` 与 Python `float` 同为 IEEE-754 double；所有输出经 `r3=floor(v*1000+0.5)/1000`；独立 Python oracle 从零重写同一规格并逐字段比对 |
| 真实浏览器黑盒 | 判分器不读源码：通过 `window.__scope` 驱动状态机，用真实 `select_option`/`click`/`mouse` 事件与 `getImageData`/截图验证视觉与交互 |
| 可区分偷懒实现 | 52 项检查按 V（视觉像素）/F（真实交互）/Q（20 场景零容差）/S（鲁棒/性能/离线）分组；9 个偷懒变体与 9 个变异体逐类验证 |

## 2. 模块划分（`solution/reference/`）

```
index.html    DOM 契约：工具栏（标的/周期/MA5/MA20/BOLL/副图/缩放平移/实时）、8 项统计、
              3 块画布（1200×640 / 1200×140 / 1200×180）、图例条（21 个值）、6 行行情列表
css/style.css 深色金融风（#0B1220/#0F172A/#1E293B），flex 响应式，文字对比度 ≥4.5:1，hidden 工具类
js/data.js    mulberry32(0x6D2B79F5) PRNG、6 条标的 tick 流（151200 tick）、指数除数、
              合成日历（BASE_MS + 午休 90 分钟跳空）、aggregate1m（未完成末根截断）、
              session-aware aggregate（5/15/30/60 分桶）、r3 舍入
js/indicators.js  SMA(n)、EMA(n)（SMA 播种）、RSI(n)（Wilder）、MACD(12,26,9)（信号 SMA9 播种）、
              BOLL(20,2)（总体标准差）、VWAP（每个 so=true 重置）、allAt()
js/engine.js  状态机 Engine：reset/loadSymbol/setTimeframe/advance/setViewport/panBar/
              zoomIn/zoomOut/setCrosshair/setOverlays/snapshot/dayStats（与 oracle.Engine 同语义）
js/chart.js   Canvas 渲染器：主图（网格/轴标签/MA/BOLL/K 线/最新价虚线+标签/十字光标/时间轴）、
              量副图（涨跌量色柱）、副图（RSI / MACD / 关闭）；颜色常量为规格的一部分
js/app.js     DOM 装配、事件绑定（select/checkbox/button/mouse 十字光标/拖动平移）、
              localStorage['ms_board_layout'] 持久化/恢复（损坏 JSON 静默回退）、
              「开始实时」300ms 定时器、window.__scope 11 方法 + engine getter
tests/        Node 自测 15 项（PRNG 向量、指数除数、午休跳空、聚合计数、舍入、指标边界、
              fixture 4 场景零容差）；fixture 由独立 oracle 生成
```

## 3. 关键设计决策

1. **单一数据权威 + 双实现交叉校验**：`data.js` 与 `indicators.js` 公式与 `oracle.py` 逐运算对应；
   `tools/crosscheck.py` 在 Node 中跑参考引擎 20 场景 43 快照与 oracle 逐字段 `==`，0 diff 后才生成 `goldens.json`。
   verifier 每次运行还会现场用 oracle 重算 goldens（防金标准被篡改）。
2. **种子语义如实定义**：`SEED_BASE=0x5EED2028` 按标的下标派生 6 条流；`reset(seed)` 的 `seed` 仅记录在快照
   `seed` 字段（`Q08/Q19` 专门验证该字段）。这样既满足「固定种子确定性」，又让 6 只标的共享同一套可复现数据，
   避免测试场景依赖任意参数。规格 §1.3 明确写出，不夸大 `seed` 的作用。
3. **午休跳空**：`minuteOffset(p) = p<120 ? p : p+90`，使 11:29→13:00 开盘时刻相差 91 分钟；聚合桶在 `p=120`
   处重新起算（`inDay = p-120` + `+bucketsPerDay` 偏移）；VWAP 以 `so = (p==0||p==120)` 重置。三者共同构成
   「session 感知」：时间轴、聚合、指标均不跨午休/隔夜。
4. **零容差舍入**：所有对外浮点先 `r3` 再比较/展示；DOM 文本格式函数 `fmtPrice/fmtLarge/fmtPct` 用纯算术
   （`floor(|v|*10^d+0.5)`）实现，避免 `toFixed` 的银行家舍入/负零差异；行情列表在参考实现中先 `r3` 再格式化，
   与快照 `legend` 同口径（F10 零容差）。
5. **十字光标联动**：主图画 `[3,3]` 虚线（颜色 #94A3B8）；`uiFromEngine` 在 `snapshot.crosshair` 非空时用
   `crosshair.bar`/`crosshair.*` 更新图例的 OHLCV 与 12 个指标行，`#lg-xhair` 显示「第 N 根 @ HH:MM（十字光标）」；
   `lg-last/lg-change` 始终为最新 bar。鼠标 index 由 `k = first + floor(((clientX-left)*1200/width - 64) / (1116/count))`
   夹取得到，缩放/平移后仍然对齐。
6. **视口 y 轴**：`ymin/ymax` 仅取当前视口内 `min(l)/max(h)`（`Q13/Q15` 验证缩放/窄视口后变化）；单根视口
   `ymin=bars[0].l ≤ ymax=bars[0].h`，不除零崩溃。
7. **流式回放**：`advance(n)` 推进 `revealed` 并重算 bars1m/聚合；`follow=true` 时保持视口长度并右端锁定；
   手动缩放/平移后 `follow=false`，`advance` 不再移动视口（F07）。「开始实时」每 300ms 调 `advance(1)`，
   全部 2520 根后按钮禁用。参考实现 60 步流式回放（advance+render+setCrosshair）合计约 82 ms（平均约 1.4 ms/步）。
8. **DOM 与引擎分离**：`window.__scope` 每个方法调用后统一 `sync()`（渲染 + DOM 更新），因此脚本场景与真实 UI 事件
   走同一条渲染/DOM 路径；F 组用真实事件验证同一语义（例如 F03/F04 切标/切周期后 DOM 与快照同步）。
9. **判分器可子集运行**：`--only`/`--quiet` 支持里程碑检查点；每个 V/F/S 检查独立 `reload()` 清 `localStorage`，
   避免状态串扰；Q 每场景结束 `reset(20260228)` 回默认。
10. **ALT 第二套正确实现**：`verifier/variants/ALT/engine_alt.js` 用闭包 + 状态对象 + 独立快照装配路径重写引擎，
    替换 `js/engine.js` 后仍 52/52 PASS，证明判分针对规格行为而非参考实现内部结构。

## 4. 判别与变异设计

- **偷懒变体 S1–S9**（`verifier/variants/`，每个都是对参考实现的单类「真实偷懒方式」）：
  S1 静态假图（只填背景色）→ 视觉像素类 V06–V10 失败；
  S2 硬编码默认快照 → 交互/推进/光标类失败；
  S3 EMA 无 SMA 播种（指标近似）→ Q 全失败；
  S4 周期切换不重聚合 → F04 与多周期 Q 失败；
  S5 十字光标偏一位 → V06/F08/Q16 失败；
  S6 advance 不推进 → F11/F13/S03 与推进类 Q 失败；
  S7 PRNG 混入 Math.random（非确定性）→ Q 全失败/F10/F13/S05 失败；
  S8 量柱与 MACD 副图缺失 → V09/V10 失败；
  S9 DOM 图例不更新 → V04/V06/F 组 DOM 类失败。
  每个变体都声明 `must_fail`（必须失败）与 `must_pass`（不应被误伤），`check_discrimination.py` 逐项断言。
- **变异套件**（`tools/mutate_tests.py`）：对参考实现注入 9 类单点缺陷（舍入、EMA 播种、RSI 平滑、VWAP 重置、
  60 分钟分桶、初始 revealed、缩放因子、光标越界、localStorage 键），verifier 必须至少杀死各自 `expected_kill` 列表中的检查。

## 5. 已知边界与如实披露

- 造题机无 Docker/make：`environment/Dockerfile`、`solve.sh`、`tests/test.sh` 仅静态检查，未在容器运行；全部实测在原生
  Windows 11 + Python 3.12.10 + Playwright 1.66.1 + Chrome 159 完成。
- `aggregate1m` 的「未完成最后一根」通过 `toTick` 非 60 倍数体现（Node 自测 T06 验证）；`window.__scope.advance(n)` 以整根
  1 分钟 bar 为单位推进（1 步 = 60 tick = 60 秒），这是规格明确的行为，不宣称 tick 级小数推进。
- 合成行情仅用于基准评测，不是真实市场数据，不构成任何投资建议。
