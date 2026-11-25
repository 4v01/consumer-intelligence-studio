# 1.5 新入口

顶部选择「TI 原始分析」或「TU + 人工复核」，两边分别记住筛选。「交叉验证」查看同帖标签迁移与证据。左侧「分析图表库」选择图表；顶部「证据报告」生成新的单页报告。详见 [1.5 更新说明](docs/RELEASE_1_5.md)。

# Winnie 的操作与自主升级手册

## 第一次打开，先复现一个数字

1. 解压整个 ZIP。在 `delivery/` 中双击 **TU_Dashboard_Studio.html**。
2. 在「声量总览」确认范围为 **1,000 帖**。默认 TU 复验的负面占比应为 **13.2%**。点击情感图例中的「负面」，当前范围变为 **132 帖**。
3. 点击「清除全部」，切到「TI 原始」，再点负面。此时应为 **540 帖**。两次统计针对同一批原帖，差异来自标签口径。
4. 清除筛选并切回 TU。点击 09.23 的日期柱，可看到 **493 帖**。点击问题主题可继续看子问题、证据和原帖。顶部的范围标签支持单独清除条件。

## 做一份可复现的报告

- **先选范围。** 用「筛选」同时选日期、平台和情感，点击「应用筛选」。按 Esc 可取消未提交的选择。「探索与导出」里的交叉透视、渠道表和原帖明细均随当前范围变化。平台内负面占比的分母是该平台在当前范围内的帖子数。
- **需要改标时再复核。** 进入「人工复核」，先看「本地两模型分歧」或「双通道分歧或复读不一致」。打开原帖，对照历史 TU、本地候选和已有 Skill 结果。填写复核人、标签和理由；负面、正面与混合标签还需从正文或标题取一段连续证据。
- **区分保存与应用。** 「保存草稿」后，队列显示草稿数。点「应用草稿到分析」，上方会出现已应用条数。可「切回历史 TU」查看差异。重载页面后确认已应用状态；需要时再次应用。浏览器保存受路径和浏览器配置影响，交接前下载草稿 JSON。
- **锁定副本。** 点击「组装报告」，核对弹窗显示的帖子数及 TI/TU 口径，再选当前范围或全部帖子。选中一个图表插槽，再选图；在预览页核对数字、标题与行动建议。点击「保存布局」备份该副本。
- **完成交付。** 离线使用「快速导出（图片版）」；通过本地服务可点「原生图表 PPTX」，在 PowerPoint 中编辑支持的柱图、折线图、饼图等。复杂图仍以图片展示。交接时保留草稿 JSON、布局 JSON 和最终 PPTX。CSV 的原始 TI、历史 TU、当前标签、标签来源可用于逐帖追溯。

## 安装本地开发环境

在项目根目录打开终端，执行 `cd engine`。以下命令均从 **engine** 目录运行。

```bash
python -m venv .venv
```

Windows PowerShell 执行 `.\.venv\Scripts\Activate.ps1`；macOS 或 Linux 执行 `source .venv/bin/activate`。如 Windows 的 `python` 尚未指向目标版本，可先用 `py -3.12 -m venv .venv` 创建环境。然后安装依赖。

```bash
python -m pip install -e ".[test,report,browser]"
python -m playwright install chromium
python -X utf8 examples/serve_release.py --port 8765
```

在浏览器访问 `http://127.0.0.1:8765`。默认打开 Studio。「数据工具 → 本地直接重算」可核验当前筛选。本机端口占用时换成 `--port 8766`，并使用对应网址。停止服务用 Ctrl+C。

## 换自己的 Excel 或 CSV

使用 Quick Delivery。至少准备发布日期、平台、原始情感和标题或正文；原始情感值使用 −1、0、1（文件内负号写作 ASCII `-`）。新建一份列映射 JSON，左边为你的表头，右边为标准字段。例如下列内容可以保存为 `config/my_mapping.json`。

```json
{"发布时间":"pub_time","平台":"source","正文":"content","情感值":"sentiment_c"}
```

假设新文件位于项目根目录并命名为 `new_data.xlsx`，可运行以下单行命令。输出放在独立目录中，方便与案例区分。

```bash
python -X utf8 examples/build_quick_delivery.py "../new_data.xlsx" --sheet 0 --mapping config/my_mapping.json --out build/new/Quick_Delivery.html --deck build/new/Quick_Delivery.pptx
```

打开生成的 HTML，先核对帖子数、日期、平台和值域，再使用 PPTX。这个入口直接统计原始 TI。完整案例的历史 TU、原帖指纹、训练划分与问题标签绑定当前案例；换产品时，先建立对应的 TU 标注和独立评估集。保留原始案例可作为回归基准。

## 自主升级一：改一个界面，再重建

先把当前项目复制成一个开发副本，在旧看板导出草稿与布局。只在开发副本操作。第一次建议练习改变一个容易识别、容易撤回的细节。

