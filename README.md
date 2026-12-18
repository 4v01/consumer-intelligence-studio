<div align="center">

# ◈ Consumer Intelligence Studio

**从一条评论，到一页有依据的报告。**

本地消费者研究工作台　·　Studio 1.16　 /　Chrome 试采扩展 1.9

[启动指南](docs/HOME.md)　 ·　[下载示例 PPTX](delivery/Studio-Insights.pptx?raw=true)　 ·　[图表手册](docs/ATELIER.md)　 ·　[下载试采包](delivery/Studio-Field-Test.zip?raw=true)

</div>

[![Studio 首页 · 模拟项目](delivery/Studio-Home.png)](docs/HOME.md)

[从研究问题生成报告](docs/ASSEMBLY.md)　 ·　[八页模拟季报](delivery/Studio-Briefing.pptx?raw=true)　 ·　[查看瀑布图组装](delivery/Studio-Bridge.png)　 ·　[评论深度设置](delivery/Studio-Depth.png)

[五平台定点复采与报告组装](docs/ASSEMBLY.md)　 ·　[查看组装界面](delivery/Studio-Assembly.png)　 ·　[六页增长诊断示例](delivery/Studio-Growth.pptx?raw=true)

[评论研究与 Crawler 试验](docs/COMMENT_STUDY.md)　 ·　[五页评论报告](delivery/Studio-Comments.pptx?raw=true)　 ·　[模拟数据](delivery/Studio-Comment-Demo.zip?raw=true)

[评论风向、项目体检与工具搜索](docs/PULSE.md)　 ·　[复采对比快照](delivery/Studio-Pulse.png)　 ·　[图表工具箱](delivery/Studio-Tools.png)

[季度追踪与复采指南](docs/TRACKER.md)　 ·　[六页模拟季报](delivery/Studio-Quarterly.pptx?raw=true)　 ·　[任务质量快照](delivery/Studio-Tasks.png)

[![季度追踪 · 珠宝模拟数据](delivery/Studio-Tracker.png)](docs/TRACKER.md)

[平台覆盖与能力盘点](docs/COVERAGE.md) · [来源中心](delivery/Studio-Sources.png) · [移动端](delivery/Studio-Mobile.png) · [品牌问卷与图表](delivery/Studio-Atelier.png)

## 第一次使用

