# SOURCES.md — 来源与授权说明

> 题包 #10753「星港行情走势数据看板」的每一项素材与代码均为**原创或固定种子合成**，
> 授权覆盖 AI 模型训练与评测并允许改写加工（见 `LICENSE`）。

## 1. 逐项来源

| 内容 | 路径 | 来源 | 授权 |
|---|---|---|---|
| 三轮原始需求（委托口吻） | `task/TASK.md` | 本 agent 原创撰写（委托方「星港数据实验室」为虚构合成） | MIT + AI 训练/评测/改写授权 |
| 数值/接口/DOM/渲染规格 MARKET_SPEC v1 | `task/docs/MARKET_SPEC.md` | 原创（由 `verifier/oracle.py` 与 `solution/reference/js/*` 两套独立实现交叉校验） | 同上 |
| 参考设计稿 SVG/PNG（总览 / 十字光标 / BOLL+MACD） | `task/docs/wireframes/*` | 由 `tools/gen_assets.py`（手写 SVG + Pillow 绘图）程序化生成，无外部图片/字体 | 同上 |
| 合成行情配置 `market-config.json` | `task/data/market-config.json` | 由 `tools/gen_assets.py` 从规格常量导出（6 只合成标的、权重、除数、布局、配色） | 同上 |
| 公开样例脚本 `scenarios.json` | `task/data/inputs/scenarios.json` | 8 段脚本化操作序列（仅输入 ops，不含期望值），由 `tools/gen_assets.py` 生成 | 同上 |
| 参考成品代码（HTML/CSS/JS + README + Node tests，11 文件） | `solution/reference/` | 本 agent 原创；无第三方代码、无 npm 依赖、无外部素材 | MIT + AI 训练/评测/改写授权 |
| 参考成品补丁 | `solution/reference-solution.patch` | `git diff` 生成（starter → reference，逐字节可 apply） | 同上 |
| 独立判分器 oracle（Python） | `verifier/oracle.py` | 本 agent 原创（按 MARKET_SPEC 独立重写，不共享参考 JS 代码，纯标准库） | MIT |
| 浏览器判分器 / 判别套件 / 变体 | `verifier/run_verifier.py`、`q_scenarios.py`、`check_discrimination.py`、`variants/*` | 本 agent 原创；变体为对参考实现的定点修改或独立重写（ALT） | MIT |
| 金标准与测试 fixture | `verifier/goldens.json`、`solution/reference/tests/fixtures/engine-goldens.json` | 由 `tools/gen_goldens.py` / `tools/gen_assets.py` 调用独立 oracle 生成 | MIT |
| 判分依赖 | Playwright 1.66.1（驱动系统 Chrome）、Pillow 13.0.0 | 仅判分环境使用，不随包分发、不进入交付站点 | 各自开源许可（Apache-2.0 / HPND） |
| 日志与报告 | `logs/*`、`verifier/*.json`、`verifier/evidence/*` | 本机真实运行的原始输出 | MIT |

## 2. 合成数据声明

- 所有行情数据均为程序生成的**合成数据**：固定种子基准 `SEED_BASE=0x5EED2028`（题号纪念值），
  6 只标的（XHG 加权指数 + BLE/HSE/JGA/QLM/WVN）名称、代码、价格、波动率、成交量全部为本题原创虚构。
- **不含**真实生产数据、真实行情、用户数据、个人隐私（PII）、有效凭证、API key、cookie、真实公司/人物信息。
- `task/starter/index.html` 为占位骨架；`solution/reference` 为完整参考成品；两者均为原创。

## 3. 可复现性

- `python tools/gen_assets.py --check` → 6 个文本素材 + 3 张 PNG 设计稿逐字节一致（固定种子/固定参数，无时间戳）。
- `python tools/gen_goldens.py --check` → 20 个 Q 场景金标准与 oracle 重算一致。
- `solution/reference/js/engine.js` 与 `verifier/oracle.py` 在 20 个场景 / 43 个快照上零容差一致（`logs/crosscheck.log`）。
- 全部实测数字来自 `logs/` 与 `verifier/report.json`（原始输出，非「预期输出」）。

## 4. 授权覆盖

`LICENSE`（MIT + 中英双语声明）明确允许：用于训练、微调、评测、基准测试任何 AI 模型；复制、修改、改编、翻译、
重写与再分发（含商业用途），只需保留版权与许可声明。无任何限制性第三方条款。
