# milestones.md — 里程碑拆解（#10753「星港行情走势数据看板」）

> 将「从零交付 52/52 的行情走势看板」拆成 6 个可独立验收的里程碑（M0–M5）。每个里程碑都有明确的
> 可运行检查点（`milestones/checkpoints/checkpoint_m*.py`，真实调用官方 verifier 子集）、通过判据与对应交付物。
> 依赖关系见 `milestones/dag.md`；真实运行记录见 `logs/milestones.log`。

| 里程碑 | 目标 | 对应检查 | 通过判据（检查点） | 交付物 |
|---|---|---|---|---|
| **M0 基线复现** | 起始骨架只过「无横向溢出 + 零外部请求」；素材/金标准/交叉校验可重建 | V02、S02 通过；V01/F01/Q01/S01 失败 | `checkpoint_m0.py` OK（6 项断言 + `gen_assets --check` + `gen_goldens --check` + `crosscheck`） | `task/starter/`、`task/data/*`、`task/docs/wireframes/*`、`verifier/goldens.json` |
| **M1 数据引擎与指标链** | mulberry32、6 条 tick 流、指数除数、午休跳空、1m/多周期聚合、SMA/EMA/RSI/MACD/BOLL/VWAP、r3、基础 reset/advance 快照 | Q01–Q11 | Q01–Q11 全部 PASS（与独立 oracle 零容差） | `solution/reference/js/data.js`、`js/indicators.js`、`js/engine.js`（reset/advance/snapshot） |
| **M2 状态机与视口操作** | 切标的/切周期重聚合、缩放/平移夹取、setViewport 归一、follow 语义、十字光标与越界 null、覆盖层合并、TOTAL_BARS 封顶 | Q12–Q20 | Q12–Q20 全部 PASS | `js/engine.js` 完整、`verifier/q_scenarios.py` |
| **M3 视觉渲染** | 三画布 1200×640/140/180 纵向堆叠、深色金融配色、K 线红涨绿跌、MA/BOLL/VWAP 线、量柱、RSI/MACD 副图、十字光标虚线、DOM 契约、对比度、响应式无横向溢出 | V01–V12 | V01–V12 全部 PASS + 4 张 evidence 截图 | `solution/reference/index.html`、`css/style.css`、`js/chart.js`、`js/app.js`（DOM 装配） |
| **M4 真实交互与同步** | 真实 select/checkbox/button/mouse 事件生效；图例条/统计条/行情列表与快照逐字符一致；300ms 实时回放与暂停/继续；`ms_board_layout` 持久化与损坏回退 | F01–F14 | F01–F14 全部 PASS | `js/app.js`、`task/docs/MARKET_SPEC.md` §5–§7 |
| **M5 稳健性与交付** | 综合脚本零错误、零外部请求、file:// 离线、60 步回放性能预算、两次加载重放确定性、边界与损坏存储恢复；全量 52/52 | S01–S06 + 全量 V/F/Q/S | `checkpoint_m5.py` OK（S 6/6 + 全量 52/52） | `verifier/run_verifier.py`、`verifier/report.json`、判别套件（ALT + S1–S9）、变异套件、全部文档与日志 |

## 每个里程碑的验收动作（都可复跑）

1. 运行对应 `checkpoint_m*.py`（真实无头 Chrome + 独立 oracle，子集耗时约 5–15 秒）。
2. `python verifier/run_verifier.py --target solution/reference --out verifier/report.json` 全量 52 项。
3. 里程碑 M3 起同时核对 `verifier/evidence/` 4 张截图（`v01-overview-1440.png`、`v06-crosshair-1440.png`、
   `v09-macd-boll-1440.png`、`s03-replay-1440.png`）非空且与对应检查一致。
4. 里程碑 M5 后运行 `verifier/check_discrimination.py`（ALT 52/52 PASS，S1–S9 全部 FAIL 且命中 must_fail）、
   `tools/mutate_tests.py`（10 个变异体全部被杀死）与 `tools/check_package.py --no-write`（4/4 parts + manifest ok）。

## 失败时的定位提示

- Q 组失败：先用 `python tools/crosscheck.py`（Node 中跑参考引擎对比 oracle）判断是数据/指标/状态机逻辑偏差还是浏览器端问题；
  detail 会给出第一个不同字段路径（如 `final.legend.rsi14: js=... oracle=...`）。
- V 组失败：detail 给出像素计数/几何数值/缺失 id/低对比度选择器；F 组失败给出 DOM 文本与期望值。
- 偷懒或绕过：判别套件与变异套件给出每种缺陷应被哪些检查杀死。
