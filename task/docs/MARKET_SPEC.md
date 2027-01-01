# MARKET_SPEC v1 — 「星港行情走势数据看板」规格（判分唯一依据）

> 题号 **#02028** · 类型 **B1 Visual Coding 数据看板** · 场景 **行情走势** · 难度 **困难**
> 本文件定义全部数值、顺序、接口与 DOM 契约。判分器（`verifier/run_verifier.py` + 独立 Python oracle
> `verifier/oracle.py`）对脚本场景做**逐字段零容差**比对，对真实无头 Chrome 做视觉/功能/冒烟黑盒检查。
> 所有浮点输出都经 `r3(v) = floor(v * 1000 + 0.5) / 1000` 舍入；数据路径只允许 `+ - * / floor sqrt`，
> **禁止** `Math.random` / `Date.now` / 三角函数 / 对数 / 指数（保证 JS 与 Python IEEE-754 double 逐位一致）。

## 1. 合成行情数据（`js/data.js` 等价物）

### 1.1 常量（TICKS_PER_BAR 等）

| 名称 | 值 | 说明 |
|---|---|---|
| `SEED_BASE` | `0x5EED2028` = 1592238120 | 数据流种子基准（纪念题号 #02028） |
| `TICKS_PER_BAR` | 60 | 每根 1 分钟 bar 由 60 个 tick 聚合（每秒 1 tick） |
| `MIN_PER_DAY` | 240 | 每交易日 240 分钟（上午 120 + 下午 120） |
| `MORNING` | 120 | `p ∈ [0,120)` 为上午，`p ∈ [120,240)` 为下午 |
| `WARMUP_BARS` | 120 | 第 0 个交易日为隐藏预热（完整上下午），可见行情从第 1 个交易日 09:30 开始 |
| `DAYS` | 10 | 可见行情 10 个交易日 |
| `TOTAL_BARS` | `WARMUP_BARS + DAYS * MIN_PER_DAY` = **2520** | 1 分钟 bar 总数（含预热） |
| `BASE_MS` | `1776695400000` | 第 0 根 bar（预热第 1 根）开盘时刻的合成 epoch 毫秒 |
| 默认 `seed` | `20260228` | `reset()` 默认会话 seed（仅记录到快照 `seed` 字段） |
| 初始 `revealed` | 300 | `reset()` 后已揭示的 1 分钟 bar 数（预热 120 + 第 1 个可见交易日 180 根） |
| 默认视口长度 | 60 | `reset()`/`loadSymbol()`/`setTimeframe()` 后视口为最后 60 根（或全部） |

### 1.2 标的表（6 只，顺序即 `SYMBOLS` 顺序与种子下标）

| # | code | name | kind | startPrice | weight | mu | sigma | baseVol | volSpan |
|---|---|---|---|---|---|---|---|---|---|
| 0 | XHG | 星港综合指数 | index | 1000.00 | —（合成） | — | — | — | — |
| 1 | BLE | 蓝湾科技 | stock | 88.40 | 9 | 0.0000035 | 0.00060 | 1200 | 900 |
| 2 | HSE | 红杉能源 | stock | 54.20 | 7 | -0.0000012 | 0.00045 | 1800 | 1400 |
| 3 | JGA | 金谷农业 | stock | 21.75 | 5 | 0.0000010 | 0.00038 | 900 | 700 |
| 4 | QLM | 青林制造 | stock | 132.60 | 4 | 0.0000006 | 0.00052 | 600 | 500 |
| 5 | WVN | 万维网络 | stock | 47.90 | 6 | 0.0000022 | 0.00070 | 1500 | 1200 |

**指数除数**：`DIVISOR = (9*88.40 + 7*54.20 + 5*21.75 + 4*132.60 + 6*47.90) / 1000.0 = 2.10155`（使基期加权均值 = 1000.00）。

### 1.3 PRNG：mulberry32（`0x6D2B79F5`，32 位状态）

