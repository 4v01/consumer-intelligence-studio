# 用户指南索引

**当前 Studio 版**请使用 [Winnie 的操作与自主升级手册](USER.md)。其中包含示例任务、安装命令、新数据接入、修改界面、比较模型、验收和回退步骤。

以下章节保留 Release 1.3 经典页面的操作参考。经典页面入口为 [TU_Dashboard.html](engine/outputs_tu13/TU_Dashboard.html)。本地服务默认打开 Studio。

# Consumer Intelligence — User Guide（Winnie 快速上手）

这份指南只介绍日常使用。模型训练和算法改造不是完成商业交付的前置条件。

## A. 先选工作模式

| 时间 / 任务 | 推荐模式 | 需要什么 |
|---|---|---|
| 时间紧，先交一版 | TI / Quick Delivery | 原始 Excel/CSV 和 `sentiment_c` |
| 已有 TU 历史结果 | Standard TU | 项目快照，不需要重新跑模型 |
| 要精进情感、问题、属性 | Enhanced TU | Skill / Embedding / GPT（按需） |

### A1. TI 快速交付（不训练模型）

在 `engine/` 目录打开终端：

```bash
python -m pip install -e ".[report]"
python examples/build_quick_delivery.py "../AC Quiz(1).xlsx" \
  --out outputs_tu13/Quick_Delivery.html \
  --deck outputs_tu13/Quick_Delivery.pptx
```

打开 `outputs_tu13/Quick_Delivery.html`。PPTX 位于同一目录。TI 直接使用源数据 `sentiment_c`，不依赖 GPT、Embedding 或历史 TU 文件。

如果换了数据文件，先打开 `config/column_mapping.example.json`（复制后按实际列名修改），再运行：

```bash
python examples/build_quick_delivery.py "../new_data.xlsx" \
  --mapping config/my_mapping.json \
  --out outputs_tu13/Quick_Delivery.html \
  --deck outputs_tu13/Quick_Delivery.pptx
```

输入必须包含日期、平台/来源、正文和情感值。情感值必须能映射到 `-1 / 0 / 1`；不符合时先检查源数据，不要让程序猜测。

## B. 打开完整 Dashboard

首次安装：

```bash
python -m pip install -e ".[test,report,browser]"
python examples/build_release.py
python examples/serve_release.py --port 8765
```

浏览器打开：`http://127.0.0.1:8765`。

如果只想看已经生成的页面，也可以直接打开 `outputs_tu13/TU_Dashboard.html`；但本地 Python 实时重算和原生图表 PPTX 导出需要通过上面的本地服务访问。

## C. TI / TU 情感口径怎么选

- `TI · sentiment_c`：原始字段，取值 `-1/0/1`。适合赶交付、快速判断原始标签结构。
- `TU · 复验标签`：历史复验字段，取值 `-1/0/1/2/9`。适合需要进一步解释情感差异的分析。
- `对照列`：可叠加另一个字段的值。例如 TI 负面 + TU 中性，用于定位模型/复验分歧。

所有筛选、KPI、透视和 CSV 都应显示当前口径。不要把 TI 与 TU 的负面比例混成一个指标。`sentiment_c` 不可被人工或模型覆盖。

## D. 筛选与探索

1. 用日期和平台缩小范围。
2. 选择当前情感口径及标签。
3. 如需对比，选择对照列标签。
4. 对 TU 可继续筛选问题主题、子问题和证据类型。
5. 使用范围 chip 单独清除条件，或重置所有筛选。
6. 「探索与导出」可做交叉透视，导出请求 JSON、分析结果和原帖 CSV。
7. 本地 Python 服务可执行分析请求；如果离线工作，可导出 request JSON，在 Python 中运行后再导入 response JSON。

## E. 组装报告（重点）

1. 点击 **组装 Deck**。
2. 选择「全量副本」或「当前筛选副本」。当前筛选副本会锁定筛选条件和情感口径，Dashboard 后续变化不会影响已创建的副本。
3. 左侧图表库按类别展示图表。可搜索、拖拽到对应插槽，或先选插槽再点击图表。
4. 编辑报告标题、副标题和底部 PRODUCT / MARKETING / PR 建议。
5. 点击「保存布局」下载 JSON。以后可在同一数据快照下导入继续编辑。
6. 预览页有两种导出：
   - **快速导出（图片版）**：无需 Python 服务，图表以图片方式放入 PPTX。
   - **原生图表 PPTX**：通过本地服务调用 Python-pptx，普通柱状图、折线图、饼图/环图等会生成 PowerPoint 原生图表，可在 PowerPoint 中编辑数据；Axes3D、热力图、散点标注和机器学习图仍以图片插入。

如果以 `file://` 直接打开 HTML，点击「原生图表 PPTX」会先下载 `native_deck_layout.json`。然后在 `engine/` 目录运行：

