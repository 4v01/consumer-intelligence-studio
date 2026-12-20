# 本地工作台 · 1.23.0 试用版

[工作流审查与验收范围](WORKFLOW_AUDIT.md)

[MKT 工具 · 词云、分群测算与 Benchmark](MARKETING.md)

[Excel 报告、逐列复核与 GPT 选列导出](EXCEL.md)

[项目 Deck、三套研究模板和五平台定点复采](ASSEMBLY.md)

[评论研究、模拟数据与独立报告](COMMENT_STUDY.md)
[复采对比与工具搜索](PULSE.md)
[季度追踪、任务质量与草稿恢复](TRACKER.md) · 按 ⌘ K 或 Ctrl K 快速跳转。
[来源中心、平台覆盖与工作台导航](COVERAGE.md)

[图表、问卷、预警和媒体识别](ATELIER.md) · [模拟问卷模板](../samples/brand-demo.csv)

[活动研究 · MKT 与后台接入](CAMPAIGN.md) · [公众号模拟样本](../samples/campaign-demo.jsonl)

[新版导入、关联探索和金价试算指南](DISCOVERY.md) · [五行模拟样本](../samples/partner-demo.jsonl)

[采集与人工复核说明](COLLECT.md) · [离线验收页](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/a386c5f11bbfe3a954d71f246ff40485231f1f13/delivery/Studio_Acceptance.html)

## 在 Mac 上启动

下载解压项目，双击 **Start-Studio.command**。首次启动会准备依赖，推荐 Python 3.12。保留启动窗口，关闭时按 Control+C。默认使用本机 8766 端口，被占用时自动换端口，请以启动时打开的地址为准。登录采集、UMAP、Rust 和句向量为可选组件，双击 Studio-Tools.command 按需安装。

[官网登录与自动入库图解](LOGIN.md)

<details><summary>高级 · 手动安装与启动</summary>

