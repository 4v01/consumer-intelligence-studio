# Consumer Intelligence 1.3 Studio

供 Winnie 使用和维护的消费者声量分析工作台。项目把社媒原帖整理为可追溯的数据快照，让分析师能从平台声量、情感和问题主题下钻到原文，复核模型分歧，再把同一范围的结果导出到 CSV 或 PowerPoint。

**打开案例**　完整解压 ZIP，双击 [Studio 看板](engine/outputs_tu13/TU_Dashboard_Studio.html)。首次使用可跟随 [Winnie 用户与升级手册](USER.md) 完成一次从筛选到出报告的练习。本包附有原始 Excel、历史标注、局部 Skill 结果、候选预测、模板、图表资产、可编辑源码及测试。

## 选择入口

| 想完成的任务 | 入口 | 可得到什么 |
|---|---|---|
| 查看随包 iPhone 16 案例、人工复核、组装报告 | Studio HTML，直接用浏览器打开 | 六个工作视图、原帖与透视导出、离线图片版 PPTX |
| 在同一界面调用 Python 或生成可编辑图表 | 在 engine 目录运行本页的本地服务命令 | 本机重算、带原生 Office 图表的 PPTX |
| 换一份 Excel/CSV，先看基础统计 | Quick Delivery 命令，见 USER.md | 基于新文件 TI 的 HTML 和可选 PPTX |
| 维护界面、比较算法或接入新增 Skill 结果 | Studio 源码、训练与导入脚本，见 USER.md | 能重建、可验证、可回退的项目副本 |

## 数据如何进入报告

| 阶段 | 输入与处理 | 在报告中怎样解释 |
|---|---|---|
| TI 原始层 | 从发布时间、平台、标题或正文、原始情感读入帖子。保留原始行 ID，并为标题和正文计算指纹 | `sentiment_c` 表示原始标签，支持负面 −1、中性 0、正面 1 |
| TU 分析层 | 按 ID 与指纹核对历史复验、问题编码、属性观察与传播家族，生成有身份标识的快照 | TU 另有混合 2 和不明确 9。同一帖子可以对应多个问题主题 |
| 本地候选与 Skill | 字符 TF-IDF、SVD、FastText 与分类器给出候选；已有 Skill 盲任务按 prompt、任务指纹与原文证据校验后进入队列 | 界面分别显示历史 TU、原模型、调优候选及已有 Skill 判断，并标明训练内预测和缺失结果 |
| 人工判断 | 复核人保存标签、理由和证据，显式应用到当前分析。未改帖子沿用历史 TU | 仅已应用的记录进入当前 TU 统计；原始 TI 可随时对照 |
| 分析与交付 | 平台内负面占比、交叉透视、关联强度、主题和原帖共用范围。报告副本锁定快照、口径、筛选和复核记录 | 后续继续筛选不会改变已经保存的报告副本；可从布局 JSON 恢复 |

本包的完整 TU 流程使用 2024-09-22 至 09-24 的 1,000 帖案例。新来源可直接走 Quick Delivery。要把新产品升级为完整 TU 案例，还需为该产品建立标注、分类体系、原文与模型任务映射、评估划分和报告资产。

## 从 Release 1.2 到本包的改动

| 部位 | 具体变化 |
|---|---|
| 数据探索与统计 | 修复导入按钮在页面重绘时误触发的问题。增加按平台计算的负面分母、帖子数和偏差校正 Cramér’s V。筛选只含单一平台或情感时显示无法估计。 |
| 情感复核 | 增加模型分歧队列、原文取证、草稿备份与合并，以及显式应用。Python 请求、CSV 和报告布局能够传递或核对本次复核结果。 |
| 模型与 Skill | 加入分组交叉验证、留出集及逐类指标。保留原 hybrid 主候选，同时展示调优候选。外部 Skill envelope 可经校验追加，重建时可复用。 |
| 报告 | 筛选副本和原生 PPTX 按锁定范围计算 KPI、图表和可见传播家族。零帖范围输出空状态。 |
| Studio 界面 | 桌面分组导航与手机菜单；日期柱、情感图例和排名直接下钻；筛选确认后生效；复核草稿与当前分析版本分区显示；建报告前预览锁定范围。 |
| 此次完整交接 | 将 Studio 拆为可编辑的页面、样式、分析、复核及报告源码。新增独立构建和端到端核验入口，完整发布脚本会生成 Studio，本地服务默认打开 Studio。经典页面保留用于兼容与回归。 |

## 文件地图

以下路径均相对解压后的项目根目录。