```
a = seed >>> 0
每次调用：
  a = (a + 0x6D2B79F5) | 0                      // ToInt32，随后按 uint32 处理
  t = Math.imul(a ^ (a >>> 15), 1 | a)          // 有符号 32 位乘法
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t // 先 ToInt32 再与 t 异或
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296  // uint32 → [0,1) double
```

Python 等价实现见 `verifier/oracle.py::mulberry32`（`Math.imul` 为有符号 32 位截断乘法；`>>>` 为逻辑右移；`^` 按 32 位位型）。
固定向量：`mulberry32(0x5EED2028)` 前 4 个输出依次为
`0.35749922040849924, 0.16248430404812098, 0.2427838845178485, 0.21547448192723095`。

**种子派生**：`seedFor(code) = (SEED_BASE + index(code)) >>> 0`（XHG=基准，BLE=+1，HSE=+2，JGA=+3，QLM=+4，WVN=+5）。
`reset(seed)` 的 `seed` 参数只写入快照 `seed` 字段，不影响行情流（行情流恒由 `SEED_BASE + 标的下标` 派生）。

### 1.4 价格与成交量生成（每只成分股，`n = TOTAL_BARS * TICKS_PER_BAR = 151200` tick）

```
rnd = mulberry32(seedFor(code))
p = startPrice
for t in 0..n-1:
  u = [rnd(), rnd(), rnd(), rnd()]
  z = (u0 + u1 + u2 + u3 - 2.0) * 1.7320508075688772        // √3 常数
  q = p * (1.0 + mu + sigma * z)
  p = q < 0.5 ? 0.5 : q
  prices[t] = p
  vols[t] = baseVol + floor(rnd() * volSpan)                 // rnd() 再取 1 个
```

- 注意成交量使用的第 5 个随机数紧跟在 4 个价格随机数之后（顺序不可换）。
- 固定向量（BLE）：`r3(prices[0..2]) = 88.308, 88.299, 88.352`，`vols[0..1] = 1439, 1769`。

**指数 XHG**：逐 tick `prices[t] = (Σ_i weight_i * price_i[t]) / DIVISOR`；`vols[t] = Σ_i vols_i[t]`
（按 BLE→HSE→JGA→QLM→WVN 顺序升序累加）。XHG 没有独立随机流。`r3(XHG[0]) = 999.747`。

### 1.5 时间轴

```
dayOf(i)    = floor(i / 240)                 // 0..10（day 0 为预热日；可见日 day 1..10）
minuteOf(i) = i % 240                        // p ∈ [0,240)
minuteOffset(p) = p < 120 ? p : p + 90       // 午休 90 分钟跳空：13:00 对应偏移 +210 分钟
openMs(i)   = BASE_MS + dayOf(i) * 86400000 + minuteOffset(minuteOf(i)) * 60000
isSessionOpen(i) = (minuteOf(i) == 0 || minuteOf(i) == 120)   // 09:30 与 13:00 为时段首根
```

相邻 11:29 与 13:00 两根 bar 的开盘时刻相差 **91 分钟**：`(openMs(120) - openMs(119)) / 60000 == 91`。

### 1.6 聚合

**1 分钟聚合**（`aggregate1m(prices, vols, nbars, toTick)`）：第 `i` 根（`0 ≤ i < nbars`）已收到 tick 数
`got = clamp(toTick - i*60, 0, 60)`；`got == 0` 时停止；否则 `o = prices[t0]`，`h/l = max/min(prices[t0..t0+got-1])`，
`c = prices[t0+got-1]`，`v = Σ vols[t0..t0+got-1]`（`t0 = i*60`），并带 `i, t=openMs(i), so=isSessionOpen(i)`。
`toTick = revealed * 60` 时每根 bar 完整（60 tick）；`toTick` 非 60 倍数时最后一根为未完成 bar（截断）。

**多周期聚合**（`aggregate(bars1m, tf)`，`tf ∈ {5, 30, 60}`；`bucketsPerDay = floor(240 / tf)`）：

```
p = minuteOf(b.i)
inDay = p < 120 ? p : p - 120
dayBucket = floor(inDay / tf) + (p < 120 ? 0 : bucketsPerDay)
key = dayOf(b.i) * (2 * bucketsPerDay) + dayBucket
```

