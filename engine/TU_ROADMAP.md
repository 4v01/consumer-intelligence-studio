# TU — 后续升级工作手册

## 0. 工作原则与版本隔离

冻结当前 TI 作为可独立交付的 baseline。不要改写原表 `sentiment_c` 或使用 TU 覆盖 TI 的正式文件。推荐独立目录 `tu_work/`、`tu_results/` 和 `tu_submission/`。每次实验记下源文件 SHA-256、模型版本、prompt 版本、参数、覆盖率和输出时间。任何未运行的模型能力都不得标为完成。

## 1. 语义情感校正（第一优先级）

1. 在 engine 目录执行 `python examples/tu_workflow.py prepare --out tu_work`。
2. 依据 `config/tu_annotation_prompt.md` 处理 `tasks.jsonl`。输入不含原始情感，避免先验锚定。模型 API 需要业务授权；API key 用环境变量保存，禁止写入代码、日志或仓库。
3. 建议每批 20–50 条；缓存每条真实结果，记录失败、重试与 token 成本。长文本先保留标题与完整正文，不无提示截断。模型输出先验证 JSON，再以原文指纹绑定。
4. 将实际输出整理为 `labels.json`：外层键为 Excel 行号字符串，每个值包含 `fingerprint`、整数 `label`、非空 `source`。参考格式（仅占位，不可直接导入）：

```json
{"<row_id>": {"fingerprint": "<sha256 from tasks.jsonl>", "label": -1, "source": "<actual model and prompt version>"}}
```

5. 执行 `python examples/tu_workflow.py import --labels tu_work/labels.json --out tu_results`。查看 `comparison.json`，重点检查 `revised`、`changed`、`transitions`、`new_negative_uncoded_ids`。
6. QA：按平台、原始情感、内容长度、反讽/报道/广告分层抽取样本；如有人力，做小规模盲复核。没有标注金标准时仅报告覆盖率、一致性与典型错误，不报告分类准确率。部分完成则明确标注继承 TI 的比例。

验收：原始记录数、指纹及原情感完全相同；覆盖率可计算；新负面记录有待分类队列；无伪造标签。

## 2. TU 问题分类与 ABSA

现有 `AnnotationClassifier` 只认原始负面帖中的历史编码，不能覆盖新负面。新增独立的 `TUAnnotationClassifier`，以 (post_id, fingerprint) 关联新结果，逐条保留分类来源。使用 `RegexClassifier` 做候选检索即可，不把候选命中当真值。建立类别体系的版本号，并记录每次主题合并、拆分。

下一阶段新增不可变的 `AspectObservation`（建议独立表）：`post_id, product, aspect, subaspect, sentiment, evidence_span, source, taxonomy_version`。一帖可有多条观察。验证 evidence_span 为原文子串。统计时明确 Post-level 和 Aspect-level 的分母。已有 Post 不应被属性情感覆盖。

验收：新增负面帖问题编码覆盖率可追踪；同一帖对不同属性的正/负评价能同时保留；跨主题重复计数明确；TI 不变。

## 3. Buzz 聚类与传播分析

当前可用：字符 TF-IDF + DBSCAN（近似文本）、NMF（潜在词主题）。先看 `outputs/analysis.json` 中代表帖和簇成员，再调 eps、min_samples、min_chars；避免手机型号、话题标签造成大簇。之后可通过新 Strategy 接入 embedding/HDBSCAN，记录模型和阈值。

建议分三层：原始 Buzz（帖子数）、近似文案簇（转载/模板线索）、事件主题（需语义证据判定）。按日期和平台拆解，每个大簇保留代表帖、成员、主题、首次观测时间和证据。不要将一个聚类簇当作已证实事故，也不要将簇内帖子强制合并为一个独立用户。

验收：所有簇可回溯原帖；抽样检查误合并和漏合并；给出原始与去近似文本后的主题排名，并解释差异。

## 4. 统一图表与现代 HTML

现有 `ChartSpec.evaluate(dataset)` 负责产生数据契约（维度、列、行、值、分母、mode）。扩展 metric 时同时更新 Python 与 JS 的计算规则，并加入含多标签和空分母的测试。若引入 ECharts/Plotly，可在打包时内嵌依赖，保持离线可打开；若改为前后端服务，另提供独立启动入口，不能让客户版依赖未运行的服务器。

推荐结构：`frontend/` 管理 JS 组件、CSS token、状态、路由和渲染；`src/consumer_intelligence/` 管理业务逻辑；`schemas/` 管理数据契约。将目前模板中的全局筛选器、透视表、明细、收藏逐项迁移，并保留 TI/TU 切换和分母说明。Excel 双向同步如需加入，先支持文件导入导出，再考虑带验证、权限和版本冲突处理的本地服务。

验收：无 JS 运行异常；筛选联动、热力图下钻、排序、导出、空数据、TI/TU 切换均有浏览器回归；前端数字和 Python 聚合一致。

## 5. Deck 升级

保留本版 3 列叙事节奏（问题排名 → 核心证据 → 传播与商业背景），而非机械增加分区。新增报告配置可包含 chart_id、版位、格式、VOC 行号、洞察文案、适用数据版本。文案须与最新统计核对。`examples/deck.js` 当前有 TI 数据守卫，禁止直接将旧文案套用于 TU。先制作 TU 对照分析，再决定是否更换主标题与结论。

验收：单页、图表数值与 HTML 一致、VOC 可回溯、导出后逐字检查，字体、缩放和投影可读性合格。

## 6. 建议推进次序与交付物

| 里程碑 | 产出 | 退出条件 |
|---|---|---|
| TU.1 | tasks.jsonl / labels.json / comparison.json | 真实模型标注、覆盖率与变动解释 |
| TU.2 | 新主题编码、ABSA 观察表 | 可追溯证据、分母明确 |
| TU.3 | 聚类及传播分析 | 词面簇与事件分离、排名敏感性 |
| TU.4 | 统一图表契约、现代 HTML | 数据与 UI 回归测试通过 |
| TU.5 | TU Deck、HTML、最终对照报告 | 同源、可读、可独立提交 |

## 7. GitHub 与协作

建议建立私有代码仓库，仅上传 `src/`、不含实际业务数据的通用配置、`tests/`（脱敏）、`examples/`（删除真实 VOC/标注/链接）和文档。源 Excel、历史标签、输出、嵌入数据的 HTML、PPT 等客户资产留在授权存储。即使仓库私有，也应确认数据传输授权。当前交付不包含 GitHub 推送。