| 想改变的内容 | 从哪个文件开始（相对 engine） |
|---|---|
| 页头、项目名称、弹窗骨架 | `examples/web/studio/shell.html` |
| 按钮、颜色、布局、手机断点 | `examples/web/studio/studio.css` |
| 导航分组、总览、筛选、探索 | `examples/web/studio/dashboard.js` |
| 复核表单、草稿导入与应用 | `examples/web/studio/review.js` |
| 报告范围选择、图表插槽和预览 | `examples/web/studio/composer.js` |
| Python 统计或后端原生图表 | `src/consumer_intelligence/channel_profile.py`、`exchange.py`、`examples/export_native_deck.py` |

**练习**：打开 `studio.css`，找到 `.header-meta #openComposer`，调整报告按钮的背景色并保存。执行以下命令，输出一份预览 HTML。

```bash
python -X utf8 examples/build_studio.py --out build/preview/My_Studio.html
```

打开预览并检查桌面和手机宽度。确认后，重建默认文件并验收；再次启动本地服务时看到的就是这份默认文件。

```bash
python -X utf8 examples/build_studio.py
python -X utf8 examples/check_studio.py
```

新加指标时同步修改浏览器计算与 Python 回算，并增加包含空范围、单一平台和已应用复核的测试。例如渠道指标对应 `dashboard.js` 和 `channel_profile.py`。只修改生成的 HTML 会在下一次构建时被源码覆盖。

## 自主升级二：新增 Skill 结果或比较模型

**追加 Skill 判断**。使用与当前案例盲任务相匹配的返回文件，保留任务、prompt 哈希、模型来源与原文证据。在开发副本中执行下列命令，再查看 `case/review/skill_import_errors.json`。有错误时先定位对应任务。经验证的结果会在重建后的复核队列中显示。

```bash
python -X utf8 examples/dual_channel_tasks.py --results results.jsonl
python -X utf8 examples/build_studio.py
```

**试一个模型配置**。在 `src/consumer_intelligence/sentiment_tuning.py` 查看特征组合和分组交叉验证。安装本地训练依赖，把试验输出放在新的目录。

```bash
python -m pip install -e ".[local]"
python -X utf8 examples/tune_review_sentiment.py --out build/model_trial
```

将试验的 `evaluation.json` 与 `case/review_model/evaluation.json` 并排比较，先看五类 Macro-F1、负面和混合召回及各类样本数，再看准确率和 Skill 试点一致性。历史留出记录已被复用，决定推广前另用按日期或产品隔离的人工标注数据验证。当前版本的主候选仍为原模型。

若要让试验作为**调优候选**出现在 Studio，先备份 `case/review_model/`，再在开发副本中用试验的 `predictions.json`、`evaluation.json` 成对替换，并重建 Studio。构建器校验每帖 ID 与正文指纹。模型候选的变更与分析师批准的人工标签分别记录。[模型评估协议](docs/TRAINING.md)

## 对新数据做聚类和主题探索

在 engine 目录执行以下命令。列映射沿用上文的 JSON。结果写入 build，案例快照可继续用于核对。

```bash
python -m consumer_intelligence.cli "../new_data.xlsx" --mapping config/my_mapping.json --out build/explore --segments --topics 6 --cluster
```

从 `summary.json` 核对总帖数，在 `analysis.json` 看 NMF 主题关键词和近重复组，再打开 `segments.json`。其中 scores 给出每个候选簇数的轮廓系数，posts 按源行 ID 列出簇号。挑选同簇的多条原帖阅读后，再给簇命名。文本不足时 k 和簇号为空。Studio 里的聚类图使用随包案例的全量语料，CLI 用本次提供的文件单独拟合。

## 版本交接、验收与回退

1. 用 Git 分支开发，先在原页面导出复核草稿与布局。日常只改源码和配置。
2. 在 engine 下运行 `python -m pytest -q tests`、`python examples/build_release.py`、`python examples/check_studio.py`。涉及图表重拟合、经典看板或原始 TI 时，按 README 运行对应检查。
3. 从 delivery 打开重建的 Studio，核对 1,000 帖、TI 负面 540、TU 负面 132。将源码、配套案例输入和通过验收的交付文件提交在同一版本；本地 build 留作试验。
4. 需要比对旧版时，按 README 的 Git worktree 命令检出对应标签。草稿与布局导入时要匹配数据快照。

| 遇到的情况 | 检查方法 |
|---|---|
| 双击 HTML 后无法直接调用 Python | 通过本地服务地址打开，或在「数据工具」导出请求 JSON，使用「复制命令」运行后导入结果 |
| 浏览器测试报告缺少 Chromium | 在当前虚拟环境执行 `python -m playwright install chromium` |
| 修改界面后服务看起来仍是旧版 | 确认修改的是开发副本的 Studio 源码，运行独立构建，重启同目录的服务并刷新 |
| 当前范围为零或关联强度无法估计 | 查看范围标签，逐项清除条件；单一平台或单一情感不足以估计关联强度 |
| 提示快照、指纹或图表缓存不匹配 | 核对案例、输入表、模型结果与报告资产来自同一版本。修改了母版或图表输入时按 README 的完整构建路径重建 |