key 相同则合并（`h=max, l=min, c=最后一根.c, v=Σv`），否则开新桶（`i,t,o` 取首根，`so` 取首根）。
每个交易日上午 `120/tf` 桶 + 下午 `120/tf` 桶，午休/隔夜不跨桶。300 根 1m → 5m 60 根、30m 10 根、60m 5 根；
420 根 → 5m 84 根；900 根 → 30m 30 根。

### 1.7 舍入

`r3(v) = floor(v * 1000 + 0.5) / 1000`（JS `Math.floor` 与 Python `math.floor` 同语义；负数同样适用）。

## 2. 技术指标（`js/indicators.js` 等价物）

全部输入为 bar 数组（`{i,t,o,h,l,c,v,so}` 或 `{o,h,l,c,v}`），`end` 缺省为最后一根；索引不足返回 `null`。
求和/迭代一律升序，公式顺序不可交换；RSI 采用 **Wilder 平滑**，EMA 与 MACD 信号线采用 SMA 播种：

| 指标 | 公式 | 首个有效索引（bar 数 n≥） |
|---|---|---|
| `SMA(n)` | `Σ_{end-n+1..end} c / n` | `end ≥ n-1` |
| `EMA(n)` | 以 `SMA(n)` 播种：`out[n-1]=SMA`；`k=2/(n+1)`；`val = val + (c - val) * k` | `end ≥ n-1` |
| `RSI(n=14)` | `d=c[i]-c[i-1]`，`g=max(d,0)`，`l=max(-d,0)`；`i=1..n` 累加后除以 n 为首均值；此后 `avg=(avg*(n-1)+cur)/n`；`avgL==0 && avgG==0 → 50`；`avgL==0 → 100`；否则 `100 - 100/(1+avgG/avgL)` | `end ≥ n`（即 14） |
| `MACD(12,26,9)` | `line = EMA12 - EMA26`（`i ≥ 25`）；`signal = EMA9(line)` 自 `i=25` 起以 `SMA9` 播种（第 9 个有效值 `i=33` 得首个 signal）；`hist = line - signal` | line `≥25`；signal/hist `≥33` |
| `BOLL(20,2)` | `mid = SMA20`；`sd = sqrt(Σ(c-mid)²/20)`（总体标准差）；`[mid-2sd, mid, mid+2sd]` | `end ≥ 19` |
| `VWAP` | `vp=(h+l+c)/3`；每个 `so==true` 的 bar 重置 `num=0,den=0`；`num += vp*v; den += v`；`den==0 → null` 否则 `num/den` | 首根起（重置后的首根） |

`allAt(bars, end)` 返回：`sma5, sma20, ema12, ema26, rsi14, macd, macdSignal, macdHist, bollMid, bollUp, bollDown, vwap`（无效为 `null`）。

## 3. 引擎状态机（`js/engine.js`，`window.__scope` 暴露）

引擎内部状态：`seed, symbol, timeframe("1"|"5"|"30"|"60"), revealed(整数 bar 数 300..2520), follow(bool), viewport{first,last},
crosshair(索引|null), overlays{ma5:true, ma20:true, boll:false, sub:"rsi"|"macd"|"off"}, bars1m, bars`。

- `_barsFor()`：`bars1m = aggregate1m(streams[symbol], TOTAL_BARS, revealed*60)`；`bars = timeframe=="1" ? bars1m : aggregate(bars1m, tf)`。
- `_defaultViewport()`：`{first: max(0, len(bars)-60), last: len(bars)-1}`。
- `reset(seed, opts?)`：`revealed=300; follow=true; crosshair=null;` overlays 先重置为默认 `{ma5:true,ma20:true,boll:false,sub:"rsi"}` 再合并
  `opts.overlays`（若提供）；`symbol=opts.symbol||"XHG"`；`timeframe=String(opts.timeframe||"1")`；`seed=(seed|0)>>>0`；
  `_barsFor(); _defaultViewport(); return snapshot()`。
