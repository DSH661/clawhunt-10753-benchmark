# 星港行情走势数据看板 — Visual Coding 数据看板基准题包（#10753 / 题号 #02028）

> 一道完整的「行情走势 · Visual Coding 数据看板 · 困难」题：**纯 HTML/CSS/原生 JS + Canvas 2D、零第三方依赖、离线可运行**的
> 中文行情走势看板，含**原始需求、输入素材、参考成品、验收 rubric** 四部分，配独立 Python oracle + 真实无头 Chrome 判分器（52 项）、
> 判别套件（ALT 第二套正确实现 + S1–S9 偷懒变体）、变异套件（10 个变异体）、里程碑检查点（M0–M5）、真实独立模型试做与反作弊审计。

- 订单：ClawHunt #10753 `[客户代发] B1 Visual Coding 数据看板·行情走势·困难·#02028`
- 授权：MIT + 中英双语 AI 训练/评测/改写授权（见 `LICENSE`）；全部数据为固定种子合成，无真实行情/隐私/凭证
- 判分入口：`python verifier/run_verifier.py --target solution/reference --out verifier/report.json`（52 项，全过才 PASS）

## 一、四部分（一个仓库齐全）

| 部分 | 路径 | 内容 |
|---|---|---|
| ① 原始需求 | `task/TASK.md` | 虚构委托方「星港数据实验室」的**三轮委托**（v1 基础 K 线看板 → v2 指标链/十字光标/缩放平移/副图 → v3 确定性 `window.__scope`/流式回放/持久化/离线）+ 非目标 + 交付物 + 5 条验收映射 |
| ② 输入素材 | `task/docs/MARKET_SPEC.md` | MARKET_SPEC v1（判分唯一依据）：6 标的合成行情、mulberry32 PRNG 显式步骤、午休 90 分钟跳空与多周期聚合、SMA/EMA(播种)/RSI(Wilder)/MACD/BOLL/VWAP 公式与空值边界、`window.__scope` 11 方法语义、`ms-snapshot-v1` 16 字段、DOM 契约 50 个 id、数字格式、交互语义、Canvas 配色与布局 |
| | `task/docs/wireframes/{overview,crosshair,indicators}.{svg,png}` | 3 组原创设计稿（6 张，程序化生成） |
| | `task/data/market-config.json`、`task/data/inputs/scenarios.json` | 合成行情配置 `ms-config-v1`（常量/标的/除数/布局/配色/DOM/接口）；8 段公开样例脚本 `ms-scenario-v1`（仅输入 ops） |
| | `task/starter/index.html` | 起始骨架（仅占位页；空提交基线 2/52） |
| | `task/docs/baseline.md`、`repro.md` | 环境基线、实测数字与复现指南 |
| ③ 参考成品 | `solution/reference/`（10 文件） | `index.html`、`css/style.css`、`js/data.js`、`js/indicators.js`、`js/engine.js`、`js/chart.js`、`js/app.js`、`README.md`、`tests/market.test.js`（15 项 Node 自测）、`tests/fixtures/engine-goldens.json`（oracle 生成的 4 场景固定快照） |
| | `solution/reference-solution.patch` | starter → reference 统一 diff（`git -c core.autocrlf=false apply` 后与 `solution/reference` 10 文件逐字节一致） |
| | `solution/DESIGN.md`、`BENCHMARKS.md` | 架构与设计决策；真实性能/判分数字 |
| ④ 验收 rubric | `rubric.md` / `rubric.json` | **52 条是/否判定**（视觉 V01–V12、功能 F01–F14、定量 Q01–Q20、冒烟 S01–S06），每条含判定方法、阈值、证据与 verifier check id |

## 二、判分器与质量保证

- **独立 Python oracle**（`verifier/oracle.py`，纯标准库，不引用参考 JS）：从零实现 PRNG、tick 流、指数除数、session 聚合、6 类指标、
  Engine 状态机与 `ms-snapshot-v1`；`verifier/goldens.json` 固化 **20 个 Q 场景（23 次 capture + 20 个终态 = 43 个快照）**；
  判分时先现场用 oracle 重算核对 goldens 完整性，再与真实无头 Chrome 中 `window.__scope` 的实时快照**逐字段零容差**比较。
