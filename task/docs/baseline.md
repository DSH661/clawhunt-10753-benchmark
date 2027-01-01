# baseline.md — 基线、环境与实测数字（#10753「星港行情走势数据看板」）

## 1. 造题/判分环境（原生 Windows 11，无 Docker/make 依赖）

| 组件 | 版本 / 路径 | 用途 |
|---|---|---|
| 操作系统 | Windows 11（本机原生，非容器） | 全部实测在此完成 |
| Python | 3.12.10（`venv312`，`-X utf8`） | oracle / verifier / 工具脚本 |
| Playwright | 1.66.1（Python 同步 API） | 驱动系统 Chrome 无头黑盒 |
| Chrome | 159.0.8154.113（`C:\Program Files\Google\Chrome\Application\chrome.exe`，可用 `CHROME_PATH` 覆盖） | 真实渲染/截图/getImageData |
| Pillow | 13.0.0 | 截图统计（亮度标准差 / 量化颜色数）与设计稿 PNG 生成 |
| Node | v22.23.2（内置 `node --test`） | 参考成品 15 项自测 + JS↔Python 交叉校验 |
| git | 2.55.0.windows.3 | reference-solution.patch 校验 |

- 实测版本速查：Python 3.12.10、Node v22.23.2、Playwright 1.66.1、Pillow 13.0.0、Chrome 159.0.8154.113；本轮复跑参考成品 52/52 PASS（约 25 s）、起始骨架 2/52 FAIL（约 38 s）。
- 本题为纯静态站点：**不需要 Docker、make、数据库**；`environment/Dockerfile`、`solution/solve.sh`、`tests/test.sh`
  仅按 Harbor 规范提供并做静态语法检查（`bash -n` 在 Git Bash/WSL 可用时执行），未在容器中运行，如实披露。
- 判分入口不依赖任何第三方 Python 包以外的库（标准库 + playwright + pillow）。

## 2. 基线（空提交 `task/starter/index.html`）

- 起始骨架只有标题与一段占位说明（0 个 canvas / 0 个交互控件 / 无 `window.__scope`）。
- 预期且实测：**2/52 FAIL** —— 仅 V02（1440×900 无横向溢出）与 S02（零外部请求）通过；
  `verifier/starter-report.json` 记录全部 52 项逐条结果。

## 3. 参考解基线（`solution/reference/`）

| 项目 | 实测值（见 `logs/` 与 `verifier/*.json`） |
|---|---|
| 静态站点文件 | `index.html` + `css/style.css` + `js/{data,indicators,engine,chart,app}.js` + `README.md` + `tests/market.test.js` + `tests/fixtures/engine-goldens.json` |
| 外部请求 | 0（同源请求 7 个：index.html、css/style.css、5 个 js） |
| Node 自测 | `node --test tests/market.test.js` → 15 pass / 0 fail（约 0.2 s） |
| JS↔Python 交叉校验 | 20 场景 / 23 capture + 20 final = 43 快照，0 diff |
| 官方 verifier（真实无头 Chrome） | **52/52 PASS**（V 12/12、F 14/14、Q 20/20、S 6/6），真实耗时见 `verifier/report.json` `elapsed_seconds` 与 `logs/verifier-reference.log` |
| 起始骨架 verifier | 2/52 FAIL（V02、S02） |
| 判别套件 | ALT 52/52 PASS；S1–S9 全部 FAIL 且命中 must_fail（`verifier/discrimination-report.json`） |
| 变异套件 | 全部变异体被杀死（`verifier/mutation-report.json`、`logs/mutation.log`） |
| 默认快照 | `seed=20260228, symbol=XHG, timeframe=1, revealedBars=300, tickIndex=18000, barCount=300, viewport={240,299}` |
| 合成数据不变量 | `DIVISOR=2.10155`；`r3(XHG[0])=999.747`；`r3(BLE[0..2])=88.308, 88.299, 88.352`；午休跳空 91 分钟 |

> 具体耗时/通过数以最终一次实跑写入 `logs/` 与 `verifier/report.json` 为准；本文件在最终实跑后核对。

## 4. 性能预算

- 参考实现 60 步流式回放（每步 `advance(1)` + 重绘 + `setCrosshair`）实测远低于 S03 预算 3000ms；
- 页面无第三方库，首屏 7 个同源请求，单页 DOM 节点约 100（无第三方资源）。
