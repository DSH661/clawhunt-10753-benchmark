# THIRD-PARTY.md — 第三方内容清单

**交付题包（`task/`、`solution/reference/`、`verifier/`、`tools/`、`rubric.*`、文档）不包含任何第三方代码、素材、字体或数据。**

| 类别 | 是否使用 | 说明 |
|---|---|---|
| 图表库 / 前端框架（ECharts、Chart.js、D3、React、Vue 等） | 否 | 纯原生 HTML/CSS/JS + Canvas 2D，零依赖、零构建步骤 |
| npm 包 / 构建工具 | 否 | 无 `package.json`、无 `node_modules`、无打包器 |
| 外部字体 | 否 | 使用系统字体栈（Segoe UI / Microsoft YaHei / PingFang SC / sans-serif） |
| 图片 / 图标 / 素材文件 | 否 | 所有图形由 Canvas 2D 与 CSS 绘制；favicon 为空 data URL；设计稿由 Pillow/SVG 程序化生成 |
| 外部 CDN / 网络请求 | 否 | 页面仅加载同源静态文件（判分 S02 验证：外部请求 0，共 7 个同源请求） |
| 第三方数据 / 真实行情数据 | 否 | 全部为固定种子合成数据（虚构的星港市场 XHG 与 5 只成分股） |
| 开源许可证文本 | MIT | 本项目自身采用 MIT + AI 训练/评测/改写授权（见 `LICENSE`） |

## 判分环境依赖（不随包分发、不进入交付站点）

| 组件 | 版本（本机实测） | 用途 | 许可 |
|---|---|---|---|
| Python | 3.12.10 | 判分器 / 工具脚本 | PSF License |
| Playwright（Python） | 1.66.1 | 无头驱动系统 Chrome 做黑盒/像素检查 | Apache-2.0 |
| Pillow | 13.0.0 | 截图统计、设计稿 PNG 生成 | MIT-CMU (HPND) |
| Node.js | v22.23.2 | 参考成品 `tests/market.test.js` 与 `tools/crosscheck.py` | MIT |
| Google Chrome | 159.0.8154.113（系统已安装，Windows 11） | 判分用真实浏览器 | 专有（仅本机判分使用，不随包分发） |
| git | 2.55.0.windows.3 | `reference-solution.patch` 校验 | GPL-2.0（仅工具） |

结论：题包交付物可匿名取回、离线运行、无第三方授权负担。
