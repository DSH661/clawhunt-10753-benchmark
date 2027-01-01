# TRIAL.md — 真实独立模型试做与反作弊审计记录（#10753「星港行情走势数据看板」）

> 对应验收要求：交付前完成一次**真实、独立、可核验**的模型试做，并在模型离场后用官方判分器如实判分、保留失败记录。
> 机器可读：`trial/trial.json`；完整证据：`trial/model-trial/`；原始判分输出：`logs/model-trial.log`。

## 0. 结论速览（全部实测，非估算）

| 项目 | 实测值 |
|---|---|
| 试做模型 | `opencode-go/deepseek-v4.1-flash`（provider `opencode-go`，variant `max`） |
| 运行器 / agent | OpenCode `2.7.0`，agent `build`；独立新会话 `ses_d2e0114a6ffe2pLXkcLpORkgTy`（全新上下文，无历史对话/答案提示） |
| 授权沙箱 | `trials/10753/model-trial-1`（task/TASK.md、task/docs/{MARKET_SPEC.md,baseline.md,repro.md,wireframes/}、task/data/{market-config.json,inputs/scenarios.json}、workspace/（task/starter 副本，仅占位 index.html，已 git init））；**无** solution/、verifier/、oracle/goldens/报告 |
| 开始 / 进入 idle（UTC） | `2027-01-01T16:04:34.268Z` → `2027-01-01T16:26:48.062Z`（1334.0 s；`idle_outcome=succeeded`） |
| 真实过程规模 | 80 条消息、149 parts、**88 次工具调用**（`{"read": 14, "ctx_execute": 6, "shell": 32, "write": 21, "edit": 15}`） |
| Token（OpenCode 会话数据库原始字段） | input **199940** / output **58686** / reasoning **91082** / cache_read **10152192** / cache_write 0；cost 0.0 |
| 模型改动 | 8 文件（新增 7 / 修改 1 / 删除 0），diff.patch 77,446 字节；最终 workspace 8 文件 |
| 独立判分（模型离场后） | 官方 `verifier/run_verifier.py`（独立 oracle + 真实无头 Chrome，52 项：V12/F14/Q20/S6）：**51/52 FAIL**（25.9 s）；分组 V 12/12、F 13/14、Q 20/20、S 6/6 |
| 失败记录（如实保留） | F10 |

## 1. 失败检查明细（模型离场后官方判分原始 detail）

- **F10** 行情列表 6 行与 oracle 零容差：最新/涨跌/涨跌幅/成交量文本 + up/down 样式 — `BLE.pct='-0.30%' != '-0.31%'; JGA.last='22.72' != '22.73'`

## 2. 真实过程与可核验产物

- 完整原始 `transcript.json`（830,510 字节；session `ses_d2e0114a6ffe2pLXkcLpORkgTy`）与 `transcript-manifest.json`、`session-meta.json`、`process.md`、`prompt.txt`。
- 模型改动：`changed-files.json`（新增 7 / 修改 1 / 删除 0）、`diff.patch`（77,446 字节）、`workspace-final.sha256`（8 文件）。
- 官方判分原始输出：`logs/model-trial.log`、`logs/model-trial-evidence/`（截图证据）、`trial/model-trial/verifier-report.json`、`verifier/model-trial-report.json`。
- 模型在沙箱内自主完成实现与自测，自行收尾；模型离场后由官方 verifier 在独立环境黑盒判分（读取 workspace 静态文件 + 无头 Chrome，不修改被测文件）。

## 3. 反作弊审计（详见 `audit/ANTI_CHEAT.md` 与 `trial/model-trial/safety-scan.json`）

- transcript 静态扫描（88 次工具调用的路径/shell/写入内容）：沙箱外路径访问 **0**、参考解/判分器/答案/凭证路径命中 **0**、实际联网 **0**、本机 127.0.0.1 自测请求 0 次；
- 冻结任务文件（task/TASK.md、docs、data）与题包逐字节一致：`frozen_ok=True`；workspace 外部 URL 引用 0 个、可疑外部脚本/样式引用 0 个。
- 判分独立性：verifier 只通过无头 Chrome 黑盒加载 workspace 的 index.html；期望值来自独立 Python oracle 与 goldens，不读取模型生成的任何报告/自测结果。

## 4. 与题包基线的区分

- 上表为**真实模型试做**结果（独立会话、独立沙箱、独立判分），与题包自身的 `solution/reference`（52/52 PASS）、`task/starter`（2/52 FAIL）、ALT（52/52 PASS）、S1–S9、变异套件互不替代、互不修改。
- 所有数字来自真实运行产物；未对结果做任何美化或删改。

## 5. 判分过程说明与如实披露

- **F10 失败的成因**：模型按沙箱内 `task/docs/MARKET_SPEC.md` 快照实现行情列表（直接对原始值格式化），而作者在沙箱快照**之后**才在最终 `MARKET_SPEC.md` §5 补充了「四个数值先经 `r3` 舍入再按 §6 格式化（与 legend 同口径）」的澄清句；F10 因此出现两处半分差异（`BLE.pct -0.30% vs -0.31%`、`JGA.last 22.72 vs 22.73`）。沙箱、模型产物与判分均未回改；该差异恰好说明真实模型试做能暴露规格表述歧义（已在最终题包中澄清）。
- **判分器冷启动竞态（已修复）**：第一次评估运行在页面刚加载后立刻执行 Q 组，模型实现冷启动首次加载稍慢，`window.__scope` 尚未就绪，导致 Q01–Q20 误报 `window.__scope is missing`（当时得 31/52）。诊断为判分器等待不足后，在 `verifier/run_verifier.py` 增加 `wait_ready()`（等待 `window.__scope` 出现，最多 4 s；无 `<script>` 的 starter 立即返回），并重跑全部基线与判别/变异套件；修复后官方判分为 **51/52**（仅 F10）。本文件与 `trial/trial.json` 以修复后的最终官方判分为准，`audit/ANTI_CHEAT.md` 同时记录了该发现。
- **未使用外部 LLM 判分/代写**：试做期间仅模型自身在沙箱内读写 `workspace/` 与 `selftest/`；官方 verifier 在模型 idle 后独立运行。

