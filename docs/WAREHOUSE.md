# 研究仓库试用指南

当前是单机命令行试用版。每个项目可保留多批样本，同一批可按不同品牌、模型或提示词重复分析。所有命令从 engine 目录运行，先激活 Python 虚拟环境。首次使用执行以下命令。

```sh
python -m pip install -e ".[api,report]"
```

## 1. 准备一份小样本

用 UTF-8 CSV 或选择 Excel 工作表。多表操作见[季度数据指南](VOLUME_RADAR.md)。把以下模拟内容另存为 demo.csv。长 ID 在 Excel 中必须设为文本，否则可能丢失精度。

```csv
source,external_id,pub_time,content,sentiment_c
小红书,post:001,2026-03-01,示例品牌的手镯好看,1
微博,post:002,2026-03-02,示例品牌工费贵,-1
```

source 填统一的平台名称，如小红书、微博、抖音、B站、知乎。平台名称可扩展。external_id 填稳定的平台内容编号，帖子和评论分别加 post: 和 comment: 前缀。日期用 ISO 格式。headline 和 content 至少填一项。url 可选。sentiment_c 可省略，已有标签用 -1、0、1。

```sh
python -m consumer_intelligence.warehouse research.db import 春季手镯 demo.csv
python -m consumer_intelligence.warehouse research.db list
```

记录 sample 编号。下文假定为 1。每次导入代表一个完整样本，不自动合并不同周的文件。同项目相同规范化内容重复导入复用批次。相同平台和编号在一批内数据冲突时整批拒绝。跨批正文变动保留旧版本。保留原始文件以便核对。

## 2. 选择分析方式

已有标签可直接跳到第 3 步。先用少量脱敏数据确认效果。分析只读取文本，不理解图片、音频和视频。模型会收到标题、正文、目标名称、内部编号及指纹。确认公司允许使用相应服务后再传输。不要在聊天、仓库或命令历史中记录密钥。

### 默认使用 API

通过系统或公司密钥管理工具配置 OPENAI_API_KEY。使用兼容网关时核对 OPENAI_BASE_URL 是否为公司批准的 HTTPS 地址，默认指向 OpenAI。下面的 MODEL_ID 换成服务支持 JSON 输出的模型名，REVISION 换成实际版本标识。执行会产生 API 调用费用。

```sh
python -m consumer_intelligence.warehouse research.db analyze 1 示例品牌 MODEL_ID REVISION
```

### 可选本地模型

1. 从 [Ollama 官网](https://ollama.com/download) 安装并打开应用。首次下载模型需要联网和足够磁盘空间。
2. 终端运行 `ollama pull qwen2.5:3b`，再用 `ollama list` 查看模型 ID。这是试用示例，尚未评测珠宝语料效果。
3. 用下方命令替换 API 步骤，将 MODEL_HASH 换成上一步看到的 ID。加上 --local 后只连接本机 11434 端口，不自动切换至云端。

```sh
python -m consumer_intelligence.warehouse research.db analyze 1 示例品牌 qwen2.5:3b MODEL_HASH --local
```

如连接失败先确认 Ollama 正在运行。若结果格式、原文证据或指纹校验不通过，分析会中止。用 list 查看已完成条数，修复原因后重跑会生成新的 run，复用同一数据库内相同输入、目标、提示词和模型配置的成功结果。更换模型权重时更新版本标识。历史结果不覆盖。不要将多次命中缓存当成独立模型评测。

## 3. 导出与复核

已有原始标签时执行第一条。使用模型时执行第二条，将 1 替换为实际 run 编号。输出文件须使用新文件名。

```sh
python -m consumer_intelligence.warehouse research.db export 1 original.csv
python -m consumer_intelligence.warehouse research.db export 1 review.csv --run 1
```

用文本导入方式打开外部数据，按文本读取，避免表格软件执行原文中的公式。模型导出包含 label、reason 和 evidence_span。Mixed 和 Unclear 不会自动转成中性。needs_review 大于零时，人工核对空值并在副本中补齐三分类再出报告。无法判定时保留未决清单，披露剔除数量和分母变化。该副本目前不会回写到旧批次。Quick Delivery 将传入的 sentiment_c 统一显示为原始口径，使用模型结果时应在交付说明中另注明模型、批次与复核口径。

```sh
python examples/build_quick_delivery.py original.csv --out demo.html --deck demo.pptx
```

## 4. 维护与恢复

```sh
python -m consumer_intelligence.warehouse research.db check
python -m consumer_intelligence.warehouse research.db backup safe-copy.db
python -m consumer_intelligence.warehouse safe-copy.db restore recovered.db
python -m consumer_intelligence.warehouse recovered.db list
python -m consumer_intelligence.warehouse recovered.db maintain
```

check 核验 SQLite、外键与预测归属。备份和恢复均校验副本且拒绝覆盖已有文件。恢复后比对批次和条数，再改用新库。maintain 优化索引统计并整理数据库文件，需要额外磁盘空间，建议停止写入后执行。不会清除历史。数据库、模型缓存和备份含明文原帖，放在公司批准的加密目录，按公司留存规则管理。不要跨用户共享活动数据库文件。

## 5. 采集接入验收建议

先使用授权导出或获准接口。两个候选项目的公开说明见 [Spider_XHS](https://github.com/cv-cat/Spider_XHS) 与 [DouYin_Spider](https://github.com/cv-cat/DouYin_Spider)。前者声明禁止商业化，后者标明仅供学习和技术研究。尚未确认企业使用许可或平台授权，未集成。

每个平台分别固定关键词、时间范围、内容类型和排序，留存抽样记录。先用授权样本离线核对字段，再在获准范围内验证连续多日的可用性。

| 指标 | 计算方法 |
|---|---|
| 字段正确率 | 对照原文逐字段计算正确数 / 可核对数，单列时间、正文、互动数及评论归属 |
| 搜索精确率 | 人工判为目标品牌相关的条数 / 抽查返回条数 |
| 样本召回率 | 找回的已知相关 ID 数 / 同口径参考集相关 ID 数，不能外推全平台 |
| 持久性 | 每日记录成功任务数、空结果、缺字段、重复率、接口变更和中断原因 |
| 账号风险 | 出现账号警告、验证或访问限制立即暂停并人工检查，不自动重试。短期正常不能证明长期安全 |