```bash
python examples/export_native_deck.py \
  --layout outputs_tu13/native_deck_layout.json \
  --out outputs_tu13/My_Report_Editable.pptx
```

若从 `http://127.0.0.1:8765` 打开 Dashboard，则按钮直接生成并下载 PPTX。

## F. 哪些图表是可编辑的？

| 图表 | PowerPoint 形式 |
|---|---|
| 问题排名、平台 Buzz | 原生横向柱状图 |
| 每日 Buzz | 原生柱状图 |
| 每日声量折线 | 原生折线图 |
| ABSA 极性、证据构成 | 原生环图 / 饼图 |
| 平台情感、属性极性 | 原生堆叠图 |
| Axes3D 平滑曲面 | 高分辨率 PNG |
| 散点图、热力图、共现矩阵 | 高分辨率 PNG |
| LSA / KMeans / NMF | 高分辨率 PNG（探索用途） |

原始母版的文本、KPI 和图形对象继续保留可编辑。复杂图采用图片是为了保持 Python 端复杂绘图的视觉一致性。

## G. 模型 / Skill 当前能做什么、不能做什么

- GPT API 没有默认配置。需要自行准备授权凭证，并先确认数据是否允许外发。
- Prompt、Skill、调用接口和重复运行比较工具已放入项目，但不代表已经完成全量 GPT 复验。
- Embedding 用于相似内容召回和辅助归类，不应单独作为正式标签。
- 历史 TU 标签不是人工金标准；ABSA 是定向观察，不覆盖所有帖子。
- 聚类、LSA、NMF 是探索性分析，不能直接写成“识别了真实消费者群体”。
- `TRAINING.md` 中的 Macro-F1、Recall、重复运行一致性等是训练验收目标，不是已经测得的成绩。

赶时间就用 TI。已有历史 TU 快照就用 Standard。只有确实需要更精细的解释时，再投入 Enhanced 模型流程。

## H. 常见问题

**原生图表按钮不可用 / 只下载 JSON**

通过 `python examples/serve_release.py` 启动服务，并从 `http://127.0.0.1:8765` 打开页面。或者用下载的 JSON 执行 `export_native_deck.py`。

**布局 JSON 提示快照不匹配**

源数据版本已变化。不要强制导入旧布局；重新创建报告副本并重新选图表。

**某个图表没有数据**

当前筛选范围可能没有对应主题或 ABSA 观察。不要沿用全量图表来填充筛选副本；改选适合当前范围的图表。

**PPTX 中某些图表不能直接编辑**

检查该图是否属于 Axes3D、热力图、散点标注或机器学习探索类。它们目前按设计保留为图片。普通柱状图、折线图、饼图/环图应是原生图表对象。

**模型没有运行也能交付吗？**

可以。选择 TI / Quick Delivery，仅使用 `sentiment_c`，不要输出未经计算的问题、属性或事件结论。

## I. Release 1.3 的人工复核与渠道分析

1. 打开 `engine/outputs_tu13/TU_Dashboard.html`，进入 **人工复核**。可以按平台、日期、关键词缩小范围，再选「双通道分歧或复读不一致」「本地两模型分歧」或「待复核」。未运行 Skill 的帖子有单独标记。
2. 打开一条帖子，对照原始 TI、历史 TU、本地模型和已有 Skill 结果。填入人工标签、复核人和理由。负面、正面和混合标签需要一段连续原文，可在标题或正文中选中文字后点「取用选中的原文」。
3. **保存草稿**会记在当前浏览器。点「导出草稿」可备份或移交 JSON。再次导入时校验快照、帖子指纹和原文证据。同一帖子存在不同草稿时会提示冲突。
4. **应用全部草稿到分析**后，当前会话中被复核帖子的 TU 情感生效。其余帖子使用历史 TU。页面上方显示已应用条数。切回历史 TU 可对照两版结果。重新打开页面需要再次点击应用。
5. 在 **探索与导出** 查看平台内负面占比，点击平台可下钻。表中分母为当前筛选范围内该平台的帖子数。偏差校正 Cramér’s V 使用全部情感类别，单一平台或单一情感时显示「无法估计」。多帖转载会影响平台构成，这里描述的是帖子分布。
6. 导出「原帖 CSV」可同时核对原始 TI、历史 TU、当前 TU 和标签来源。分析请求、保存的报告布局均携带此次已应用的复核记录。组装 Deck 时按锁定范围重算，可离线导出图片版 PPTX，或用本地 Python 服务导出原生图表。已保存布局可独立恢复其复核版本。
7. 需在另一浏览器复现一次离线 Python 往返时，先导入并应用同一份复核草稿，再导入分析请求和响应。浏览器数据工具中的「导入结果」也支持分析请求。
