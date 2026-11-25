# 1.5 修复与扩展

基线：main 480ac054742aaa60afaca514fc87871b5c726586，与上传的 v1.4.0 ZIP 相同。

## 入口与数据

- `delivery/TU_Dashboard_Studio.html` 是完整工作台。顶部 TI 与 TU 分别保留筛选、视图、透视配置。TI 概览只用原始标签，TU 的问题、属性、事件和人工复核入口只在 TU 工作区出现。
- 交叉验证显式显示同帖 TI、历史 TU、当前 TU；迁移矩阵可点击下钻，变更明细可导出 CSV。问题证据来自 TU，不以帖子整体负面标签替代问题编码。
- 原帖明细保留 TI/TU 并列列以方便追溯。人工改标不改变 TI。
- `delivery/Quick_Delivery.html` 仍是只接入原始文件的简版，不包含 TU 工作流程。

## 分析

图表库提供 11 个视图：情感条形、环形、平台声量、日期声量、日期负面率、文本长度分布、平台 Wilson 区间、簇规模、K 候选分数、LSA 投影、簇内负面率。支持筛选、单图选择、SVG 下载。原报告组装图库继续保留。

聚类全量拟合一次，子集仅切片，不在每次筛选后偷偷重拟合；K 分数明确标注全量诊断。投影仅用于展示，聚类使用更多 LSA 维度。

Python `diagnostics` 返回：配对迁移计数、负面率差、精确 McNemar（负面/非负面）、平台卡方与 Cramér V。预期频数不足时不报告卡方 p 值。没有不一致配对时 McNemar 返回 null。没有独立金标准，不把变更率表述为准确率。

通过数据工具运行 Python 或导入同一请求的返回结果，交叉验证页展示检验结果。修改筛选后不再显示过期检验结果。

## PPT

顶部「证据报告」导出新的单页原生模板：左侧标签迁移图与待核验主题，右侧带原帖 ID 的引文。采用当前筛选与已应用人工修订。默认 TU_Native_Deck.pptx 使用此模板。

原「组装报告」保留六插槽布局和图片/原生导出，现有布局 JSON 仍兼容。新增模板没有替换旧布局的 shape ID，避免破坏历史布局文件。

离线双击 HTML 时，证据报告先下载配置，执行：

```bash
cd engine
python examples/export_native_deck.py --layout evidence_layout.json --out Evidence_Report.pptx
```

或运行 `python examples/serve_release.py`，在本地网页一键导出。

## 构建与验收

从仓库根目录：

```bash
cd engine
python -m pip install -e ".[test,report,browser]"
python -m playwright install chromium
python examples/build_release.py
python -m pytest -q tests
python examples/check_studio.py
python examples/check_workspaces.py
```

Studio 模板只由 `web/studio` 构建。classic 作为兼容导出依赖保留，生成物只进 `engine/build/compat`，不作为新的主入口。不要直接编辑 delivery 中的内联 JS。

新增工作区代码集中在 insights.js，dashboard.js 通过明确的渲染 hook 调用，未引入覆盖同名 render 函数的脚本补丁。

统计检验假设帖子独立，转载、非随机采集和标签不确定性限制解释。新模板选取当前范围前三条可用引文，属于核验线索，不代表随机或充分证据。