在项目的 engine 文件夹中执行以下命令。未安装 Chrome 的电脑还需要 Playwright 的 Chromium 浏览器。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[report,browser]'
.venv/bin/python -m playwright install chromium
.venv/bin/consumer-studio --open
```

</details>

## 从一份文件到一页报告

1. 在首页点击「试用 SOINLOVE 样本」，使用 8 条模拟数据熟悉流程。也可以选择「新建研究 / 导入」，拖入 UTF-8 CSV 或 XLSX。Excel 可多选工作表，超 10 万行的 CSV / JSONL 先勾选「大表模式」。[大表操作与限制](VOLUME_RADAR.md)检查预览中平台、稳定原帖 ID、日期、标题或正文的映射，ID 请在源表中存成文本。情感可留空，也可填 -1、0、1。普通小文件保留完整批次。Excel 和大表按项目增量写入。
2. 打开批次，下载并解压 GPT 包。01 按白名单保留批次行号、平台、发布时间、内容类型、文本、封面文字与来源和语义初筛提示，不含原帖 ID、链接和旧标签。**正文仍可能有个人信息**，建议入库前就完成脱敏，以便回传时逐字核实证据。请只上传获准分享的数据。02 默认研究 SOINLOVE，换品牌请改目标名称。把 01、02、03 一起交给 GPT，04 只用于单独试用。工作台不会自动发送任何研究数据给模型。
3. 下载 GPT 生成的 CSV，回到原批次选择文件。按 03 的完整表头回传，空字段也要保留列，review 填 0 或 1。需核对时选择相应版本并下载明细。对含外部文本的 CSV 使用表格工具的文本导入功能，避免执行单元格公式。
4. 切换原始标签与各轮 GPT 回传时，明细、看板和 PPT 跟随所选轮次的最新人工复核版本。至少纳入一条且没有待复核记录才可出报告。项目分析则默认使用各批次最新一轮回传，切换下载版本不会改变项目分析。优先使用「人工复核」在原批次中处理并导出复核看板或 PPTX。以下为离线表格备选流程。Mixed、Unclear、重复和推广等记录需人工处理。保留五分类结果，在副本中筛除不属于分析范围的行并记录数量，核实其余行的 sentiment_c 列后用「追加批次」导入。不要强行把不确定行归为中性。人工处理后的批次按导入标签计数，交付时注明范围和来源。历史 GPT 版本可下载核查。
5. 切到「数据仓库」检查完整性、下载全库备份。默认位置为用户主目录下的 .consumer-studio/research.db。也可用 --folder 指定独立目录。备份含未加密原文与历史结果。按 [维护指南](WAREHOUSE.md) 恢复到空目录的 research.db 后，用 --folder 指向该目录验证。不要覆盖活动数据库。

## 行情与网络

只有点击「刷新行情」才向公开源请求数据。手动刷新有一分钟缓存。上海黄金交易所 Au99.99 显示最近可取得的收盘价，北京时间 16 点之前查询截至前一天。国际黄金报价来自 Gold API，时间按 UTC 标注。美元兑人民币来自 Frankfurter，显示参考汇率日期。各来源可能延迟，不能直接作为零售报价。点击来源查看原始数据。请求失败会标注离线缓存或暂无行情，不影响本地研究。行情请求不含项目内容。

## 开发验收

在 engine 虚拟环境安装 `python -m pip install -e '.[test,browser,report]'`，准备 Chromium 后运行 `python -m pytest -q tests` 和 `python examples/check_workspace.py`。浏览器测试使用临时仓库、模拟回传和离线行情，不调用 GPT。

## 来源初筛与可选 Rust 加速

跨账号文案与相同素材比对也有独立的 [Rust 实现与安装说明](../engine/native)。未安装时使用 Python。

进入「研究项目 → 人工复核」。来源初筛按账号线索和文案提示分流，规则见 engine/src/consumer_intelligence/screening.py。品牌与门店类账号按当前 SOINLOVE 研究范围默认隔离，可署名改判。疑似营销或只有话题的帖子先复核，再决定是否计入。未见线索也可能包含软广。比较情感比例时，记录总样本、隔离、待核、实际入分母数量。下载全量 CSV 时保留 source_signal、source_evidence、source_hold 和 auto_isolate，复核版本以 verdict 为准。对其他品牌开展研究前需调整扩展的品牌词表。

首次通过 Mac 启动脚本安装依赖时，Python 3.11 以上会尝试安装预编译的 Rust 匹配库。不可用时自动使用 Python。已安装工作台的用户如需加速多短语搜索，可手动安装。在 engine 目录运行以下命令。没有兼容安装包时保留原环境即可。

```sh
.venv/bin/python -m pip install --only-binary=:all: ahocorasick-rs==1.0.4
.venv/bin/python examples/benchmark_screen.py /path/to/studio-batch.json
```

脚本对比两套实现的分类与证据，打印五轮耗时中位数。计时仅包括文本初筛。浏览器等待、OCR、网络和模型推理单独计量。

## 评论搜索与营销分析

按照 [场景采集指南](FIELD_TEST.md) 将多轮记录归入同一项目。在「数据仓库 → 高级 → 评论搜索与营销分析」选择项目，输入品牌词或多个逗号分隔的别名。三字以上的品牌词优先使用 SQLite FTS5 trigram 索引，第一次运行建立索引，后续只更新变更评论。短词或不支持该模块时自动逐条检索。评论搜索取项目所含作品在本机库中的最新评论快照，因此同一作品在其他项目采到的评论也可能出现。数据不做权限隔离。

- 账号历史按可关联的作品计算。品牌提及比例分母是该账号在本项目中的去重作品数，非其全部历史动态。周均只在至少两天可确定时计算。重复素材作品计同账号内共享封面资源或高相似文案的不同作品数。无法取得账号编号时不做跨帖关联。
- 统计完整日期上的同日多账号提及，跨账号相似作品另外报告发布日期间隔。只比较可关联账号的前 2000 个去话题、标点后的规范字符，至少 16 字，以连续四字集合的交并比衡量，阈值 72%。原样封面资源也可独立命中。高频片段分组超过 80 条或候选超过 8 万对时限制比较并给出提示。相似是核查线索，不能证明存在商业关系或协同投放。
- 同平台同作品编号保留最近观测的版本，优先采用详情采集时间，其次为观测时间。时区统一到北京时间，无时区按北京时间处理。有时间的记录优先于无时间的记录，时间相同或均无时间则取后导入的批次。前三行情感分布使用同一组最新 GPT 或原始标签。第二行排除品牌同名与疑似门店，第三行再剔除推广线索，包括可能误伤消费者的活动话题。第四行按人工复核和可直接纳入的标签计算。百分比分母为各自有三分类标签的记录数，零分母显示横线。
- 运行 `python examples/benchmark_comments.py` 可用一万条模拟评论测试索引建成后的本机项目查询。在 engine 目录执行 `node examples/check_watch.cjs` 可用模拟 Chrome API 测试计划、跨词去重、验证停止和增量发现。模拟结果不代表平台线上召回率或账号风险。
