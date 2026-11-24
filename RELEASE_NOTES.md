# Release Notes

## 1.3 Studio 完整交接版

- 纳入上次交付的 Studio 看板及分离的可编辑源码，支持独立重建。
- 完整发布命令同时生成 Studio 和经典页面，本地服务默认打开 Studio。
- 新增 Studio 操作链路验收及 Winnie 中文用户与升级手册。模型和案例沿用 1.3 的评估版本。

## Release 1.3 — 人工情感复核与模型对照

- 主看板支持原文证据、复核草稿与筛选。应用后的记录随离线分析请求和报告布局传递。历史 TU 和原始 TI 可追溯。
- 平台比较展示样本量、负面占比与偏差校正 Cramér’s V。修复 JSON 导入按钮和空范围原生 PPTX 引用全量图表的问题。
- 新增训练集分组交叉验证和本地候选模型。原模型保留为主候选，两模型分歧用于人工优先复核。指标和复现方式见 engine/TRAINING.md。
- 外部 Skill 结果保留经验证的 envelope，重复构建队列可复用已导入的结果。

## Release 1.2 — Native PowerPoint Charts and User Handoff

- Added a Python-pptx native chart export path to the Deck Composer.
- Common charts (bar/column, line, pie/doughnut and compatible stacked charts) are exported as editable PowerPoint chart objects.
- Axes3D/PCHIP, custom scatter, heatmap, co-occurrence, residual and ML plots remain high-resolution images.
- Added `/api/export-deck` to the loopback-only Python service. The Composer can invoke it directly when opened through `serve_release.py`.
- Offline HTML still supports image-based PPTX export and downloads a saved layout JSON for native export through the CLI.
- Added `USER_GUIDE.md`, expanded technical `README.md`, mapping example and native export tests.
- Preserved immutable `sentiment_c`, TU label provenance, snapshot copies and the approved commercial master.

## Current caveats

- Native chart support is intentionally limited to chart types that have a faithful categorical representation in the current report slots.
- Axes3D, custom evidence/scatter/heatmap/ML plots remain images.
- Historical TU labels are not independent gold labels. GPT API is not preconfigured; Skill and embedding results require independent validation.
- Quick Delivery only provides descriptive statistics on the source sentiment field; it does not infer issue, ABSA or event labels.
