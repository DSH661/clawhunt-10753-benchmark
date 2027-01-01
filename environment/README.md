# environment/ — Harbor 环境说明

- `Dockerfile`：构建 agent 工作镜像（`python:3.12-slim` + 系统 Chromium/中文字体 + Playwright 1.66.1 + Pillow 13.0.0），
  把 `task/starter/` 复制到 `/workspace`，并附带 `task/TASK.md`、`task/docs/`、`task/data/`（不包含参考解与判分器）。
- 本机（造题机）**没有 Docker**：本目录 Dockerfile 与 `solution/solve.sh`、`tests/test.sh` 未在容器里执行，只做静态校验
  （`bash -n`）；全部实测证据来自原生 Windows 11 + Python 3.12.10 + Playwright 1.66.1 + Chrome 159（见 `task/docs/repro.md`、`logs/`）。
- 判分：`tests/test.sh` 默认对 `/workspace` 运行 `verifier/run_verifier.py`（`CHROME_PATH` 默认 `/usr/bin/chromium`，可用环境变量覆盖）。