- **真实浏览器黑盒**（`verifier/run_verifier.py`，Playwright 1.66.1 驱动系统 Chrome 无头）：V 组用截图 Pillow 统计 + `getImageData` 精确颜色/像素计数；
  F 组用真实 `select_option`/`click`/`mouse` 事件；S 组用 `file://` 离线、性能计时、两次加载确定性、损坏 localStorage 恢复。
- **判别套件**（`verifier/check_discrimination.py` + `verifier/variants/`）：`ALT`（闭包/状态对象式第二套正确引擎）必须 **52/52 PASS**；
  S1–S9 九类偷懒/错误实现必须 FAIL 且命中各自 `must_fail`、不误伤 `must_pass`。
- **变异套件**（`tools/mutate_tests.py`）：对参考实现逐个注入 10 类单点缺陷，官方 verifier 必须杀死每个变异体（`verifier/mutation-report.json`）。
- **里程碑**（`milestones/`）：M0 基线复现 → M1 数据/指标（Q01–Q11）→ M2 状态机（Q12–Q20）→ M3 视觉（V01–V12）→ M4 交互（F01–F14）→ M5 稳健与全量（S01–S06 + 52/52）；
  依赖图见 `dag.md`；6 个检查点脚本真实调用 verifier 子集，原始输出在 `logs/milestones.log`。
- **真实模型试做**（`trial/`）：全新隔离会话在仅含 `task/` + `workspace/` 的沙箱中独立实现，离场后由官方 verifier 黑盒判分，如实记录失败；
  反作弊审计见 `audit/ANTI_CHEAT.md` 与 `trial/model-trial/safety-scan.json`。

## 三、实测结果（全部真实运行，原始输出在 `logs/` 与 `verifier/*.json`）

| 项目 | 结果 |
|---|---|
| 参考成品 `solution/reference/` | **52/52 PASS**（V 12/12、F 14/14、Q 20/20、S 6/6；约 25 s） |
| 空提交骨架 `task/starter/` | **2/52 FAIL**（仅 V02 无横向溢出、S02 零外部请求通过） |
| ALT 第二套正确实现 | **52/52 PASS** |
| 偷懒变体 S1–S9 | 全部 **FAIL** 且命中 must_fail / 不误伤 must_pass（ALT+S1–S9 共 10 变体 260.6 s，`logs/discrimination.log`） |
| 变异体 M01–M10 | **10/10 被杀死**（257.6 s；`verifier/mutation-report.json`、`logs/mutation.log`） |
| Node 自测 | `node --test tests/market.test.js` → **15 pass / 0 fail**（约 0.2 s） |
| JS ↔ Python 交叉校验 | 20 场景 / 43 快照 **0 diff**（`logs/crosscheck.log`） |
| 流式回放性能（S03） | 60 次 `advance(1)`+渲染+`setCrosshair` 约 **82 ms**（预算 3000 ms） |
| 参考站点请求 | 7 个同源请求（index.html + css + 5 js），**0 外部请求**，`file://` 离线可用，0 console/page 错误 |
| 真实模型试做 | 独立新会话（`deepseek-v4.1-flash#max`，22 分钟）**51/52 FAIL**（仅 F10：行情列表半分舍入；V 12/12、F 13/14、Q 20/20、S 6/6），详见 `trial/TRIAL.md` 与 `logs/model-trial.log`；沙箱扫描 outside=0/forbidden=0/network=0/task 写入=0 |
| 题包自检 | `python tools/check_package.py --no-write` → **4/4 parts present** + `manifest: ok` |

关键数字速查：`SEED_BASE=0x5EED2028`、`DIVISOR=2.10155`、`TOTAL_BARS=2520`、`r3(XHG[0])=999.747`、`r3(BLE[0..2])=88.308/88.299/88.352`、
午休跳空 91 分钟、300 根 1m → 5m 60 / 30m 10 / 60m 5、默认快照 `seed=20260228, revealedBars=300, tickIndex=18000, viewport={240,299}`。

