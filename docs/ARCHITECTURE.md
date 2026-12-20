# 工程审查 · 1.22.0

对照起点为 0efbf2b。已验证源码、wheel 启动、临时数据库和桌面打包自检。未用私人登录会话验收平台权限，也未在公司电脑验证策略。业务流程回归见[工作流审查](WORKFLOW_AUDIT.md)。

## 运行边界

| 入口 | 负责什么 | 仍应注意 |
|---|---|---|
| [app/workspace.py](../engine/src/consumer_intelligence/app/workspace.py) | 路由与请求校验，绑定回环地址，默认 8766 冲突时换端口。GET /health 只读 SQLite 并探测可选包和搜索配置 | 端口变化会改变浏览器本地存储范围。数据库和已保存的草稿仍随数据目录保留。健康检查不代表浏览器可启动、模型已下载或外网可用 |
| [app/web](../engine/src/consumer_intelligence/app/web) | 原生 JS、CSS 和 HTML。首页逻辑与样式分离，环境面板独立模块，预警和媒体按需载入，季度图表分离 | 旧页面仍有内联事件、共享变量与同步加载的交付库。下一步先把图表选择、草稿状态和导出参数划开，再迁移编辑器 |
| [guided.py](../engine/src/consumer_intelligence/app/guided.py) 与 [monitor.py](../engine/src/consumer_intelligence/monitor.py) | 登录窗口按操作创建线程。后台扫描线程默认等待，仅上次启用或用户触发时扫描。退出设置停止事件 | 不同时运行多个指向同一数据目录的工作台。进程关闭时不会继续定时采集 |
| [searxng.py](../engine/src/consumer_intelligence/searxng.py) 与 [app/discover.py](../engine/src/consumer_intelligence/app/discover.py) | HTTP 查询和选中写入分离。事务内匹配项目、平台和作品 ID，沿用原有链接解析、任务键及文件导入模型 | 普通网页仅按规范 URL 判断重复。摘要不替换原帖。实际引擎可用性随实例变化 |
| feeds、warehouse、research、lens | SQLite 记录项目、批次、版本、快照和复核。研究图谱按输入指纹复用，SQL 快查只读 | 搜索重复不产生新批次。常规复采仍保留有意义的变化。首次打开大项目仍可能计算复核统计 |
| workbook、excel_review、delivery、ppt-graphics | Python 计算工作簿和复核列。浏览器组装 PPTX，单批次快速报告也有 Python 路径 | 图表可编辑程度取决于类型。组装报告保留入选时的数据，源数据更新后需要重选图表 |
| [desktop.py](../engine/src/consumer_intelligence/app/desktop.py) | pywebview 内嵌同一本机服务。PyInstaller 按目录构建。桌面自检使用临时目录，检查健康、前端资源、扩展下载与模拟季报导入 | 自动检查不涵盖 WebView 中的实际下载、授权扫码、Gatekeeper、Office 字体和版式。当前不提供签名安装器 |

## 兼容性与语言取舍

- 运行入口、登录控制、扩展构建、快速交付和页面迁入 app，examples 保留兼容入口。配置与既有数据库格式不变。其余公共 Python 模块保留导入路径，暂缓整体移动，避免历史脚本与测试同步失效。
- 源码版直接读取仓库资源。wheel 由 [setup.py](../engine/setup.py) 复制运行需要的扩展、库、OCR 和精选示例，[pyproject.toml](../engine/pyproject.toml) 声明页面资源和 consumer-studio 入口。请从完整仓库构建 wheel，单独复制 engine 目录会缺少 samples 与 docs。
- Python 继续用于数据库编排、统计与 Excel，JS 负责浏览器交互和 PPTX。ahocorasick-rs 在首次文本初筛时加载，缺少时回退 Python。尚无性能数据支持用 Rust 重写网络调度或数据库层。
- 网络行情改为手动刷新。用户已开启的后台任务、手动搜索、登录、模型 API 与主动打开的外链仍可能访问网络。本机 HTTP 服务不提供多人权限管理。

## 复验

按[贡献指南](../CONTRIBUTING.md)安装测试依赖。在 engine 内运行以下命令。

```sh
python -m pytest -q
python examples/check_connections.py
python examples/check_workspace.py
python examples/check_tracker.py
python examples/check_lens.py
python -m pip wheel --no-deps . -w build/wheels
```

桌面版在 [Actions](https://github.com/4v01/consumer-intelligence-studio/actions/workflows/desktop.yml) 手动触发。构建文件会过期。正式发行前还需在目标机试用、核对随附许可、签名和公证。
