# 第一次做季报

先用模拟数据跑一页，再决定哪些组件值得安装。已有公司评论表，或想记下一个关于金价、天气的假设，可直接看[多表导入与研究看板](docs/VOLUME_RADAR.md)。

## 打开工作台

- **Mac 源码版**　下载并完整解压 [main ZIP](https://github.com/4v01/consumer-intelligence-studio/archive/refs/heads/main.zip)，安装 [Python 3.12](https://www.python.org/downloads/macos/)，双击根目录的 `Start-Studio.command`。首次联网准备基础依赖需要一点时间。浏览器自动打开后保留启动窗口，用完按 Control+C。
- **桌面测试版**　在 [Desktop builds](https://github.com/4v01/consumer-intelligence-studio/actions/workflows/desktop.yml) 选成功的运行记录，登录 GitHub 后到 Artifacts 下载对应系统的压缩包。Mac 解压后打开 DMG，把 Studio 拖到应用程序。Windows 解压两层，在 Studio 文件夹内运行 Studio.exe，保留旁边的依赖目录。测试构件有保留期限，未做正式签名、公证或公司设备兼容认证。系统拦截时改用源码版或联系 IT，不要关闭系统防护。
- **Windows 源码版**　在解压后的 engine 目录中用 PowerShell 运行以下命令。需要 Python 3.12。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[report]"
.\.venv\Scripts\consumer-studio.exe --open
```

## 先用一页验证

1. 首页点 **体验模拟季报**。自动导入仓库内的 tracker-demo.jsonl，打开「图表与报告 → 季度追踪」。重复点击会使用同一组样本。
2. 看 2026 Q2 的 86 篇主帖。上年同期 58 篇，增长约 48.3%。这个数只来自模拟样本，不代表实际品牌表现。
3. 点 **单图 PPTX**，在 PowerPoint 里试着改标题和图表数据。准备多页报告时点 **加入 Deck → 组装报告**，保存后重开核对页序。
4. 打开 **Excel 报告**，先查字段与记录数。用七表工作簿时，按总览、核对、逐行复核的顺序看差异。[逐列复核示范](docs/EXCEL.md)

## 换成自己的项目

| 今天手里有什么 | 从哪里开始 | 首先核对 |
|---|---|---|
| 公司系统导出的 CSV、Excel 或 JSONL | 新建研究 / 导入 | 平台、作品 ID、正文或标题、日期。追加同一项目时沿用项目名 |
| 一篇争议帖和不同日期采的评论 | [评论研究](docs/COMMENT_STUDY.md) | 评论 ID、父评论 ID、发布时间、采集时间。区分新评论和老评论点赞变化 |
| 一项新品活动 | [活动研究](docs/CAMPAIGN.md) | 事件日期、对照期、平台和营销来源构成。时间相近不足以推断活动效果 |
| 想补查新闻和品牌公告 | 环境与连接 → [SearXNG](docs/SEARXNG.md) | 摘要要回到原文确认，不算消费者反馈 |
| 想让 GPT 帮忙 | 复核包或 Excel 选列 | 先确认允许外传，删除身份、内部字段和不必要的原文 |

**普通导入和制表不需要社媒账号、API 密钥或本地大模型。** 环境面板里的可选项可以留空。Mac 源码版用 Studio-Tools.command 按需安装，登录采集选 1，UMAP 选 2，Rust 加速选 3，句向量选 4。桌面包的依赖与源码虚拟环境相互独立。

## 离开之前

在数据仓库下载备份，保存到受控位置。原文、人工改判和报告草稿都可能含敏感信息。刷新后看不到项目时，先确认本机用户和数据目录，避免重复导入。默认目录为主目录下的 `.consumer-studio`。启动诊断见 [HOME](docs/HOME.md)，桌面启动异常可查看个人目录的 Studio-startup.log。不要直接公开日志。

## 第一次验收最值得回答的三个问题

- 你上一次做周报，时间主要花在找资料、核对口径还是改 PPT？
- 打开一张结论页，你需要回到哪一层证据才敢发给同事？
- 公司允许哪些字段放进个人电脑或外部 AI？哪些步骤必须留在公司系统？

用一份已获准的脱敏导出和一页目标报告试做，记录卡住的步骤。以上问题仍待实际使用者确认。