- `loadSymbol(code)`：换标的 → `_barsFor(); _defaultViewport()`（**不改** follow/crosshair/overlays）。
- `setTimeframe(tf)`：`timeframe=String(tf)` → `_barsFor(); _defaultViewport()`。
- `advance(n)`：`revealed = min(TOTAL_BARS, revealed + n)`；`_barsFor()`；若 `follow` 为真则保持当前视口长度并锁定右端：
  `viewport = {first: max(0, len(bars) - vlen), last: len(bars) - 1}`（`vlen` 为推进前视口长度）。
- `setViewport(first, last)`：`f=max(0, first|0)`；`l=min(len(bars)-1, last|0)`；若 `f > l` 则 `f = l`；`follow=false`。
- `panBar(delta)`：`f=first+delta; l=last+delta`；若 `f<0` 则 `l-=f; f=0`；若 `l>len-1` 则 `f-=(l-(len-1)); l=len-1`；
  再夹到 `[0,len-1]`；`follow=false`。
- `zoomIn()`：`nl = max(10, floor(vlen/2))`；follow 时 `{max(0,len-nl), len-1}`，否则 `{max(0, viewport.last-nl+1), viewport.last}`。
- `zoomOut()`：`nl = min(len(bars), vlen*2)`；其余同 zoomIn。
- `setCrosshair(index)`：`idx=index|0`；`idx<0 || idx>len(bars)-1` → `null`，否则 `idx`。
- `setOverlays(o)`：浅合并到 `overlays`（不改 follow）。
- `snapshot()`：见 §4。`ymin/ymax` 只统计**当前视口内** bar 的 `l` 最小值与 `h` 最大值。

## 4. 快照 `ms-snapshot-v1`（零容差比对对象）

顶层键（顺序固定）：`format("ms-snapshot-v1"), seed, symbol, timeframe, tickIndex(revealed*60), revealedBars, totalBars(2520),
barCount(len(bars)), viewport{first,last}, bars[], legend{}, crosshair|null, ymin, ymax, dayStats{}, layout{}`。

- `bars[k]`（视口内每根）：`{i, t, o, h, l, c, v, so}`，浮点均 `r3`。
- `legend`：`{last: {i,t,o,h,l,c,v,so}, prevClose, change, changePct, sma5, sma20, ema12, ema26, rsi14, macd, macdSignal,
  macdHist, bollMid, bollUp, bollDown, vwap}`；其中 `last` = 最后一根 bar（`bars[len-1]`），`prevClose = r3(bars[len-2].c)`（不足 2 根时取自身），
  `change = r3(last.c - prevClose_raw)`，`changePct = r3(change_raw / prevClose_raw * 100)`（用未舍入的原始 close 计算），指标取 `allAt(bars, len-1)` 后逐个 `r3`。
- `crosshair`：`null` 或 `{index, bar: {i,t,o,h,l,c,v,so}, ...12 个指标字段}`，指标取 `allAt(bars, index)` 后 `r3`。
- `dayStats`（最后一个已揭示 1m bar 所属交易日）：`day = floor((revealed-1)/240)`；该交易日内 1m bar 的
  `open=首根.o, high=max(h), low=min(l), close=末根.c, vol=Σv`；`prevClose` = 该交易日之前最后一根 1m bar 的 `.c`
  （若不存在则用 `bars1m[0].o`）；`change = r3(close - prevClose)`；`changePct = r3(change_raw / prevClose * 100)`。
- `layout`：`{main:{w:1200,h:640,plot:{left:64,top:8,width:1116,height:492}}, vol:{w:1200,h:140,plot:{left:64,top:10,width:1116,height:120}},
  sub:{w:1200,h:180,plot:{left:64,top:8,width:1116,height:152}}}`。

## 5. DOM 契约（所有 id 必须存在且可见，除默认隐藏的 `#lg-xhair`）

