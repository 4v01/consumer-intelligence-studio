# 工作台入口与维护脚本

在 engine 目录中执行下面的命令。依赖安装见[维护说明](../../CONTRIBUTING.md)。

| 用途 | 入口 | 范围 |
| --- | --- | --- |
| 日常研究 | `python examples/workspace.py` | 本机工作台、项目数据库、复核和组装导出 |
| 单文件分析 | `python examples/build_quick_delivery.py --help` | 离线 HTML 与可选 PPTX |
| 交互分析 | `python examples/serve_release.py --source 文件.csv` | 仅本机运行的 Python 分析接口 |
| 库代码 | [consumer_intelligence](../src/consumer_intelligence/) | 业务逻辑。页面内部的 HTTP 路由可能随 UI 演进 |
| 页面与扩展 | [web](../src/consumer_intelligence/app/web/) · [collector](collector/) | UI、离线模板、浏览器扩展。由工作台加载 |
| 开发验收 | `check_*.py`、`check_*.cjs` | 模拟输入、浏览器回归或截图。部分需要 Chromium |
| 打包 | `build_kit.py`、`build_acceptance.py` | 生成本地 delivery 文件。验收页需要先生成截图与报告 |

[样本](../../samples/)可导入工作台。[演示成品](https://github.com/4v01/consumer-intelligence-studio/tree/demo/outputs)单独发布。离线 OCR 的依赖和许可位于 `engine/third_party/ocr.zip`。开发时可用 `examples/ocr` 下锁定的 npm 依赖重新生成扩展。
