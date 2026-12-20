# Consumer Intelligence Studio

![Consumer Intelligence Studio](docs/studio.svg)

**在本机完成社媒研究，从一条评论追溯到可复核的 Excel 和可编辑的 PowerPoint。**

[![Public checks](https://github.com/4v01/consumer-intelligence-studio/actions/workflows/public.yml/badge.svg)](https://github.com/4v01/consumer-intelligence-studio/actions/workflows/public.yml)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-403257)
![Studio 1.21.1](https://img.shields.io/badge/Studio-1.21.1-913E60)

[下载当前版本 ZIP](https://github.com/4v01/consumer-intelligence-studio/archive/refs/heads/main.zip)　·　[开始使用](docs/HOME.md)　·　[浏览八页模拟报告](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/a386c5f11bbfe3a954d71f246ff40485231f1f13/delivery/Studio-Briefing.pdf)　·　[下载可编辑 PPTX](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/a386c5f11bbfe3a954d71f246ff40485231f1f13/delivery/Studio-Briefing.pptx?raw=true)

## 选择需要的内容

| 目的 | 入口 | 包含内容 |
| --- | --- | --- |
| 开始研究 | [main](https://github.com/4v01/consumer-intelligence-studio/tree/main) · [启动说明](docs/HOME.md) | 本地工作台、离线依赖、当前分析与报告工具 |
| 练习导入 | [samples](samples/) | 七组模拟输入，按任务附操作指南 |
| 查看成品 | [demo/outputs](https://github.com/4v01/consumer-intelligence-studio/tree/demo/outputs) · [下载演示包](https://github.com/4v01/consumer-intelligence-studio/archive/refs/heads/demo/outputs.zip) | 报告、工作簿、截图和离线验收页 |
| 复查历史实现 | [legacy/ti-tu](https://github.com/4v01/consumer-intelligence-studio/tree/legacy/ti-tu) | TI/TU 案例脚本、v3 组装器和回归测试，私有输入不随附 |

开发者可查看[代码与验收入口](engine/examples/README.md)。首次拉取只需当前版本时，可以使用以下命令。

```bash
git clone --depth 1 --single-branch --branch main https://github.com/4v01/consumer-intelligence-studio.git
```

## 演示精选

[30 页可编辑分析图表](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/feb2aba4e8bcb1fe524eb501a8be0b05882bc37e/delivery/Studio-Editable.pptx)　·　[散点与气泡图数据版](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/feb2aba4e8bcb1fe524eb501a8be0b05882bc37e/delivery/Studio-Coordinates.pptx)　·　[可编辑词云与测算矩阵](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/feb2aba4e8bcb1fe524eb501a8be0b05882bc37e/delivery/Studio-Editable-MKT.pptx)

在「图表与报告」里点「单图 PPTX」即可下载当前图表。组装多页时，可以按页保留原图。[查看各类图表的编辑方式](docs/ASSEMBLY.md)

[七表联动测算](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/a386c5f11bbfe3a954d71f246ff40485231f1f13/delivery/Studio-Plan.xlsx?raw=true)　·　[六页演示 PPT](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/a386c5f11bbfe3a954d71f246ff40485231f1f13/delivery/Studio-Plan.pptx?raw=true)　·　[产品剪影词云](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/a386c5f11bbfe3a954d71f246ff40485231f1f13/delivery/Studio-Shape.png)

[MKT 工具与计算口径](docs/MARKETING.md)　·　[下载 Sizing 工作簿](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/a386c5f11bbfe3a954d71f246ff40485231f1f13/delivery/Studio-Sizing.xlsx?raw=true)　·　[词云与规模测算 PPT](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/a386c5f11bbfe3a954d71f246ff40485231f1f13/delivery/Studio-MKT.pptx?raw=true)

[逐行修正样例](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/a386c5f11bbfe3a954d71f246ff40485231f1f13/delivery/Studio-Excel-Review.xlsx?raw=true)　·　[分类树](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/a386c5f11bbfe3a954d71f246ff40485231f1f13/delivery/Studio-Review-Tree.png)　·　[公式追踪](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/a386c5f11bbfe3a954d71f246ff40485231f1f13/delivery/Studio-Review-Trace.png)

[Excel 组装与复核](docs/EXCEL.md)　·　[下载七表联动样例](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/a386c5f11bbfe3a954d71f246ff40485231f1f13/delivery/Studio-Excel-Demo.xlsx?raw=true)　·　[查看规则冲突截图](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/a386c5f11bbfe3a954d71f246ff40485231f1f13/delivery/Studio-Excel-Audit.png)

## 先试一个研究问题

> 本季声量增长由哪些平台驱动？

用[合成样本](samples/tracker-demo.jsonl)跑一次季报。两个平台的去重主帖从 58 篇增加到 86 篇，其中小红书增加 15 篇，抖音增加 13 篇。这个拆分可以解释样本增量，不能推断销售变化或活动效果。

| 从问题到证据 | 从证据到汇报 |
|:---:|:---:|
| [![项目组装器](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/a386c5f11bbfe3a954d71f246ff40485231f1f13/delivery/Studio-Briefing.png)](docs/ASSEMBLY.md) | [![原生柱线组合图](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/a386c5f11bbfe3a954d71f246ff40485231f1f13/delivery/Studio-Combo.png)](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/a386c5f11bbfe3a954d71f246ff40485231f1f13/delivery/Studio-Briefing.pdf) |
| 检查缺图、引用和待补指标 | 在 PowerPoint 中编辑图表数据 |

1. **启动**　下载 ZIP 后完整解压。Mac 安装 [Python 3.12](https://www.python.org/downloads/macos/) 后双击 `Start-Studio.command`，首次运行需要联网安装依赖。其他系统见[启动指南](docs/HOME.md)。
2. **导入**　打开「后台采集」，把 `samples/tracker-demo.jsonl` 复制到页面显示的收件箱，点「立即扫描」和「刷新任务与项目」。无需平台账号或模型密钥。
3. **组装**　选择导入的项目，在「图表与报告 → 组装报告」输入上面的问题，选择配色，点「自动编排」。展开「跨页核对」检查依据，补齐行动建议后保存或导出。

## 研究工具箱

[研究图谱与论文依据](docs/LENS.md) · [16 页可编辑模拟报告](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/c02dc6b3a697bf03057aa763d25176f6657830b0/delivery/Studio-Lens-ML.pptx) · [PDF 预览](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/c02dc6b3a697bf03057aa763d25176f6657830b0/delivery/Studio-Lens-ML.pdf)

| 要回答的问题 | 工具和方法 | 示例 |
|---|---|---|
| 高赞观点变了吗？ | [排名迁移、首见队列与事件窗口](docs/COMMENT_STUDY.md) | [模拟评论报告](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/a386c5f11bbfe3a954d71f246ff40485231f1f13/delivery/Studio-Comments.pptx?raw=true) |
| 营销内容影响多大？ | [来源复核与多口径比较](docs/HOME.md) | [复核界面](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/a386c5f11bbfe3a954d71f246ff40485231f1f13/delivery/Studio-Source-Review.png) |
| 促销前后的变化有多异常？ | [活动研究、星期基线与对照词](docs/CAMPAIGN.md) | [事件研究](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/a386c5f11bbfe3a954d71f246ff40485231f1f13/delivery/Studio-Campaign.png) |
| 品牌在哪一步流失用户？ | [问卷、人群、预警与营销试算](docs/ATELIER.md) | [模拟问卷](samples/brand-demo.csv) |
| 哪些数据能用于季度对比？ | [季度追踪与任务质量](docs/TRACKER.md) | [季度图表](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/a386c5f11bbfe3a954d71f246ff40485231f1f13/delivery/Studio-Tracker.png) |
| 如何保留公司导出的扩展字段？ | [导入、映射与关联探索](docs/DISCOVERY.md) | [字段示例](samples/partner-demo.jsonl) |

[数据仓库](docs/WAREHOUSE.md)　·　[评论历史回填](docs/ASSEMBLY.md)　·　[珠宝研究备忘录](docs/SOINLOVE_RESEARCH.md)　·　[GPT 复核提示词](docs/CSV_REVIEW.md)

## 采集与数据边界

- [浏览器引导登录](docs/LOGIN.md)和[扩展试采](docs/FIELD_TEST.md)的能力按平台不同。可见内容受登录、排序、折叠与页面结构影响。
- [后台适配](docs/ASSEMBLY.md)支持小红书、抖音、微博、B 站和快手。外部 Crawler 需独立部署和授权。已验证模拟响应和本机路由，真实账号召回率、稳定性及历史覆盖率仍待验证。
- 项目资料默认保存在本机。外部模型和联网服务按所选配置传输数据。请只处理有权使用的数据，分享前检查备注和内嵌工作簿。
- 当前版本使用合成演示数据。历史提交曾包含单独案例，勿转发旧版材料。品牌配色为独立试拟方案。公开可读不代表已授予统一开源许可。

[安全与隐私](SECURITY.md)　·　[参与维护](CONTRIBUTING.md)　·　[第三方许可与致谢](ACKNOWLEDGMENTS.md)