| 路径 | 用途 |
|---|---|
| `AC Quiz(1).xlsx` | 案例原始输入 |
| `engine/src/consumer_intelligence/` | 数据读取、分类、快照、人工标签校验及统计。渠道统计见 `channel_profile.py`，Python 分析请求见 `exchange.py` |
| `engine/config/prompts/`、`engine/skills/` | 版本化任务规范及项目 Skill |
| `engine/outputs_tu/`、`outputs_tu3/`、`outputs_tu5/`、`outputs_tu6/`（均在 engine 下） | 历史 TU、问题与属性、双通道队列、分组划分和复读核验数据。部分 outputs 目录是本案例重建输入 |
| `engine/outputs_review_model/` | `evaluation.json` 的逐类评估和 `predictions.json` 的逐帖候选 |
| `engine/examples/web/studio/` | 新版工作台的独立可编辑源码 |
| `engine/examples/templates/`、`engine/outputs_tu12/` | 报告母版与冻结的图表缓存 |
| `engine/outputs_tu13/` | Studio、经典页面、Quick Delivery、冻结母版、图表清单和示例报告 |
| `engine/tests/`、`engine/examples/check_studio.py` | Python 测试与 Studio 浏览器验收 |

项目原有的 [引擎技术参考](engine/README.md)、[训练说明](engine/TRAINING.md) 和阶段文档也随包保留。

## 安装、启动与构建

仅使用已生成的 Studio HTML 时，浏览器即可。开发和本地服务需要 Python 3.10 或以上；本次验收使用 Python 3.12。进入 **engine** 目录后执行以下命令。启动虚拟环境的方法见 USER.md。

```bash
python -m pip install -e ".[test,report,browser]"
python -m playwright install chromium
python -X utf8 examples/serve_release.py --port 8765
```

在浏览器打开 `http://127.0.0.1:8765`。用 Ctrl+C 结束服务。只改 Studio 源码时，以下命令从案例数据、候选预测和随包报告资产直接重建新版单文件页面。

```bash
python -X utf8 examples/build_studio.py
```

完整构建同时生成经典 TU、Studio、默认原生 PPTX 和 Quick Delivery，并运行原生导出检查。

```bash
python -X utf8 examples/build_release.py
```

常规完整构建复用已验证的母版和图表。改变母版渲染输入后，重绘预览还需要 LibreOffice 与 Poppler 的 `pdftoppm`。主动重拟合图表使用 `build_release.py --refit-charts`；日常编辑界面使用独立构建即可。

## 核验指标与复现入口

**数据基准**。随包快照有 1,000 帖。三天声量依次为 277、493、230 帖。TI 负面 540 帖（54.0%），历史 TU 负面 132 帖（13.2%）。155 条问题帖对应 168 个「帖 × 主题」单元，另有 164 项属性观察与 8 个可见传播家族。浏览器首次打开且没有筛选、没有应用人工修订时，可用这些数字核对口径。

| 交付验收 | 结果或复现命令（在 engine 目录执行） |
|---|---|
| Python 单元和集成测试 | 55 项通过。命令为 `python -X utf8 -m pytest -q tests` |
| 经典页面及原始 TI 路径 | `python -X utf8 examples/check_release.py` 完成 27 项；`python -X utf8 examples/check_sentiment_basis.py` 完成 22 项 |
| Studio 操作链路 | `python -X utf8 examples/check_studio.py`。覆盖 TI/TU、确认与取消筛选、分歧队列、人工应用、Python 回算、CSV、两类 PPTX；检查 320、390、768 像素宽度下六个视图 |
| 原生 PowerPoint | `python -X utf8 examples/check_native_export.py` 校验原生图表对象、筛选范围、复杂图回退及本地导出端点 |
| 页面可重建性 | 随包 Studio 与上次交付的独立版、以及从本包源码重建的版本，SHA-256 均为 `660fe21814feabf2a0bdeb500c78ddefc9efced4e5ada38857311405d66034ee`。此值用于核验原版，编辑后散列会变化 |

**模型评估**。765 帖用于训练，按规范化文本与已知近重复分组做三折选参；194 帖为历史弱标签留出集，24 帖为 Skill 试点。下表是随包固定划分的结果。人工标注的跨期或跨产品准确率仍待独立测量。

| 指标 | 原 hybrid 候选 | 调优候选 |
|---|---:|---:|
| 留出集准确率 | 50.0% | 51.0% |
| 五类 Macro-F1 | 0.418 | 0.392 |
| 混合情感召回（5 帖） | 1/5 | 0/5 |
| 与 Skill 试点判断一致 | 12/24 | 8/24 |

调优候选在 45 条留出记录上与原模型判断不同，其中 30 条原模型与历史 TU 不同；其余 149 条中有 67 条不同。因此把分歧用于安排人工复核优先级。每一折、每一类和模型配置可在[评估结果](engine/outputs_review_model/evaluation.json)中查阅。对界面改版使用产品验收指标，对模型升级使用分组评估指标。

单文件 HTML 和完整 ZIP 含有案例原文；对外只需交付汇总结果时，可从确认好的副本导出报告。
