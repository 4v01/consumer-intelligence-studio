<div align="center">

# Consumer Intelligence Studio

从一条评论追溯到可审计的 Excel 与可编辑的 PPTX，给社媒研究者的本地工作台。

[![CI](https://github.com/4v01/consumer-intelligence-studio/actions/workflows/public.yml/badge.svg)](https://github.com/4v01/consumer-intelligence-studio/actions/workflows/public.yml)
[![Version](https://img.shields.io/badge/Studio-1.23.1-295863)](engine/pyproject.toml)
![Python](https://img.shields.io/badge/Python-3.10%2B-46637A)
![Local First](https://img.shields.io/badge/Local--First-176C59)

[第一次使用](USER.md)　·　[情感复核图解](docs/SENTIMENT.md)　·　[图解教学包与练习](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/e394c92ba4b29d39d561307ca484c07ab29925f9/tutorial/Studio-Lessons.zip)　·　[下载源码](https://github.com/4v01/consumer-intelligence-studio/archive/refs/heads/main.zip)　·　[桌面测试构建](https://github.com/4v01/consumer-intelligence-studio/actions/workflows/desktop.yml)　·　[模拟报告 PDF](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/d04ffc109df6857d9194f9d82af330bb72e4f60f/delivery/Studio-Lens-ML.pdf)

![湖畔首页，含模拟季报入口和本机连接状态](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/d04ffc109df6857d9194f9d82af330bb72e4f60f/docs/assets/hero.png)

[亮色模式](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/d04ffc109df6857d9194f9d82af330bb72e4f60f/docs/assets/light.png)　·　[研究流程动图](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/d04ffc109df6857d9194f9d82af330bb72e4f60f/docs/assets/workflow.gif)　·　[全部演示资产](https://github.com/4v01/consumer-intelligence-studio/tree/demo/outputs)

</div>

## 为什么用它

- **保留原始证据**　复采同一篇帖子时记录版本和评论快照。可以回看当时可见的高赞评论，区分新增讨论和旧评论升温。
- **检查结论是否站得住**　对照平台结构、情感覆盖与营销来源。人工修正保留原结果、理由和复核版本。
- **让交付物继续可用**　把图表、结论和来源放进项目草稿。常规图表可在 PowerPoint 编辑数据，复杂图形可逐项调整或保留原图。Excel 可逐列追溯规则。

## 效果预览

以下使用合成示例数据。点击图片查看对应工作流。

| 研究与复核 | 报告与交付 |
|:---:|:---:|
| [![季度追踪](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/d04ffc109df6857d9194f9d82af330bb72e4f60f/docs/assets/lesson.png)](docs/TRACKER.md) | [![可编辑报告组装](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/d04ffc109df6857d9194f9d82af330bb72e4f60f/docs/assets/assembly.png)](docs/ASSEMBLY.md) |
| [16 页研究图谱 PPTX](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/d04ffc109df6857d9194f9d82af330bb72e4f60f/delivery/Studio-Lens-ML.pptx) · [方法与论文](docs/LENS.md) | [可编辑分析页 PPTX](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/d04ffc109df6857d9194f9d82af330bb72e4f60f/delivery/Studio-Editable.pptx) · [散点和气泡图数据版](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/d04ffc109df6857d9194f9d82af330bb72e4f60f/delivery/Studio-Coordinates.pptx) |
| [![七表复核](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/d04ffc109df6857d9194f9d82af330bb72e4f60f/delivery/Studio-Excel-Audit.png)](docs/EXCEL.md) | [![产品剪影词云](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/d04ffc109df6857d9194f9d82af330bb72e4f60f/delivery/Studio-Shape.png)](docs/MARKETING.md) |
| [七表联动审计 Excel](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/d04ffc109df6857d9194f9d82af330bb72e4f60f/delivery/Studio-Excel-Demo.xlsx) · [选列界面](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/d04ffc109df6857d9194f9d82af330bb72e4f60f/docs/assets/workbook.png) | [剪影与营销图表 PPTX](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/d04ffc109df6857d9194f9d82af330bb72e4f60f/delivery/Studio-Editable-MKT.pptx) · [市场规模测算](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/d04ffc109df6857d9194f9d82af330bb72e4f60f/delivery/Studio-Plan.xlsx) |

## 季度数据与研究假设

[合并工作表](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5ab5241880fffc2c95f9950c23f9b89e8a1d79c6/docs/assets/volume.png)　→　[按月汇总与抽样](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5ab5241880fffc2c95f9950c23f9b89e8a1d79c6/docs/assets/summary.png)　→　[关联研究卡片](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5ab5241880fffc2c95f9950c23f9b89e8a1d79c6/docs/assets/radar.png)

[操作指南与合成数据压测](docs/VOLUME_RADAR.md)覆盖了百万行入库和汇总。复核和报告使用单独抽取的小样本。外部行情、天气和预测市场仅用于提出假设。

## 快速开始

1. **打开工作台**　Mac 安装 [Python 3.12](https://www.python.org/downloads/macos/)，完整解压源码，双击 `Start-Studio.command`。首次准备基础依赖需要联网。[Windows 和桌面测试版说明](USER.md)
2. **体验模拟季报**　点首页同名按钮，自动导入 [tracker-demo.jsonl](samples/tracker-demo.jsonl) 的 344 条合成主帖。无需登录、接入爬虫或提供 API 密钥。
3. **核对后导出**　2026 Q2 主帖 86 篇，上年同期 58 篇，同比增长 48.3%。点「单图 PPTX」，或加入 Deck 后打开「组装报告」。[试做一次增量复采](docs/TRACKER.md)

<details>
<summary>命令行安装与可选组件</summary>

在 Python 虚拟环境执行以下命令。安装后可以从任意目录启动。使用 `--port 0` 可自动选端口。

```bash
python -m pip install "./engine[report]"
consumer-studio --open
```

Mac 源码版可双击 `Studio-Tools.command`。其他环境按需选择对应的安装扩展。

| 组件 | 用途 |
| --- | --- |
| sheets | Rust Excel 读取器，支持 XLS，桌面构建已包含 |
| lake | 可选 DuckDB 月分区实验，限 Python 接口 |
| browser | 登录采集需要 Playwright 与 Chrome 或 Chromium |
| projection | 本地 UMAP 文本投影 |
| fast | 可选 Rust 词典匹配，未安装时使用 Python |
| embedding | 句向量组件，模型需另备 |
| [SearXNG](docs/SEARXNG.md) | 自备支持 JSON 的实例，在「环境与连接」配置，默认关闭 |

</details>

## 架构与数据流

```mermaid
flowchart LR
  M[行情 / 天气 / 预测市场] --> B[独立快照与假设看板]
  S -->|转研究卡片| B
  S[SearXNG 预览] -->|选择作品| C[平台采集]
  S -->|选择网页摘要| L[独立线索项目]
  C --> N[归一化与去重]
  I[文件与数据库导入] --> N
  L --> N
  N --> W[(本机 SQLite)]
  W --> R[人工复核与研究工具箱]
  R --> E[审计 Excel]
  R --> P[可编辑 PPTX]
```

[采集与导入](docs/COLLECT.md) · [评论研究](docs/COMMENT_STUDY.md) · [活动研究](docs/CAMPAIGN.md) · [营销工具](docs/MARKETING.md) · [数据仓库](docs/WAREHOUSE.md) · [工程审查](docs/ARCHITECTURE.md) · [演示素材](docs/SHOWCASE.md)

## 路线图与边界

下一步优先验证真实授权下的字段覆盖和增量采集，补足跨平台桌面交互验收，并逐步拆分图表编辑器。当前桌面构件来自 GitHub Actions，有保留期限，尚未正式签名发行。

- 这是单人本机工具。行情按点击刷新。搜索、外部模型和授权采集可能联网，使用前确认数据权限。搜索摘要不能替代原文或代表全网声量。
- 五平台详情与评论适配依赖独立的 Crawler 服务和相应授权。不同平台的可见范围受登录、排序与折叠影响。
- 主分支放运行代码和必要资源，演示输出放在独立分支。[历史实现](https://github.com/4v01/consumer-intelligence-studio/tree/legacy/ti-tu)与旧提交不作为当前示例分发。
- **公开可见不代表授予统一开源许可。** 示例使用合成数据，第三方代码、媒体及服务分别遵循其原有条款。

[安全与隐私](SECURITY.md) · [贡献指南](CONTRIBUTING.md) · [致谢与第三方许可](ACKNOWLEDGMENTS.md)
