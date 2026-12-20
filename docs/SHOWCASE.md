# GitHub 展示素材

**About**

本地优先的中文社媒研究工作台，连接多源采集、评论追踪与人工复核，输出可审计的 Excel 和可编辑的 PowerPoint。

**Topics**

`social-listening` `consumer-insights` `market-research` `sentiment-analysis` `data-visualization` `local-first` `sqlite` `searxng` `excel` `powerpoint`

**Social Preview**

[1280 × 640 封面](https://raw.githubusercontent.com/4v01/consumer-intelligence-studio/d04ffc109df6857d9194f9d82af330bb72e4f60f/docs/assets/social.png) 使用湖景、项目名称和「从一条评论，追溯到可审计的 Excel 与可编辑的 PPTX」。可在仓库设置的 Social preview 上传。

## 更新素材时的构图清单

素材放在 demo/outputs 的 [docs/assets](https://github.com/4v01/consumer-intelligence-studio/tree/demo/outputs/docs/assets)，README 引用固定提交。只用合成数据，浏览器验收脚本为 engine/examples/check_connections.py。

| 画面 | 保留的信息 | 避免 |
|---|---|---|
| 首页，1440 × 1030 | 左侧导航、完整湖景、模拟季报入口、行情离线状态 | 真实项目名称、用户路径 |
| 流程动图 | 首页、季度趋势、组装报告、工作簿四帧，各停留约三秒 | 登录界面与识别码 |
| 七表工作簿 | 总览、逐行复核、核对，突出原结果与修正理由 | 未脱敏的原文或账号 |
| 单图 PPTX 对照 | 左侧工作台图表，右侧 PowerPoint 的编辑数据窗口，展示相同数值 | 把网页预览冒充真实 Office 画面 |

现有网页截图与合成工作簿可直接使用。建议在实际 Mac 的 Excel、PowerPoint 中补拍最后两组，尤其要确认中文字体和内嵌数据编辑体验。
