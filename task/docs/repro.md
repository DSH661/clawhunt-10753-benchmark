# repro.md — 复现指南（#10753「星港行情走势数据看板」）

所有命令在题包根目录执行（PowerShell 或 bash 均可；以下用 `$py` 代表 Python 3.12）。

## 0. 环境

- Windows 11 原生（无 Docker/make 依赖）；Python 3.12.10 + Playwright 1.66.1 + Pillow 13.0.0；Node v22.23.2；系统 Chrome 159。
- `$py = "python"`（本机实测为 Python 3.12.10 + Playwright 1.66.1 + Pillow 13.0.0；任何装有 playwright/pillow 的 Python 3.12 均可）。
- Chrome 不在默认路径时设置环境变量 `CHROME_PATH`。
- 本包不含数据库/服务；判分器自带临时 `127.0.0.1` 静态服务器，不占用固定端口。

## 1. 题包自检与重建

```bash
$py -X utf8 tools/gen_assets.py --check      # 6 个文本素材 + 3 张 PNG 设计稿一致 -> OK
$py -X utf8 tools/gen_goldens.py --check     # 20 个 Q 场景金标准与 oracle 重算一致 -> OK
$py -X utf8 tools/crosscheck.py              # JS 引擎 ↔ Python oracle 43 快照 0 diff -> OK
$py -X utf8 tools/check_package.py --no-write  # 4/4 parts present + manifest: ok
```

重新生成（通常不需要）：

```bash
$py -X utf8 tools/gen_assets.py
$py -X utf8 tools/gen_goldens.py
$py -X utf8 tools/make_manifest.py
```

## 2. 参考成品自测（Node，无需浏览器）

```bash
cd solution/reference
node --test tests/market.test.js             # 15 pass / 0 fail
cd ../..
```

## 3. 官方判分（真实无头 Chrome + 独立 Python oracle）

```bash
# 参考成品：必须 52/52 PASS
$py -X utf8 verifier/run_verifier.py --target solution/reference --out verifier/report.json

# 空提交骨架：必须 2/52 FAIL（仅 V02、S02 通过）
$py -X utf8 verifier/run_verifier.py --target task/starter --out verifier/starter-report.json --evidence <临时目录>

# 判别套件（ALT 必须 52/52 PASS；S1–S9 必须 FAIL 且命中 must_fail）
$py -X utf8 verifier/check_discrimination.py

# 变异套件（对参考解逐个注入缺陷，verifier 必须杀死每个变异体）
$py -X utf8 tools/mutate_tests.py
```

- `run_verifier.py --only V01,F02,Q01 --quiet` 可只跑子集（里程碑检查点脚本即用此模式）。
- 默认把 4 张截图写入 `verifier/evidence/`（`v01-overview-1440.png`、`v06-crosshair-1440.png`、`v09-macd-boll-1440.png`、`s03-replay-1440.png`）。
- 退出码：0 = 全部 PASS；1 = 存在 FAIL；2 = 环境/启动错误。

## 4. 浏览器手动验收

```bash
cd solution/reference
$py -m http.server 8080
# 打开 http://127.0.0.1:8080/ ：切换标的/周期/覆盖层，移动鼠标看十字光标，拖动平移，点「开始实时」观察流式推进；
# 也可直接双击 index.html（file://）验证离线运行。
```

控制台可执行 `window.__scope.snapshot()` 查看 `ms-snapshot-v1` 快照；公开样例脚本见 `task/data/inputs/scenarios.json`。

## 5. 里程碑检查点

```bash
$py -X utf8 milestones/checkpoints/checkpoint_m0.py   # 基线：starter 仅 V02/S02 通过
$py -X utf8 milestones/checkpoints/checkpoint_m1.py   # M1 数据/指标（Q01-Q11）
...
$py -X utf8 milestones/checkpoints/checkpoint_m5.py   # M5 全量 52/52
```

完整实测输出见 `logs/milestones.log`；每次检查点都是真实调用官方 verifier 的子集运行（约 8–15 秒/次）。

## 6. 如实披露

- 造题机没有 Docker/make：`environment/Dockerfile`、`tests/test.sh`、`solution/solve.sh` 未在容器中执行，
  仅做静态检查（`bash -n` 在 Git Bash 可用时执行）；全部实测在原生 Windows 11 完成。
- `verifier/run_verifier.py` 通过 `playwright.sync_api` 启动系统 Chrome（`headless=True`，`--no-sandbox --hide-scrollbars`），
  不联网、不下载浏览器内核。
