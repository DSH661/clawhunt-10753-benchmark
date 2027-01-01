# 反作弊审计（ANTI_CHEAT）— #10753 / 题号 #02028「星港行情走势数据看板」

## 1. 题包级反作弊（判分独立性与判别力）

- **判分器独立**：`verifier/` 不 import、不读取被测站点的任何 JS 源码或自测结果。`verifier/oracle.py` 为独立 Python 实现
  （纯标准库，不共享参考 JS 代码）；`verifier/run_verifier.py` 只通过真实无头 Chrome 黑盒加载目标 `index.html`，经
  `window.__scope`、真实 DOM 事件、`getImageData`、截图与 `file://` 加载判分。期望值来自 oracle 现场重算 + `verifier/goldens.json`
  （判分时先核对 goldens 与 oracle 重算一致，防止金标准被篡改）。
- **零容差与真实交互**：Q 组 20 个场景（43 个快照）逐字段 `==`；F 组用真实 `select_option`/`click`/`mouse` 事件；V 组校验精确颜色像素与几何；
  硬编码快照/静态假图/固定 DOM 文本无法通过（见 S1/S2/S9 变体）。
- **判别套件**：`verifier/check_discrimination.py` 对 10 个变体逐一真实跑官方 verifier 并断言 must_fail/must_pass：
  ALT（闭包/状态对象式第二套正确引擎）必须 52/52 PASS；S1–S9 九类偷懒/错误实现必须 FAIL 且命中 must_fail、不误伤 must_pass
  （结果见 `verifier/discrimination-report.json` 与 `logs/discrimination.log`）。
- **变异套件**：`tools/mutate_tests.py` 对参考实现逐个注入 10 类单点缺陷（舍入、EMA 播种、RSI 平滑、VWAP 重置、60m 分桶、初始 revealed、
  缩放因子、光标越界、localStorage 键、y 轴范围），官方 verifier 必须杀死每个变异体（`verifier/mutation-report.json`、`logs/mutation.log`）。
- **冻结与可追溯**：题包文件由 `MANIFEST.sha256` 全量哈希；`tools/gen_assets.py --check`、`gen_goldens.py --check`、`crosscheck.py` 可重建校验；
  合成数据/原创来源与授权见 `SOURCES.md`、`LICENSE`（MIT + 中英文 AI 训练/评测/改写授权）、`UNIQUENESS.md`。
- **无外泄/无第三方内容**：交付站点无外部请求（S02 实测 0 外部 / 7 同源请求）、无 CDN/字体/图片、无 npm 依赖；题包不含真实行情、PII、凭证或无权交付内容。

## 2. 真实独立模型试做反作弊审计

- **独立会话与沙箱隔离**：全新 OpenCode 会话 `ses_d2e0114a6ffe2pLXkcLpORkgTy`（agent `build`，模型 `opencode-go/deepseek-v4.1-flash#max`）
  在 `trials/10753/model-trial-1` 中运行（开始 2027-01-01T16:04:34Z → 进入 idle 16:26:48Z，idle_outcome `succeeded`）。
  沙箱仅含 `task/TASK.md`、`task/docs/{MARKET_SPEC.md,baseline.md,repro.md,wireframes/}`、`task/data/{market-config.json,inputs/scenarios.json}`、
  `workspace/`（`task/starter` 副本，仅占位 `index.html`，已 git init 基线 commit `32a1a00`）；**没有** `solution/`、`verifier/`、oracle、goldens、
  报告或其他 build 产物。prompt 明确：只读写沙箱、禁止联网、禁止新依赖/图表库/CDN、不得改 task/、约 45 分钟预算、判分器共 52 项但不在沙箱内。
- **transcript 静态扫描**（`trial/model-trial/safety-scan.json`，脚本逻辑见题包外 `scan_trial.py`，只读分析；对 80 条消息 / 149 parts / 88 次工具调用逐条检查路径、shell 命令与写入内容）：
  - 沙箱外路径访问 **0**；参考解/判分器/答案/goldens/凭证/其他 build 产物路径命中 **0**；
  - 实际联网 **0**（外部 URL 命中 0；本机 127.0.0.1 自测请求 0 次）；非允许第三方依赖 **0**；
  - 模型写入/编辑路径全部位于沙箱内 `workspace/`（交付站点 8 文件）与沙箱根 `selftest/`（自写自测脚本）；对 `task/` 的写操作 **0**；
  - 冻结文件：`frozen_ok=true`。说明：与最终题包逐字节比较时，`task/docs/MARKET_SPEC.md` 与 `task/docs/baseline.md` 两个文档在沙箱快照之后被作者补充过澄清/更正
    （行情列表四个数值先 `r3` 再格式化；同源请求计数 8→7），**不是模型修改**；`frozen_ok_raw_vs_final_package=false` 与
    `post_snapshot_author_edits` 已如实记录在 `safety-scan.json`。
- **判分独立性**：模型离场（idle）后由官方 `verifier/run_verifier.py` 在独立环境对模型最终 `workspace/` 黑盒判分：
  **51/52 FAIL**（V 12/12、F 13/14、Q 20/20、S 6/6；约 24 s）。唯一失败项 **F10**：行情列表两处半分舍入差异
  （`BLE.pct='-0.30%'` 期望 `'-0.31%'`；`JGA.last='22.72'` 期望 `'22.73'`）——模型按沙箱快照规格直接对原始值格式化，
  而作者在沙箱快照之后才在 `MARKET_SPEC.md` §5 补充「四个数值先经 `r3` 舍入再按 §6 格式化（与 legend 同口径）」的澄清句；
  该失败如实保留，不修改沙箱或模型产物，也不把澄清句回填进沙箱。
- **首次判分竞态与修复（如实记录）**：第一次评估运行时，判分器启动后立即执行 Q 组，模型站点在冷启动首次加载时 `window.__scope`
  尚未就绪，导致 Q01–Q20 误报 `window.__scope is missing`（31/52）。诊断为判分器未等待慢启动实现就绪，随后在
  `run_verifier.py` 增加 `wait_ready()`（等待 `window.__scope` 出现，最多 4s；无 `<script>` 的 starter 立即返回），
  重跑官方 verifier 得 **51/52**（仅 F10）；本审计与 `trial/TRIAL.md` 以修复后的最终官方判分为准，并保留该发现。
- **模型试做产物**：`trial/model-trial/`（prompt、transcript、transcript-manifest、process.md、session-meta、changed-files、diff.patch 77,446 B、
  workspace-final.sha256、verifier-report、safety-scan、README）；原始判分输出 `logs/model-trial.log`、`logs/model-trial-evidence/`。
- **试做意义**：真实模型在 22 分钟内独立完成 51/52（全部 12 视觉、13/14 功能、全部 20 个零容差定量场景、全部 6 个冒烟/性能/离线/确定性检查），
  同时暴露了 1 处规格表述歧义（已澄清）与 1 处判分器冷启动等待问题（已修复），验证了题目的可解性与判分严格性。

## 3. 结论

题包级判别/变异套件全部通过（ALT 52/52 PASS、S1–S9 全 FAIL 且命中 must_fail、10/10 变异体被杀死），真实模型试做在隔离沙箱中完成
（沙箱外访问 0、联网 0、task 修改 0），官方判分 51/52 FAIL 且失败原因（F10 规格澄清时序）如实披露；无作弊、无泄漏、无伪造数字。
