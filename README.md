<div align="center">

[![Consumer Intelligence Studio · 从一条评论，追溯到可审计的 Excel 与可编辑的 PPTX](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5c67681f38fce3d072cebf6a7cca35be32b62911/docs/assets/social.png)](USER.md)

[![CI](https://github.com/4v01/consumer-intelligence-studio/actions/workflows/public.yml/badge.svg)](https://github.com/4v01/consumer-intelligence-studio/actions/workflows/public.yml)
[![Version](https://img.shields.io/badge/Studio-1.23.1-295863)](engine/pyproject.toml)
![Python](https://img.shields.io/badge/Python-3.10%2B-46637A)
![Local First](https://img.shields.io/badge/Local--First-176C59)

**[第一次使用](USER.md)　 ·　 [桌面测试版](https://github.com/4v01/consumer-intelligence-studio/actions/workflows/desktop.yml)　 ·　 [示例报告 PDF](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5c67681f38fce3d072cebf6a7cca35be32b62911/delivery/Studio-Lens-ML.pdf)　 ·　 [文档地图](docs/README.md)**

</div>

## 从一条评论开始

> “质量真好，才戴了三天就掉钻了。”

这条评论里的「真好」是反话。用 Studio 做社媒研究，可以把「三天就掉钻了」标为负面证据，保留原判断和修正理由。写季报时，还能回到同一批次，检查哪些评论被计入、哪些仍有争议。

| 想先做什么 | 从这里开始 | 完成后核对 |
| --- | --- | --- |
| 跟着做第一份报告 | [图解教学包 ZIP](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5c67681f38fce3d072cebf6a7cca35be32b62911/tutorial/Studio-Lessons.zip) · [在线读](docs/FIRST_DAY.md) | 5 条合成评论，2 条负面，[一页参考 PPT](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5c67681f38fce3d072cebf6a7cca35be32b62911/tutorial/Practice-Report.pptx) |
| 判断一句反话 | [情感复核图解](docs/SENTIMENT.md) · [查看界面](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5c67681f38fce3d072cebf6a7cca35be32b62911/tutorial/sentiment.png) | 本机精判、GPT / Gemini 或自己判断，保留人工记录 |
| 复现一次季度追踪 | [模拟季报教程](docs/TRACKER.md) · [查看工作流](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5c67681f38fce3d072cebf6a7cca35be32b62911/docs/assets/workflow.gif) | 2026 Q2 主帖 86 篇，上年同期 58 篇，同比增长 48.3% |

## 打开工作台

**桌面测试版**　从 [GitHub Actions](https://github.com/4v01/consumer-intelligence-studio/actions/workflows/desktop.yml) 选择最近一次成功构建，登录后在页面底部的 Artifacts 下载对应系统的文件。Mac 选 `Studio-macos-15`，Windows 选 `Studio-windows-latest`。测试包有保留期限，尚未正式签名发行。教学包只含教程和练习。

**Mac 源码版**　安装 [Python 3.12](https://www.python.org/downloads/macos/)，[下载源码](https://github.com/4v01/consumer-intelligence-studio/archive/refs/heads/main.zip)并完整解压，双击 `Start-Studio.command`。首次安装依赖需要联网。

看到[湖景首页](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5c67681f38fce3d072cebf6a7cca35be32b62911/docs/assets/hero.png)后，点 **体验模拟季报**，即可载入 [344 条合成主帖](samples/tracker-demo.jsonl)。无需登录社媒或填写 API 密钥。试着改写图表标题，点「单图 PPTX」导出。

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
| [local](docs/SENTIMENT.md) | 用人工标注样本训练与校准初筛模型 |
| sheets | Rust Excel 读取器，支持 XLS，桌面构建已包含 |
| lake | 可选 DuckDB 月分区实验，限 Python 接口 |
| browser | 登录采集需要 Playwright 与 Chrome 或 Chromium |
| projection | 本地 UMAP 文本投影 |
| fast | 可选 Rust 词典匹配，未安装时使用 Python |
| embedding | 句向量组件，模型需另备 |
| [SearXNG](docs/SEARXNG.md) | 自备支持 JSON 的实例，在「环境与连接」配置，默认关闭 |

</details>

## 看看交付物

下图和下载文件均使用合成示例数据。点击图片查看大图。

| **PowerPoint　·　声量与互动** | **Excel　·　逐行复核** |
| :---: | :---: |
| [![主帖柱形与互动折线组合图](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5c67681f38fce3d072cebf6a7cca35be32b62911/delivery/Studio-Combo.png)](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5c67681f38fce3d072cebf6a7cca35be32b62911/delivery/Studio-Combo.png) | [![工作台中的七表联动审计预览](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5c67681f38fce3d072cebf6a7cca35be32b62911/delivery/Studio-Excel-Audit.png)](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5c67681f38fce3d072cebf6a7cca35be32b62911/delivery/Studio-Excel-Audit.png) |
| [六页模拟季报](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5c67681f38fce3d072cebf6a7cca35be32b62911/delivery/Studio-Quarterly.pptx) · [可编辑图表](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5c67681f38fce3d072cebf6a7cca35be32b62911/delivery/Studio-Editable.pptx) | [七表审计工作簿](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5c67681f38fce3d072cebf6a7cca35be32b62911/delivery/Studio-Excel-Demo.xlsx) · [市场规模测算](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5c67681f38fce3d072cebf6a7cca35be32b62911/delivery/Studio-Plan.xlsx) |

常规图表可在 PowerPoint 编辑数据。复杂图形根据类型导出为形状或图片。Excel 把判断规则拆成单列，方便核对原值、修正值和理由。

<details>
<summary>更多样例　·　研究图谱、气泡图、剪影词云与组装界面</summary>

- [16 页研究图谱 PPTX](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5c67681f38fce3d072cebf6a7cca35be32b62911/delivery/Studio-Lens-ML.pptx) · [方法与论文](docs/LENS.md)
- [散点与气泡图数据版](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5c67681f38fce3d072cebf6a7cca35be32b62911/delivery/Studio-Coordinates.pptx) · [产品剪影词云预览](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5c67681f38fce3d072cebf6a7cca35be32b62911/delivery/Studio-Shape.png) · [营销图表 PPTX](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5c67681f38fce3d072cebf6a7cca35be32b62911/delivery/Studio-Editable-MKT.pptx)
- [亮色首页](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5c67681f38fce3d072cebf6a7cca35be32b62911/docs/assets/light.png) · [报告组装](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5c67681f38fce3d072cebf6a7cca35be32b62911/docs/assets/assembly.png) · [工作簿选列](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/5c67681f38fce3d072cebf6a7cca35be32b62911/docs/assets/workbook.png) · [全部演示资产](https://github.com/4v01/consumer-intelligence-studio/tree/demo/outputs)

</details>

## 数据从哪里来

```mermaid
flowchart LR
  A[文件导入或授权采集] --> B[归一化与去重]
  B --> C[(本机 SQLite)]
  C --> D[情感与人工复核]
  D --> E[研究分析]
  E --> F[Excel]
  E --> G[PPTX]
```

- **季度大表**　[多 Sheet 入库与抽样](docs/VOLUME_RADAR.md)支持先汇总再取样。情感向导每批最多 5,000 条。百万行压测使用合成数据。
- **评论变化**　[对比不同时点的评论快照](docs/COMMENT_STUDY.md)，区分新增讨论和旧评论升温。可见样本受登录、排序和折叠影响，平台详情与评论采集依赖独立服务和授权。
- **研究线索**　[SearXNG](docs/SEARXNG.md) 默认关闭。搜索摘要不能代表全网声量。行情、天气和预测市场单独保存，只作为研究假设的线索。

## 使用边界与项目状态

Studio 是单人本地工作台。外部模型、搜索、行情和授权采集可能联网。使用前确认数据权限，外传前检查正文里的个人信息。请勿在公开 Issue 附上真实评论库、登录凭据或内部报告。

当前重点是实机试用与授权采集验证。主分支保留运行代码和必要资源，[演示输出](https://github.com/4v01/consumer-intelligence-studio/tree/demo/outputs)与[历史版本](https://github.com/4v01/consumer-intelligence-studio/tree/legacy/ti-tu)分开维护。**公开可见不代表授予统一开源许可。** 第三方代码、媒体及服务遵循各自条款。

---

<div align="center">

[文档地图](docs/README.md)　·　[安全与隐私](SECURITY.md)　·　[贡献指南](CONTRIBUTING.md)　·　[致谢与第三方许可](ACKNOWLEDGMENTS.md)

<sub><em>un autre projet pour Winnie</em></sub>

</div>
