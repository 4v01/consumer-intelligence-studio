# 同一篇帖子的评论风向

[新版五项评论研究与本机接口试验](COMMENT_STUDY.md)
[复采快照](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/a386c5f11bbfe3a954d71f246ff40485231f1f13/delivery/Studio-Pulse.png) · [工具搜索](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/a386c5f11bbfe3a954d71f246ff40485231f1f13/delivery/Studio-Tools.png)

在数据仓库打开「高级 → 评论风向」，或按 ⌘ K / Ctrl K 输入「高风」。选项目、作品、两个采集时点，点击比较。下方活动前后分析仍按评论发表时间分组，沿用全库作品历史。

## 采集与观察

1. 小红书和抖音用 1.9 扩展读取可见评论。批量归档时选择同一项目。也可将下面格式的 JSON 以「项目名__01.json」放进后台 inbox。再次观察用新的 captured_at。单份 1 至 500 条，可无发布时间，完整时间不含时区时按北京解释。
2. 比较同一排序、滚动深度、采集方式下的样本，记下折叠回复与缺失。扩展仅保存有稳定编号的可见评论。精确点赞数支持整数及千分位，1.2 万等缩写留空。未标情感留空，可在终点复核，选「恢复原标」撤回覆盖。复核只影响该项目该时点的本视图。
3. 小红书和抖音使用作品详情地址识别编号，参数不参与身份匹配。后台遇到标准评论快照时保留重复观测，复见的评论计入任务变更列，同一时点的原样重放跳过。普通 CSV 或 JSON 行导入仍走原有增量批次，不能据此还原某轮评论的可见集合。

```json
{"schema":"studio.comments.1","url":"https://www.xiaohongshu.com/explore/aaaaaaaaaaaaaaaaaaaaaaaa","captured_at":"2026-05-01T13:30:00+08:00","rows":[{"comment_id":"c1","published":"","content":"工费贵","parent":"","sentiment":-1,"likes":15}]}
```

| 数据 | 规则 |
|---|---|
| comment | 平台、作品、评论编号定位同一条评论，记录父级与发布时间 |
| comment_snapshot | 评论与采集时点共同确定正文及原始情感，跨项目共享，同一时点冲突回滚 |
| pulse_member | 项目、评论、采集时点确定可见性、点赞数、来源和当前复核值。相同时点分片按并集合并。旧库缺归属的记录单列，不能推断当时点赞数 |
| pulse_review | 逐次记录复核与撤回，reviewed 为 UTC。高级 SQL 可查 |
| 项目体检 | 检查不同平台的同文、同平台不同别名下的同编号、日期冲突与正文修订。候选保留原键和批次，需人工判别。按最近采集时间检查复采间隔，不自动清理 |

净情感为（正面数减负面数）除以已标注数，包含中性。无标注留空。全量看可见样本，共同样本只看首尾都出现且两次都标过的 ID，高赞组按各次已知赞数取前五个不同赞数档，包含并列。增赞仅在两次都有数时计算。两次使用相同 ID 仍可能存在正文编辑或人工改判。不能据此推断所有用户改观或某次公关的因果效果。

## 已授权的数据接口

后台 sources.json 接受直接返回上述标准快照的 HTTPS 接口。还可采用与 [ShilongLee/Crawler 评论接口](https://github.com/ShilongLee/Crawler/blob/main/docs/api/xhs/xhs.md)相近的返回结构。

```json
[{"project":"珠宝观察","url":"https://example.invalid/authorized/feed","adapter":"xhs-comments","post_url":"https://www.xiaohongshu.com/explore/aaaaaaaaaaaaaaaaaaaaaaaa","token_env":"STUDIO_FEED_TOKEN"}]
```

适配器要求 code 为 0，data.comments 数组，逐条提供 id、note_id、content。可选 like_count、create_time（秒或毫秒）、sub_comments。按本机收到响应的时间建一次观察，仅处理当前响应。历史数据应由上游提供原始时点并走标准快照。请用自己的授权地址替换示例，不提交令牌。接口测试使用模拟响应。上游为[非商业许可](https://github.com/ShilongLee/Crawler/blob/main/LICENSE)，项目未打包或运行该服务。[spatie/crawler](https://github.com/spatie/crawler) 属于通用 PHP 网页遍历工具，未引入其运行时。

## 图表与营销工具

在「图表与报告」按品牌问卷、季度追踪、活动诊断、投放与预算、实验与留存筛选。只列当前数据具备的图。输入「增瀑」「回本」「YoY」或多个空格分隔的词，按回车选首项。支持按顺序跳字与常用别名，不做拼写纠错。全局快捷键可直接打开六项常用营销工具；图表加载后，分析页快捷键还会检索现有图表。
