# TU Stage 12 — 母版式 Deck Studio 与分类图表库

## 交付与快速使用
- `outputs_tu12/TU_Dashboard.html`：双击离线打开，右上角 **组装 Deck** → 选择插槽 → 从分类库点击或拖入图表 → 预览与生成 → PPTX。无需 API 或本地服务。
- 默认母版来自用户上传的 `TU_Deck(1).pptx`，保存为 `examples/templates/TU_reference.pptx`。保留原始五项 KPI、三栏、VOC、底部行动建议，只有左下角原二维热力图改为 Axes3D 曲面。
- 六个内容插槽可独立替换；已替换的图表可相互拖拽，支持撤销、恢复插槽、恢复母版、布局 JSON 保存/导入。商业标题、副标题与三项行动建议可编辑。替换栏目标题自动调整为通用标题。默认模板对象可编辑；替换图表是 Python PNG 资产，而不是 PowerPoint 原生图表。
- Composer 使用完整历史 TU 快照（1000 帖），不会继承 Dashboard 的临时筛选，以避免静态图表和筛选 KPI 混用。当前筛选的 CSV/分析请求等功能仍在 Dashboard 操作中心。更换数据或标注须重建数据快照和图表，并检查母版固定数字与文字；当前母版固定为本案例。尚无任意数据集自动刷新母版全部内容的能力。

## 图表库与模型
`examples/chart_library.py` 从已验证的历史快照读取真实帖子、问题单元、ABSA 记录，生成 `outputs_tu12/catalog.json` 和 `charts/*.png`。分类包括规模与构成、趋势与时序、交叉与关联、证据与分布、机器学习探索。每张图有明确方法与统计单位；具体项目见 catalog.json。

- 平滑曲面：Matplotlib Axes3D.plot_surface，SciPy PCHIP 双轴插值，实际 6×3=18 个观测点以散点标记。沿主题轴的插值仅是视觉处理（类别无连续物理意义）；没有新增观测、时序外推或预测。原二维矩阵仍可选。
- 描述统计：频数、占比、累积贡献 Pareto、交叉矩阵、共现、长度分布、箱线图、原文片段与亲述线索结构。Pearson 残差按平台×情感列联表计算，Cramér’s V 为描述性关联强度；样本选择偏差意味着不能推断总体因果。
- 文本探索：字符 2–3 gram TF-IDF（最多 12000 特征）、32维 TruncatedSVD（LSA）、KMeans K=6/n_init=10/seed=42；轮廓系数针对同一语料，不是独立测试或真实事件分类准确率。NMF K=6，主载荷因子用于探索性主题规模；不自动命名为真实问题。所有模型均实际拟合当前语料；其他训练目标、弱监督限制、人工金标准及 GPT 双通道继续参阅 `TRAINING.md`。
- 仅有三日观察且无转化、销售、曝光基数等，不生成伪 ARIMA 预测、销售漏斗、ROI 或故障率。

## 重建
在 `development/engine` 中执行，原始 Excel 位于 `development/AC Quiz(1).xlsx`。保留历史标注与 outputs_tu3/5/6 等输入资产。

```bash
python -m pip install -e ".[test,report]"
npm install
python examples/build_tu_stage10.py
python examples/build_composer12.py
python -m pytest tests -q
```

构建要求本机可执行 `soffice`（LibreOffice）和 `pdftoppm`（Poppler），用于母版预览，不是使用最终 HTML 的依赖。Linux 可用 fontconfig 检测 Noto Sans CJK；其他平台需确保 Matplotlib 可识别中文字体，按需修改 `chart_library.py`。JSZip 取自 PptxGenJS 依赖，在 HTML 内嵌，无网络请求；浏览器使用它修改母版 OOXML，仅替换选中的图表及相关文字。无需把 Python 服务暴露公网。

```bash
python -m pip install playwright
python -m playwright install chromium
# 测试脚本默认使用 /usr/bin/chromium；其他系统修改 executable_path。
python examples/check_composer12.py
```

## 参考项目（设计借鉴，未复制项目代码）
- Apache Superset 图表分类及自助探索：https://github.com/apache/superset
- ECharts 示例图库：https://echarts.apache.org/examples/en/index.html
- scikit-learn 文本特征、聚类与降维：https://github.com/scikit-learn/scikit-learn
- SciPy PCHIP：https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.PchipInterpolator.html
- Matplotlib 3D：https://matplotlib.org/stable/gallery/mplot3d/index.html

## 发布限制
保留历史 TI/TU、模型训练、Skill、Prompt、人工裁决入口与既有限制；并未增加全量 GPT 推理或人工金标准。替换图表后的具体商业结论仍需使用者核对，不自动发明结论。原帖与业务数据仅限授权使用，不推送公开仓库。
