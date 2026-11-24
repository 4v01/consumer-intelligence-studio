# Training & evaluation playbook / 训练与评估指南

## 1. 目标与边界
目标是提高独立 Embedding 通道对目标产品评价、属性和报道关系的识别能力，以减少人工复核工作量，不以模仿 GPT 为最终目标。GPT Skill 亦需独立验证；两通道一致不是金标准。保留 TI、历史 TU、模型候选和人工裁决四层数据。当前工程无需 API Key；预训练 Qwen3/BGE 权重未实际运行，未宣称模型精度提升。

## 2. 已运行基线（历史试点，非人工准确率）
| 任务 | 基线 | 局限 |
|---|---|---|
| 情感 | 765 弱监督训练 / 194 隔离历史测试；Hybrid LR Macro-F1 0.418、历史标签一致率 50% | 标签定义历史不统一；24 条 GPT 试点一致率 50% |
| ABSA | 句段混合检索；24 帖中匹配 1/11 GPT 属性情感单元 | 严重漏检，不能把双方为空当成功 |
| 事件 | 39 组弱监督配对、19 关联分组；LOGO 平衡一致率 91.25% | 选择偏差；12 组复用试点优化后 9 一致、2 分歧、1 不确定；拒判后仅 4 组明确 |
| Skill | 24 帖/12 对同一对话复读；情感 87.5%，一级/二级 ABSA micro-Jaccard 0.647/0.273，事件 75% | 非独立 API 推理，Prompt v1.1 尚无独立 A/B 结果 |

## 3. 数据准备与评估协议
1. 冻结原始文件哈希、目标产品、taxonomy、Prompt 版本与标注指南。先对分层样本进行两位审核者独立标注，随后裁决。记录 reviewer、原文 span、置信程度及理由。未裁决标签仅作为弱监督，不可混入 gold。
2. 按近似文本/报道家族的连通分组切分 60/20/20；跨分组共享帖子禁止泄漏。独立新批次作为外部测试，优先覆盖 Mixed、Unclear、反讽、相似主题不同事件以及广告。小样本先做 grouped CV，固定测试集只在最终评估使用。
3. 文本处理器、TF-IDF、SVD、FastText、监督模型均只在训练集拟合；验证集选择超参数与拒判阈值，测试集不参与选择。对比历史弱监督与人工 gold 分别报告。报告每类样本量、宏/微指标、置信区间（按家族 bootstrap）、混淆矩阵和拒判覆盖。
4. 对一致、分歧、双方空预测均抽检；不能只抽取高置信或分歧项。真实业务数据默认不上传；外部模型调用需授权。

## 4. 训练路线
| 任务 | 推荐训练目标与方法 |
|---|---|
| 情感五分类 | 冻结 Qwen3-Embedding-0.6B / BGE-M3 dense 向量，先训练 class-weighted logistic regression，交叉熵；比较 TF-IDF+LR、SVD、FastText 和融合。验证集调 C、类别权重、拒判门槛；必要时温度缩放或校准。 |
| ABSA | 句段切分、属性候选召回、目标对象识别、极性分类分开；多标签 BCE/对比损失，使用属性原型与 hard negatives；约束二级词表，保留准确原文 span，输出未定义属性队列。 |
| 事件 | 双塔向量 KNN+RRF 召回，训练 pair scorer；同主题不同体验作 hard negatives。比较逻辑回归与 cross-encoder；使用二元交叉熵或 ranking loss，保留不确定类、完整配对约束。 |
| 领域微调 | 仅在足够独立人工标注后使用 Sentence Transformers contrastive / MultipleNegativesRankingLoss；批内同主题正例不能充当负例。LoRA 为可选，固定验证集早停。记录模型 revision、随机种子、依赖、硬件及数据指纹。 |

## 5. 建议验收目标（项目初始门槛，不是已实现指标）
| 任务 | 验收指标与目标 |
|---|---|
| 情感 | gold Macro-F1 ≥0.75，负面召回 ≥0.80；各类支持数单列；高确定性预测 precision ≥0.90 且覆盖 ≥0.60 |
| ABSA | gold Post×属性×极性 micro-F1 ≥0.70，召回 ≥0.75；一级/二级分别统计；原文 span 合法率 100%；空集合单列 |
| 事件 | 独立人工候选 recall@10 ≥0.90；同事件 precision ≥0.90、召回 ≥0.80；家族 B-cubed F1 ≥0.80；拒判覆盖和错误合并单列 |
| Skill | 固定模型快照至少 3 次 fresh run；情感一致 ≥95%、κ≥0.85；ABSA 一级/二级 micro-Jaccard ≥0.85/0.75；事件一致 ≥90%；证据合法率100% |
| 业务 | 同数据重复运行负面占比极差 ≤2个百分点；Top 5 问题集合一致且排名 Kendall τ-b ≥0.8；原始 Buzz 不随标签变化；不能以降低召回换取稳定性 |

阈值未达到时保留人工复核，不自动发布；如数据稀少导致区间过宽，应先扩充 gold，而非调低门槛。所有指标按固定口径报告，不使用 GPT 自评置信度当校准概率。

## 6. 复现命令与 API
在 engine 目录执行 `python -m pip install -e ".[test,local]"`；预训练模型另装 `.[embedding]`；API 另装 `.[api]`。参考 TU_STAGE4.md、TU_STAGE7.md 及 `examples/build_tu_stage4.py`、`build_tu_stage5.py`、`refine_tu_stage5.py`、`run_model_tasks.py --help`、`compare_skill_runs.py --help`。配置 Prompt JSON 与 Skill；API 密钥通过环境变量注入，绝不写入 HTML/Git。独立推理用 `--fresh --run-id <unique-id>`，缓存 replay 只证明结果复现。人工裁决导入使用 `build_workbench.py --decisions decisions.json`，验证后再进入下一版发布；目前正式增量发布机制尚未实现。
