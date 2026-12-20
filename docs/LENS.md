# 研究图谱 · 风评变了，还是样本变了？

在「图表与报告」打开研究图谱，选择主帖、评论或全部，指定后期第一天，再点「分析分布与主题」。例如导入[七夕模拟数据](../samples/campaign-demo.jsonl)，将 2025-08-20 设为后期起点，主题数设为 4。前期 74 条、后期 64 条，但已判情感只有 1 条和 12 条。因此先看用词和覆盖，不能凭这份样例宣布负面率变化。

## 读图顺序

1. **看分母**。情感构成图保留未判，平台、用词和已判情感分布分别计算 Jensen–Shannon 散度。0 表示分布相同，1 表示两边没有共同类别。总值按完整分布计算，贡献图按单项贡献选前 12 项，再画带方向的百分点差。单项贡献是 bit，方向是百分点，二者不能相加。小于 20 条已判时出现探索提示，这只是界面提醒，并非统计检验。
2. **核对来源**。当有 2–20 个共同平台且各自在两期都有已判样本时，展示负面率变化拆解。限共同平台，令 w 为平台在当期共同平台已判记录中的份额，r 为平台内已判负面率。两期平均 w 乘 r 的变化是平台内贡献，两期平均 r 乘 w 的变化是结构贡献。两项跨平台求和等于整体负面率变化，舍入可能产生尾差。这个分解不识别因果效应。
3. **找出讨论对象**。词汇迁移象限比较前后词频占比。共现图选总词频最高的 14 词，按记录去重计算交集除以并集。共现不代表购买动机。词频和主题使用每条标题加正文的前 2,000 字符，jieba 分词，过滤链接、部分停用词、单字和纯数字。克重、定价、单字简称等问题应另查原文。
4. **检查主题**。两期共用一次 LDA 拟合，2–8 个主题，最多 3,000 个词，词须出现在至少 2 篇且不超过 95% 的文本中。有效文本至少 20 条，两期都须有有效词，另检查词汇量与文本多样性。主题份额是每条记录主题权重的均值。交叉图按情感行归一化，回答各类情绪在谈什么。模型重训后 T1 不一定仍指同一主题。
5. **复核分歧**。迁移矩阵只纳入当前版本中复核前后都有明确三分类、且有人工作出决定的记录。原标签可能来自导入或 GPT。复核队列有选择偏差，不应按对角线直接推算模型准确率。

所有图表沿用搜索、底表、单图 PPTX、组装器。工作台依样本条件展示最多 11 张图。词语与底表可能含业务信息，分享前检查演讲者备注。

## 研究范围和可追溯性

- 按项目最新版本去重，沿用活动分析的评论快照合并逻辑，剔除公众号主帖。依据北京时间的**发布日期**切分，留空取首末日期的日历中点并向后取整。这里不沿用活动窗口、品牌筛选和活动页营销黑名单。无日期、已排除的记录不参与分布比较。评论的不同采集时点请另看[评论研究](COMMENT_STUDY.md)。
- 全部计算在本机，单次最多 20,000 条有日期记录。每次分析生成摘要、来源版本与分组计数。相同输入命中原研究编号。历史图谱下拉列出当前项目最近 30 次不同的结果，旧记录继续保留在数据库。历史结果保存聚合数和词语，不额外复制全文，评论快照只参与指纹与统计。记录可复看，不保证在底层数据改变后还原逐条原文。
- 数仓 SQL 快查支持以下三表。先运行一次图谱，再把 1 换成实际研究编号。period 为 0 表示前期，1 表示后期。review_run 为 0 时使用原标签，manual_version 为 0 时该批次尚未人工改判。

```sql
SELECT r.id, r.project_id, r.split, r.scope, r.version,
       i.sample_id, i.review_run, i.manual_version
FROM lens_run r JOIN lens_input i ON r.id=i.run_id
WHERE r.id=1
```

```sql
SELECT period, platform, kind, verdict, SUM(n) AS records
FROM lens_cell WHERE run_id=1
GROUP BY period, platform, kind, verdict
```

## 论文与实现边界

| 参考 | 在工作台中采用的部分 |
| --- | --- |
| [Costache 等，EACL 2026，Text Classification Under Class Distribution Shift](https://aclanthology.org/2026.eacl-long.189/) | 将标签比例变化与文本、平台分布变化分开展示。没有自动校正情感预测 |
| [Ni 等，EACL 2026，Human Annotator Disagreement](https://aclanthology.org/2026.eacl-long.3/) · [Ivey 等，EMNLP 2025，NUTMEG](https://aclanthology.org/2025.emnlp-main.144/) | 借鉴保留分歧的思路。当前数据是前后改判，不等同于多标注员独立评分 |
| [Lin，1991，Divergence Measures Based on the Shannon Entropy](https://doi.org/10.1109/18.61115) · [Gallagher 等，Generalized Word Shift Graphs](https://arxiv.org/abs/2008.02250) | 等权 JSD、词项贡献和方向 |
| [Blei、Ng 与 Jordan，2003，Latent Dirichlet Allocation](https://www.jmlr.org/papers/v3/blei03a.html) | 使用 scikit-learn 在项目语料中探索软主题，固定随机种子 42 |
| [BERTopic，2022](https://arxiv.org/abs/2203.05794) · [Guo 等，2017，On Calibration of Modern Neural Networks](https://proceedings.mlr.press/v70/guo17a.html) | 作为方法对照。未下载嵌入模型。当前标签没有一致的预测概率与独立真值，暂不生成校准曲线 |