- 标题：`document.title` 含「星港」；`#board-title` 文本「星港行情走势数据看板」。
- 工具栏 `#toolbar`：`#symbol-select`（6 个 option：XHG/BLE/HSE/JGA/QLM/WVN，默认 XHG）、`#tf-select`（option value `1,5,30,60`，默认 1）、
  `#chk-ma5`（默认 checked）、`#chk-ma20`（默认 checked）、`#chk-boll`（默认未选）、`#sub-select`（`rsi`/`macd`/`off`，默认 rsi）、
  `#btn-zoomin`、`#btn-zoomout`、`#btn-left`、`#btn-right`、`#btn-live`（默认文本「开始实时」，运行中「暂停实时」+ class `active`）。
- 统计条 `#stats-panel`：`#st-day`（文本「第 N 日」）、`#st-open`、`#st-high`、`#st-low`、`#st-prevclose`、`#st-vol`、`#st-chg`、`#st-pct`，
  值来自 `snapshot().dayStats`（见 §6 格式）。
- 画布 `#chart-stack`：`#cv-main`（1200×640）、`#cv-vol`（1200×140）、`#cv-sub`（1200×180）自上而下排列，CSS 宽度 100%、高度自适应。
- 图例 `#legend`：`#lg-symbol`（`"代码 · 名称"`）、`#lg-last`、`#lg-change`、`#lg-change-pct`（带 `up`/`down`/`flat` class）、
  `#lg-xhair`（默认 `hidden`）、`#lg-open/#lg-high/#lg-low/#lg-vol`（十字光标 bar 的 o/h/l/v；无光标时为最新 bar）、
  `#lg-sma5/#lg-sma20/#lg-ema12/#lg-ema26/#lg-rsi14/#lg-macd/#lg-macd-signal/#lg-macd-hist/#lg-boll-mid/#lg-boll-up/#lg-boll-down/#lg-vwap`
  以及对应行容器 `#r-sma5/#r-sma20/#r-ema12/#r-ema26/#r-rsi14/#r-macd/#r-macd-signal/#r-macd-hist/#r-boll-mid/#r-boll-up/#r-boll-down/#r-vwap`：
  - 有十字光标时：主价格/涨跌仍取 `legend.last/change`，指标值与 OHLCV 取 `crosshair.*`；`#lg-xhair` 显示
    `"第 <index> 根 @ HH:MM（十字光标）"`（时间 = `bar.t` 的 UTC `HH:MM`，`Math.floor(ms/60000)` 推导）。
  - 无十字光标时：全部取 `legend.*`；`#lg-xhair` 加 `hidden` 且清空。
  - 行显隐：MA5 行随 `overlays.ma5`，MA20 随 `overlays.ma20`，BOLL 三行随 `overlays.boll`，RSI 行随 `sub=="rsi"`，MACD 三行随 `sub=="macd"`；隐藏时加 `hidden`。
- 行情列表 `#quote-panel` / `#quote-list`：6 行 `tr#q-XHG..q-WVN`，每行含 `#q-<code>-name, -last, -chg, -pct, -vol`；
  每行值 = 用当前 `revealed` 对每个标的重新 `aggregate1m` 后的最后一根 bar：`last=c`，`chg = c - 上一根 1m bar 的 c`（不足 2 根用 `o`），
  `pct = chg/pc*100`，`vol = 最后一根 1m bar 的 v`；四个数值先经 `r3` 舍入再按 §6 格式化（与 `legend` 同口径）；`chg>0` 加 `up`，`<0` 加 `down`，`==0` 加 `flat`。
- 页脚 `footer` 文本包含「合成行情」与 `window.__scope`。

## 6. 数字格式（DOM 文本，零容差比对）

