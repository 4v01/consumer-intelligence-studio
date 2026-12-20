# 致谢与第三方说明

感谢参与试用、复核与研究流程设计的伙伴。感谢以下项目的维护者和贡献者。

| 用途 | 项目与许可 |
|---|---|
| 首页湖景 | [Unsplash 原图](https://images.unsplash.com/photo-1470770841072-f978cf4d019e) · [Unsplash License](https://unsplash.com/license) |
| 可选文本投影 | [UMAP](https://github.com/lmcinnes/umap) · BSD 3-Clause |
| 可视化 | [Apache ECharts](https://github.com/apache/echarts) · [Apache 2.0](engine/third_party/ECharts-LICENSE.txt) · [NOTICE](engine/third_party/ECharts-NOTICE.txt) |
| 本地三维渲染与艺术素材 | [Three.js r170](https://github.com/mrdoob/three.js/tree/r170) · [MIT](engine/third_party/Three-LICENSE.txt) · [Claude Monet 公版绘画与图源](engine/src/consumer_intelligence/app/web/atelier/CREDITS.md) |
| 相似文案比对 | [本仓库 Rust 模块](engine/native) · [PyO3](https://github.com/PyO3/pyo3) · MIT 或 Apache 2.0 |
| 本地中文分词 | [jieba](https://github.com/fxsjy/jieba) · [MIT 许可](https://github.com/fxsjy/jieba/blob/master/LICENSE) |
| Excel 工作簿 | [XlsxWriter](https://github.com/jmcnamara/XlsxWriter) · [BSD 许可](https://github.com/jmcnamara/XlsxWriter/blob/main/LICENSE.txt) |
| PowerPoint 与压缩包 | [PptxGenJS](https://github.com/gitbrent/PptxGenJS) · [MIT](engine/third_party/PptxGenJS-LICENSE.txt) · [JSZip](https://github.com/Stuk/jszip) · [许可](engine/third_party/JSZip-LICENSE.md) |
| 界面图标 | [Material Design Icons](https://github.com/Templarian/MaterialDesign) · [许可](engine/third_party/MaterialDesignIcons-LICENSE.txt) |
| 图像文字识别 | [Tesseract.js](https://github.com/naptha/tesseract.js)、Tesseract.js Core 与中英文模型 · [版本和分发说明](engine/examples/ocr/NOTICE.txt) |
| 数据处理与自动化 | [pandas](https://pandas.pydata.org/)、[NumPy](https://numpy.org/)、[scikit-learn](https://scikit-learn.org/)、[openpyxl](https://openpyxl.readthedocs.io/)、[python-pptx](https://python-pptx.readthedocs.io/)、[Playwright](https://playwright.dev/) 等 · [依赖清单](engine/pyproject.toml) |
| 外部采集适配 | [ShilongLee/Crawler](https://github.com/ShilongLee/Crawler) · [上游非商业许可](https://github.com/ShilongLee/Crawler/blob/main/LICENSE)。此仓库只提供接口适配，外部服务未打包。请按实际用途独立核对授权。 |

报告结构参考 [Bain、BCG 和 McKinsey 的公开研究](docs/ATELIER.md#公开报告参考)。品牌名、平台名和商标属于各自权利人。模拟数据、试拟配色和页面设计不代表任何品牌的真实业绩、官方视觉规范或合作背书。

搜索发现通过 HTTP 对接 [SearXNG](https://github.com/searxng/searxng)，工作台不分发该服务。桌面构建使用 [PyInstaller](https://pyinstaller.org/en/stable/license.html) 和 [pywebview](https://github.com/r0x0r/pywebview)。分发前需独立核对各组件、系统 WebView 和随附依赖的许可。
