# milestones/checkpoints — 可执行检查点

每个 `checkpoint_m*.py` 都会真实调用 `verifier/run_verifier.py`（独立判分器）作用于目标工作区，
只保留本里程碑相关的检查 ID，逐项断言通过/失败。默认目标：M0 用 `task/starter`，M1–M5 用 `solution/reference`。

```bash
$py -X utf8 milestones/checkpoints/checkpoint_m0.py   # 基线：starter 仅 V02/S02 通过 + gen_assets/goldens/crosscheck 复现
$py -X utf8 milestones/checkpoints/checkpoint_m1.py   # Q01–Q11（数据/聚合/指标/基础状态机）11/11
$py -X utf8 milestones/checkpoints/checkpoint_m2.py   # Q12–Q20（切标的/周期/视口/缩放/光标/覆盖层/封顶）9/9
$py -X utf8 milestones/checkpoints/checkpoint_m3.py   # V01–V12（渲染/布局/DOM/对比度/像素）12/12
$py -X utf8 milestones/checkpoints/checkpoint_m4.py   # F01–F14（真实交互/持久化/实时/图例/统计）14/14
$py -X utf8 milestones/checkpoints/checkpoint_m5.py   # S01–S06 + 全量 52/52 PASS
```

- 可选参数：`--target <工作区>`（评审自己的解）、`--out <json>`（保存子集报告）。
- 实测日志：`logs/milestones.log`（本包 6 个检查点全部 `OK` 的原始输出，真实耗时见日志）。
