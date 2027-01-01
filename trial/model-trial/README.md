# trial/model-trial — 真实独立模型试做证据（#10753）

- session: `ses_d2e0114a6ffe2pLXkcLpORkgTy` | model `opencode-go/deepseek-v4.1-flash#max` | agent `build` | `2027-01-01T16:04:34.268Z` → `2027-01-01T16:26:48.062Z`（idle_outcome=succeeded）
- 官方判分：**51/52 FAIL**（25.9s）；失败：F10
- 改动：8 文件（新增 7 / 修改 1 / 删除 0）；diff.patch 77,446 字节
- 扫描：outside=0 forbidden=0 network=0 frozen_ok=True

| 文件 | 说明 |
|---|---|
| `prompt.txt` | 交给独立会话的完整任务 prompt（只读沙箱、禁止联网/新依赖、约 45 分钟预算） |
| `transcript.json` / `transcript-manifest.json` | 完整原始会话 transcript（OpenCode 会话数据库只读导出）与 sha256 |
| `process.md` | 人类可读的过程记录（消息/工具调用摘要） |
| `session-meta.json` | 会话元数据（模型、时间、token、消息/part/工具计数、idle_outcome） |
| `changed-files.json` | 相对 task/starter 的新增/修改/删除文件清单 |
| `diff.patch` | 模型最终 workspace 相对起始骨架的统一 diff（77,446 字节） |
| `workspace-final.sha256` | 模型最终 workspace 每个文件的 sha256（8 文件） |
| `verifier-report.json` | 模型离场后官方 verifier 的完整 52 项判分报告 |
| `safety-scan.json` | transcript 反作弊/安全静态扫描结果（路径、联网、依赖、冻结文件、外部 URL） |

复现判分（在题包根目录）：`python verifier/run_verifier.py --target <模型最终 workspace 副本> --out report.json`。