## 四、复现命令（包根执行；Windows 11 + Python 3.12.10 + Playwright 1.66.1 + Pillow 13.0.0 + Node v22.23.2 + Chrome 159）

```bash
python -X utf8 tools/check_package.py --no-write      # 4/4 parts present + manifest: ok
python -X utf8 tools/gen_assets.py --check            # OK (6 text assets + 3 PNG wireframes)
python -X utf8 tools/gen_goldens.py --check           # OK (20 scenarios)
python -X utf8 tools/crosscheck.py                    # 20/20 scenarios, 43 snapshots, 0 diff -> OK
cd solution/reference && node --test tests/market.test.js && cd ../..
python -X utf8 verifier/run_verifier.py --target solution/reference --out verifier/report.json   # 52/52 PASS
python -X utf8 verifier/run_verifier.py --target task/starter --out verifier/starter-report.json --evidence <temp>  # 2/52 FAIL
python -X utf8 verifier/check_discrimination.py       # ALL OK (10 variants)
python -X utf8 tools/mutate_tests.py                  # ALL KILLED (10/10)
python -X utf8 milestones/checkpoints/checkpoint_m0.py   # 以及 m1..m5
cd solution/reference && python -m http.server 8080   # 浏览器打开 http://127.0.0.1:8080/ 手动验收
```

## 五、目录结构

```
task/            TASK.md、docs/{MARKET_SPEC.md,baseline.md,repro.md,wireframes/*}、data/{market-config.json,inputs/scenarios.json}、starter/index.html
solution/        reference/（10 文件）、reference-solution.patch、DESIGN.md、BENCHMARKS.md、solve.sh
verifier/        oracle.py、q_scenarios.py、run_verifier.py、goldens.json、check_discrimination.py、variants/{ALT,S1..S9}、
                 report.json、starter-report.json、discrimination-report.json、mutation-report.json、evidence/*.png
rubric.md/json   52 条验收 rubric
tools/           gen_assets.py、gen_goldens.py、crosscheck.py、check_package.py、make_manifest.py、mutate_tests.py
milestones/      milestones.md、dag.md、checkpoints/{_lib.py,checkpoint_m0..m5.py,README.md}
environment/     Dockerfile（Harbor 环境镜像；造题机无 Docker 未执行）、README.md
tests/test.sh    Harbor 判分入口（bash -n 语法检查；未在容器运行）
task.toml / instruction.md   Harbor 任务元数据与 agent 指令
audit/           ANTI_CHEAT.md（题包级 + 真实模型试做安全审计）
trial/           TRIAL.md、trial.json、model-trial/（prompt、transcript、process、session-meta、changed-files、diff.patch、verifier-report、safety-scan）
records/         timeline.json、timestamps.md（制作/验证时间线）
logs/            verifier-reference、verifier-starter、discrimination、mutation、node-test、clean-repro、check_package、gen-assets-check、crosscheck、milestones、model-trial
SOURCES.md / THIRD-PARTY.md / UNIQUENESS.md / LICENSE / README.md / MANIFEST.sha256 / package-report.json
```

## 六、如实披露的边界

- 造题机（Windows 11 原生）**没有 Docker / make**：`environment/Dockerfile`、`solution/solve.sh`、`tests/test.sh` 仅做静态检查（含 `bash -n`），
  未在容器中执行；全部实测用原生 Python 3.12.10 + Playwright 1.66.1 + 系统 Chrome 159 + Node v22.23.2 完成。
- 所有行情为合成数据（虚构星港市场），不是真实市场数据；`reset(seed)` 的 `seed` 仅记录在快照 `seed` 字段，数据流种子由
  `SEED_BASE + 标的下标` 固定派生（规格 §1.3 已明确）。
- `advance(n)` 以整根 1 分钟 bar 为单位推进（1 步 = 60 tick）；未完成末根截断由 `aggregate1m` 的 `toTick` 语义支持（Node 自测 T06 验证）。
- 全部数字来自本机真实运行（`logs/` 与 `verifier/*.json` 原始输出），没有任何估算或编造。