- `fmtPrice(v, d)`（`d=2|3`）：`neg = v<0; a=|v|; scaled=floor(a*10^d+0.5); ip=floor(scaled/10^d); fp=scaled%10^d` 零填充 `d` 位；`neg ? "-" : ""` + `ip.fp`。
- `fmtLarge(v)`：`n=floor(v+0.5)`，千分位逗号（如 `1,284,560`）。
- 涨跌/涨跌幅：`(v>=0 ? "+" : "") + fmtPrice(v,2)`；涨跌幅再加 `"%"`。
- 图例指标：`sma5/sma20/ema12/ema26/rsi14/boll中上轨/vwap` 用 `d=2`；`macd/macdSignal/macdHist` 用 `d=3`；`null` 显示 `—`。
- 统计条：开/高/低/前收用 `d=2`；成交量 `fmtLarge`；涨跌/涨跌幅带符号。
- 行情列表：最新/涨跌 `d=2`；涨跌幅 `fmtPct`；成交量 `fmtLarge`。
- `#lg-change/#lg-change-pct/#st-chg/#st-pct/#q-<code>-chg/#q-<code>-pct` 颜色 class：`>0 → up`，`<0 → down`，`=0 → flat`。

## 7. 交互语义（真实浏览器事件）

- `#symbol-select` change → `loadSymbol(value)` 并 `persist()`；`#tf-select`、`#sub-select`、三个复选框 change → `setTimeframe`/`setOverlays` 并 `persist()`。
- 按钮：`#btn-zoomin`→`zoomIn()`；`#btn-zoomout`→`zoomOut()`；`#btn-left`→`panBar(-10)`；`#btn-right`→`panBar(10)`。
- `#btn-live`：启动后每 **300ms** `advance(1)` 并渲染；再次点击暂停；`revealed >= TOTAL_BARS` 时按钮禁用。
- 鼠标在 `#cv-main` 上移动：`rect = cv.getBoundingClientRect(); px = (ev.clientX-rect.left) * (1200/rect.width);
  slot = 1116 / (viewport.last - viewport.first + 1); k = viewport.first + floor((px - 64) / slot)`，
  夹到 `[viewport.first, viewport.last]` 后 `setCrosshair(k)`；鼠标离开画布 → `setCrosshair(-1)`（即 `null`）。
- 在 `#cv-main` 上按下拖动：`dxBars = round(-(e2.clientX - startX) / (rect.width / vlen))`，
  每次移动 `setViewport(startViewportFirst + dxBars, 当前 viewport.last + dxBars)`（`setViewport` 自带夹取），松开后同步渲染/DOM。
- 布局持久化：`localStorage['ms_board_layout']` 存 JSON `{symbol, timeframe, sub, ma5, ma20, boll}`；
  `persist()` 在每次 UI 交互后写入；启动时 `restore()` 读取并恢复（`ma5/ma20` 缺省为 true，`boll` 缺省 false，`sub` 仅接受 `macd`/`off`，其余回 `rsi`；
  JSON 损坏或 localStorage 抛异常时静默忽略，保持默认状态）。**loaded 后 `seed=20260228, revealed=300`。**

## 8. 渲染契约（Canvas 2D，逻辑分辨率固定）

- 颜色常量：背景 `#0B1220`、绘图区 `#0F172A`、网格 `#1E293B`、轴文字 `#64748B`、涨 `#E53935`、跌 `#2EA043`、
  量涨 `#C15448`、量跌 `#4E9A63`、MA5 `#F59E0B`、MA20 `#38BDF8`、BOLL 中轨 `#A78BFA`、BOLL 带 `#64748B`（虚线 `[4,4]`）、
  最新价线 `#F8FAFC`（虚线 `[2,3]`，右侧价格标签牌）、RSI `#F472B6`、MACD `#F472B6` / 信号 `#38BDF8`、
  MACD 柱 `#C15448`/`#4E9A63`、十字光标 `#94A3B8`（虚线 `[3,3]`）。
- 主图：bg 全填 → 绘图区 `plot` 填 `#0F172A` → 4 等分水平网格 + 轴标签（`fmtPrice(p,2)`）→ 覆盖层线（MA5/MA20/BOLL，仅画视口内有效点）→ K 线（涨 `c>=o`；
  实体宽 `max(1, slot*0.62)`，影线宽 1，实体高 `max(1, |y(o)-y(c)|)`）→ 最新收盘价水平虚线 + 右端标签牌 → 十字光标竖虚线 → x 轴时间标签
  （`ticks = max(2, min(8, floor(count/20)))`，标签为 `bar.t + 60000` 的 `HH:MM`）。
  坐标：`slot = plot.width / count`；`xOf(k) = plot.left + (k - first + 0.5) * slot`；
  `priceToY(p) = plot.top + (ymax - p)/(ymax - ymin) * plot.height`（`ymin/ymax` 取视口内 min l / max h）。
