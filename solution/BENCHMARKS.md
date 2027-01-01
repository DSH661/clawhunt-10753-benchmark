# BENCHMARKS.md — 实测数字与复现（#10753「星港行情走势数据看板」）

> 全部数字来自本机真实运行（Windows 11 原生，Python 3.12.10 + Playwright 1.66.1 + Pillow 13.0.0 + Node v22.23.2 + Chrome 159.0.8154.113），
> 原始输出保存在 `logs/` 与 `verifier/*.json`。修改文档不会改变这些数字；若重跑，以新生成的报告为准。

## 1. 判分结果总览

| 对象 | 命令 | 结果 | 耗时 | 原始记录 |
|---|---|---|---|---|
| 参考成品 `solution/reference/` | `verifier/run_verifier.py --target solution/reference --out verifier/report.json` | **52/52 PASS**（V 12/12、F 14/14、Q 20/20、S 6/6） | 约 25 s | `verifier/report.json`、`logs/verifier-reference.log` |
| 起始骨架 `task/starter/` | 同上 `--target task/starter --evidence <temp>` | **2/52 FAIL**（仅 V02、S02 通过） | 约 30 s | `verifier/starter-report.json`、`logs/verifier-starter.log` |
| 第二套正确实现 ALT | `verifier/check_discrimination.py` | **52/52 PASS** | 约 25 s | `verifier/discrimination-report.json`、`logs/discrimination.log` |
| 偷懒/错误变体 S1–S9 | 同上 | 9/9 **FAIL** 且命中 must_fail、不误伤 must_pass | 合计约 261 s | 同上 |
| 变异体 M01–M10 | `tools/mutate_tests.py` | **10/10 被杀死**（expected_kill 全部 FAIL） | 257.6 s | `verifier/mutation-report.json`、`logs/mutation.log` |
| 真实独立模型试做 | 独立会话 + 官方 verifier | **51/52 FAIL**（V 12/12、F 13/14、Q 20/20、S 6/6；仅 F10 半分舍入差异） | 判分 23.4 s（会话 22 分 14 秒） | `trial/TRIAL.md`、`trial/trial.json`、`logs/model-trial.log` |

### 判别套件实测通过数（`logs/discrimination.log`）

| 变体 | 说明 | 通过数 | 结果 |
|---|---|---|---|
| ALT | 闭包/状态对象式第二套正确引擎 | 52/52 | PASS |
| S1 | 静态假图（只填背景色） | 47/52 | FAIL（V06–V10） |
| S2 | 硬编码默认快照 | 19/52 | FAIL（交互/推进/光标类） |
| S3 | EMA 无 SMA 播种（指标近似） | 45/52 | FAIL（Q05/Q06/Q07/Q10/Q11/Q16/S05） |
| S4 | 周期切换不重聚合 | 42/52 | FAIL（F04 + 多周期 Q + S05） |
| S5 | 十字光标偏一位 | 47/52 | FAIL（V06/F08/Q16/Q20/S05） |
| S6 | advance 不推进 | 28/52 | FAIL（F07/F11/F13/S03 + 推进类 Q） |
| S7 | PRNG 混入 Math.random（非确定性） | 29/52 | FAIL（Q 全失败 + F10/F13/S05） |
| S8 | 量柱与 MACD 副图缺失 | 50/52 | FAIL（V09、V10） |
| S9 | DOM 图例不更新 | 41/52 | FAIL（V04/V06/V09/V10 + F DOM 类） |

> 以 `verifier/discrimination-report.json` 为准（表中为实测通过数，最终耗时/数值见 `logs/discrimination.log`）。

## 2. 数据/指标/引擎实测数字