在 Mac 上下载并解压[完整项目](https://github.com/4v01/consumer-intelligence-studio/archive/refs/heads/main.zip)，双击 **Start-Studio.command**。首次启动需要 Python 3.10 或更高版本及网络连接，推荐 Python 3.12。工作台会自动准备依赖。

打开 **采集**，选择平台，在专用窗口登录。也可直接试用模拟数据。[查看图解和常见问题](docs/LOGIN.md)

[![官网登录采集](delivery/Studio-Guided.png)](docs/LOGIN.md)

## 从问题出发

| 想知道什么 | 工作台入口 | 可以带走的结果 |
|---|---|---|
| 谁在评论里第一次提到了品牌？ | [关联探索](docs/DISCOVERY.md) | 主帖、评论、回复与账号路径 |
| 官宣后讨论真的变多了吗？ | [活动研究](docs/CAMPAIGN.md) | 同星期基线、对照词、三种筛选口径 |
| 负面增加，还是发帖量增加？ | [预警与来源](docs/ATELIER.md) | 分母检查、每日负面率、累计净情感 |
| 有知名度，为什么不考虑？ | [品牌问卷](docs/brand-demo.csv) | 品牌漏斗、形象联想、人群差异 |
| 投放能否回本？ | [投放试算](delivery/Studio-MKT.png) | 增量利润瀑布、敏感性热力图、回本周期 |
| 判断是否过于自信？ | [星愿预测局](delivery/Studio-Game.png) | 五轮练习与独立的正式预测记录 |

| 事件复盘 | 概率练习 |
|:---:|:---:|
| [![事件研究](delivery/Studio-Campaign.png)](docs/CAMPAIGN.md) | [![星愿预测局](delivery/Studio-Game.png)](docs/ATELIER.md) |

## 数据与边界

- [授权试采](docs/FIELD_TEST.md) 支持小红书场景扩展与可见评论。平台限制、折叠和缺采会改变覆盖。抖音支持范围见 [采集说明](docs/COLLECT.md)。
- [后台接入](docs/CAMPAIGN.md) 支持本地目录和已授权 HTTPS 数据源。问卷、工作台图表与媒体 OCR 可在本机处理。行情和主动启用的外部模型需要联网。
- [人工复核](docs/WINNIE_GPT.md) 保留判断依据。项目数据默认在本机 ~/.consumer-studio 中。分享前检查正文、项目名、演讲者备注与公司授权范围。
- [示例报告](delivery/Studio-Insights.pptx) 使用模拟问卷、模拟活动和试算参数。新图表以高清图片嵌入，标题、说明和备注可编辑。

<details>
<summary><strong>案例交付、历史版本与开发验证</strong></summary>

## 1.4 案例交付版

Winnie 可以用 Studio 把消费者原帖整理成一份可追溯的分析报告。从平台或日期下钻到原文，在模型意见不一致时复核标签，然后用同一批帖子生成 CSV 和可编辑的 PowerPoint。

**先看案例**　下载仓库 ZIP 并完整解压，双击 [Studio 看板](delivery/TU_Dashboard_Studio.html)。默认打开 iPhone 16 案例的 1,000 帖。若要换原始 Excel 或 CSV、调用本机 Python 或升级项目，请看 [Winnie 使用手册](USER.md)。

## 当前版本的目录

| 位置 | 内容 |
|---|---|
| [delivery](delivery) | 当前案例的四个成品。Studio HTML 与原生图表 PPTX 用 TU 复验口径。Quick Delivery HTML 与 PPTX 用原始 TI 口径。 |
| [engine/case](engine/case) | 同一案例的重建输入。source 是原始 Excel，labels 和 coding 是历史标签与问题编码，review 和 repeats 是双通道复核材料，review_model 是候选及评估，report 是报告母版、图表及校验清单。 |
| [engine/src](engine/src/consumer_intelligence)、[engine/config](engine/config) | Python 工具包、分类体系、提示词、字段映射与标注配置。 |
| [engine/examples](engine/examples) | 构建、训练、命令行示例和本地服务。Studio 的 HTML、CSS 与 JS 在 web/studio。 |
| [engine/tests](engine/tests)、[docs](docs) | 回归测试、模型评估协议和界面设计参考。 |

每条原帖都有 ID 与文本指纹。历史 TU、局部 Skill 结果和本地模型候选按指纹接入 Studio。人工审核者保存并应用标签后，筛选、平台统计与报告副本使用更新后的口径。换产品时可直接走 Quick Delivery；完整 TU 流程还要准备新产品自己的标签、任务和评估划分。

## 查找历史版本

| Git 标签 | 可以还原的内容 |
|---|---|
| [v1.2.0](https://github.com/4v01/consumer-intelligence-studio/tree/v1.2.0) | 用户最初上传的 Release 1.2，351 个文件 |
| [v1.3.0-classic](https://github.com/4v01/consumer-intelligence-studio/tree/v1.3.0-classic) | 1.3 经典交付包，321 个文件 |
| [v1.3.0-studio](https://github.com/4v01/consumer-intelligence-studio/tree/v1.3.0-studio) | 上一次完整 Studio 交付，333 个文件 |
| [v1.4.0](https://github.com/4v01/consumer-intelligence-studio/tree/v1.4.0) | 本次整理后的发布快照。后续开发在 main。 |

在 GitHub 的分支选择器切到 **Tags** 可浏览某个版本。若要在本机同时打开旧版和当前版，可在仓库根目录执行以下命令。

```bash
git fetch --tags
git worktree add --detach ../consumer-intelligence-1.3 v1.3.0-studio
```

## 1.4 的改动

- 主线移除了历次交付的重复看板、演示稿、测试截图和阶段说明。案例输入按用途迁移，图表素材只维护一套。兼容性看板和浏览器测试产物在运行时生成于 engine/build，Git 忽略该目录。
- Studio 的「探索与导出 → 渠道」为平台负面率加入 95% Wilson 区间，CSV 与 Python 回算均包含上下界。每个平台使用当前范围内的帖子数作分母，切换 TI/TU 或应用复核后同步更新。区间假设帖子独立，转载和采集偏差会限制解释。
- 文本聚类从固定 K=6 改为在有效的 K=2 至 8 中比较轮廓系数。字符 TF-IDF 经最多 32 维 LSA 降维、向量归一化，再运行 KMeans。所有候选使用同一批评分记录，最多 2,000 帖。报告图表和通用 CLI 共享算法；CLI 导出逐帖簇号，无有效特征的帖子标为空。
- 原有五类情感候选、Skill 队列和人工复核流程继续使用原评估划分。历史弱标签留出集有 194 帖，两个候选的 Macro-F1 为 0.418 和 0.392。详细口径见[训练说明](docs/TRAINING.md)。

## 本地运行

以下命令从仓库根目录开始。在 Python 3.10 或以上的虚拟环境中执行。本次验证使用 Python 3.12。

```bash
cd engine
python -m pip install -e ".[test,report,browser]"
python -m playwright install chromium
python -X utf8 examples/serve_release.py --port 8765
```

浏览器访问 `http://127.0.0.1:8765`。只查看随包 HTML 时直接双击即可。以下构建和检查命令均在 engine 目录运行。

```bash
python -m pytest -q tests
python -X utf8 examples/build_release.py
python -X utf8 examples/check_studio.py
python -X utf8 examples/check_release.py
python -X utf8 examples/check_sentiment_basis.py
python -X utf8 examples/check_review_flow.py
```

普通构建校验并复用随包图表和母版。更改图表算法后，用 `python -X utf8 examples/build_release.py --refit-charts` 重新拟合。若母版输入改变，重绘预览需要 LibreOffice、Poppler 和可显示中文的字体。

## 核验指标

| 核验对象 | 本次案例结果 |
|---|---|
| 输入、标签、问题 | 1,000 帖，TI 负面 540 帖，历史 TU 负面 132 帖。155 条问题帖对应 168 个帖与主题组合。 |
| 渠道统计 | 平台分母合计 1,000，浏览器导出的区间覆盖各自观测比例。单帖全负面时 Wilson 区间约为 20.65% 至 100%，体现小样本不确定性。 |
| 文本聚类 | 1,000 帖参与拟合和评分。K=8 的轮廓系数为 0.183，K=6 为 0.151。可在图表目录的 cluster 条目查看每个 K 的分数。该指标衡量本批语料的簇内紧密度与簇间分离度。用同一文件运行通用 CLI 得到相同的 K 和分数；另检出 20 组近重复文本，NMF 导出 6 个探索主题。 |
| Python 与浏览器 | 62 项 Python 测试。Studio 验收覆盖筛选、人工改标、Python 回算、渠道 CSV、两种 PPTX，以及 320、390、768 像素宽度的六个视图。 |
| 报告 | 完整重拟合生成 22 个图表条目。默认 TU 原生报告含 4 个可编辑图表和 2 个图片图表。按条件锁定的报告副本会重新计算帖子数和负面率。 |

研究仓库试用版支持多批次导入、模型复核导出及备份恢复，见 [Winnie 的操作指南](docs/WAREHOUSE.md)。

SOINLOVE 研究工具：[基本面研究备忘录](docs/SOINLOVE_RESEARCH.md) · [Winnie 的 GPT 复验卡](docs/WINNIE_GPT.md) · [模拟 CSV](docs/soinlove_demo.csv)

</details>