- 量副图：每根 bar 柱高 `vmax>0 ? v/vmax*plot.height : 0`，宽 `max(1, slot*0.62)`，颜色随涨跌（`c>=o` 用 `volUp`）；左上轴标签 `fmtLarge(vmax)`。
- 副图：`sub=="rsi"` → 0/25/50/75/100 网格与标签 + RSI 折线；`sub=="macd"` → 以视口内 line/signal/hist 的最小/最大定标（全空时 `[-1,1]`），零轴网格线，
  hist 柱宽 4px（`>=0` 用 `histUp`，否则 `histDown`），line 与 signal 折线；`sub=="off"` → 居中灰字提示。
- 响应式：1440×900 与 1280×720 下**无横向溢出**；主画布显示宽度 ≥ 900px（1440）/ ≥ 1000px（1280）；1920×1080 下主画布宽度不超过 ~1340px（`main max-width:1320px`）。
- 可读性：`#board-title`、`.stat-label`、`#lg-last`、`#quote-list th` 的文字与有效背景 WCAG 对比度 ≥ 4.5:1。

## 9. 性能、鲁棒性与安全

- 全部资源同源静态文件；**零外部网络请求**（无 CDN/字体/图片/接口），`file://` 直接打开可运行（`window.__scope` 正常、无未捕获异常）。
- 加载与综合脚本操作期间 **0 console error / 0 pageerror / 0 requestfailed**。
- 流式回放预算：单次 `advance(1)`+渲染循环 60 步（含 `setCrosshair`）总耗时 < 3000ms（参考实现约 100–300ms）。
- 健壮性：`setCrosshair(-1)`/越界 → `null`；`advance(0)` 不变；`zoomOut` 连续调用最终视口长度 = `barCount`（`{0, len-1}`）；
  `setViewport(0,0)` 可渲染单根视口；`localStorage['ms_board_layout']` 为损坏 JSON 时刷新仍正常回到默认状态。
- 确定性：同一脚本两次独立加载执行，快照逐字段完全相等，且与独立 Python oracle 完全相等。

## 10. 判分结构（52 项 = V12 + F14 + Q20 + S6）

- **V01–V12 视觉**：画布尺寸/纵向堆叠/截图非空、1440 与 1280 无横向溢出、DOM 契约齐全可见、对比度、十字光标虚线像素 + 图例文本、
  主图亮像素与颜色数、涨跌 K 线精确颜色、BOLL+MACD 覆盖层颜色与行显隐、量柱+RSI 颜色、1920 宽屏不拉伸、中文标签齐全。
- **F01–F14 功能**：启动与 `window.__scope` 完整、默认快照元数据、真实 `select_option` 切标的/切周期重聚合、复选框/副图/行显隐与图例值、
  缩放/平移按钮、`advance` 与 follow 语义、真实鼠标移动十字光标索引与图例、拖动平移、行情列表 6 行与 oracle 格式化一致、
  「开始实时」300ms 递增与暂停冻结、`ms_board_layout` 持久化与刷新恢复、统计条与 `dayStats` 同步、图例条与 `legend`/`crosshair` 同步。
- **Q01–Q20 定量**：`verifier/goldens.json` 中 20 个脚本场景（含 23 次中间 capture + 20 个终态）与独立 oracle 零容差（见 §3/§4）。
- **S01–S06 冒烟**：综合脚本零错误、零外部请求、60 步流式回放 + 渲染预算 + 截图、`file://` 离线可运行、
  两次加载重放确定性且等于 oracle、边界操作/损坏 localStorage 恢复。

参考成品：`solution/reference/`（`verifier/report.json` 52/52 PASS）；起始骨架 `task/starter/` 仅 V02、S02 通过（2/52 FAIL）。