| 项目 | 实测值 | 来源 |
|---|---|---|
| Node 自测 `node --test tests/market.test.js` | **15 pass / 0 fail**（约 0.2 s） | `logs/node-test.log` |
| JS 引擎 ↔ Python oracle 交叉校验 | 20 场景 / 43 快照（23 capture + 20 final）**0 diff** | `logs/crosscheck.log` |
| `DIVISOR` | `2.10155` | `verifier/oracle.py` / `data.js` |
| `TOTAL_BARS` × `TICKS_PER_BAR` | 2520 × 60 = 151,200 tick/标的 | 规格 §1 |
| `mulberry32(0x5EED2028)` 前 4 输出 | 0.35749922040849924, 0.16248430404812098, 0.2427838845178485, 0.21547448192723095 | Node T02 / oracle |
| `r3(XHG[0])`、`r3(BLE[0..2])`、BLE `vols[0..1]` | 999.747；88.308 / 88.299 / 88.352；1439 / 1769 | Node T03/T04 |
| 午休跳空 | `(openMs(120) − openMs(119)) / 60000 = 91` 分钟 | Node T05 |
| 默认快照 | seed 20260228 / XHG / 1 分 / revealed 300 / tickIndex 18000 / bars 300 / viewport {240,299} / day 1 / legend.last.c 994.394 | `verifier/report.json` Q01/F02 |
| 300 根 1m 聚合计数 | 5m 60、30m 10、60m 5（末根 i=295/270/240） | F04 / Node T07 |
| 推进边界 | revealed 480 为第 1 个可见交易日收盘；481 跨入第 2 日；封顶 2520 | Q03/Q04/Q19 |
| 默认 20 场景关键终态 | Q02 bars=360 c=1023.776；Q06 bars=24；Q07 bars=15；Q11 bars=50；Q19 bars=2520；Q20 bars=482 viewport {430,459} | `verifier/report.json` |

## 3. 视觉与交互实测数字（参考成品）

| 项目 | 实测值 | 检查 |
|---|---|---|
| 1440×900 画布几何 | main 1274×679.5（内部 1200×640）、vol 1274×148.6、sub 1274×191.1；页面 scrollWidth=1440 无横向溢出（纵向 1588 可滚动） | V01/V02 |
| 1280×720 | main 宽 1234、right 1257、scrollWidth 1280 | V03 |
| 1920×1080 | main 宽 1274（不拉伸）、scrollWidth 1920、legend/quote 可见 | V11 |
| 文字对比度 | #board-title 17.42、.stat-label 6.96、#lg-last 14.48、#quote-list th 6.96（均 ≥4.5） | V05 |
| 主图亮像素 / 颜色 | 38,687 / 549,072 = **7.05%**，量化颜色 259 种 | V07 |
| K 线精确色像素 | 涨 #E53935 = 12,168 px；跌 #2EA043 = 11,223 px | V08 |
| MA 线精确色 | MA5 #F59E0B = 886 px；MA20 #38BDF8 = 930 px（V07 阶段） | 探针/Node |
| 量柱 / RSI 像素 | volUp 38,707 + volDown 36,000 px；RSI #F472B6 = 918 px | V10 |
| BOLL + MACD（advance 120） | BOLL 中轨 853 px；MACD 903 px；信号 877 px；柱 2,529 px | V09 |
| 十字光标 index 280 | 虚线色像素 256；#lg-xhair「第 280 根 @ 15:10（十字光标）」；图例 20/20 值零容差 | V06 |
| 行情列表 6 行 | 与 oracle legend 的 last/chg/pct/vol 全部一致（6 行 × 5 字段 + 样式） | F10 |
| 实时回放 | 1 s 内 revealed +3；暂停 700ms 冻结；恢复继续 +2 | F11 |
| S03 流式回放性能 | 60 次 advance(1)+渲染+setCrosshair 合计约 **81.6 ms**（预算 3000 ms） | S03 |
| 同源请求 | 7 个（index.html、css/style.css、js/{data,indicators,engine,chart,app}.js），外部请求 0；`file://` 可运行 | S02/S04 |
| 证据截图 | v01-overview-1440.png ≈ 91 KB；v06-crosshair-1440.png ≈ 95 KB；v09-macd-boll-1440.png ≈ 107 KB；s03-replay-1440.png ≈ 87 KB（均 std>23、colors>1800） | `verifier/evidence/` |

## 4. 性能与资源

- 参考站点：10 个文件，站点代码约 1,330 行（HTML 131、CSS 144、JS 5 文件约 1,240 行）；无第三方库、无构建步骤、无外部字体/图片/网络请求。
- 首屏 JS 数据生成：6 条 151,200 tick 流（mulberry32，约 90 万次随机调用）在 Chrome 中 < 300 ms；全部场景判分总耗时约 25 s（含 20 个 Q 场景 + 加载 40+ 次页面 + 截图）。
- Node 自测总耗时约 0.2 s；`tools/crosscheck.py` 约 1 s；`tools/gen_goldens.py` 约 6 s（冷启动）。

## 5. 复现

见包根 `README.md` §四 与 `task/docs/repro.md`。clean-room 复现记录（全新临时拷贝中重跑 gen_assets/gen_goldens/crosscheck/node test/verifier reference+starter/check_package）保存在 `logs/clean-repro.log`。
