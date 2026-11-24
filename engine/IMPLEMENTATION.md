# Engine V0.2.1 — Chart contracts & TI handoff

## Setup
Python 3.10+；Node.js 18+ 与 pptxgenjs 用于生成 Deck。以下命令从本目录执行：

```sh
python -m pip install -e '.[test]'
python -m consumer_intelligence.cli '../AC Quiz(1).xlsx' --out outputs --annotations config/ti_annotations.json --cluster --topics 10 --html-template examples/ti_dashboard.html --report-config config/ti_report.json
npm install
node examples/deck.js outputs
python -m pytest -q tests
```

可选浏览器测试：安装 playwright，并按本地 Chromium 路径调整 `examples/browser_check.py`（当前默认 Linux `/usr/bin/chromium`）。运行 `python examples/browser_check.py`。PDF 预览可通过 LibreOffice 转换 PPTX，再使用 PDF 渲染工具。

## Architecture
- core: immutable Post/Dataset, Reader, Pipeline, Transform protocol.
- classification: annotations with text fingerprint validation; regex candidates, supervised classifier, sentiment provider and imported sentiment.
- clustering: character TF-IDF + DBSCAN and exploratory NMF.
- analytics: summary, pivot, deep dive, paired TI/TU compare.
- charts: ChartSpec and evaluate_specs; declarative chart registry in config/ti_report.json (8 chart contracts).
- export: standardized JSON/CSV and offline HTML adapter.
- examples/deck.js: case-specific PPT renderer, reads summary/data/charts; dynamic KPI and chart counts, case-specific three-column editorial layout, copy and VOC remain fixed, with a TI data guard.
- HTML embeds chart registry and applies driver chart selection rules to filtered data; other interactive charts use existing browser-side aggregations. This is partial shared chart rendering, not a fully generic UI framework.

## ChartSpec contract
id, title, chart_type, dimension, breakdown, metric, filters, exclude, top, order. `evaluate()` emits row/column labels, values, row totals, population base and mode. `metric` uses Analytics.pivot definitions: count, negative, negative_rate, coded, row_share. Percent values are fractions. Undefined denominator is null. Distinct posts per cell; multilabel cells need not sum to row totals. Topic-filtered subtopic charts restrict tags to that topic. Configuration is validated during evaluation. Generic ChartSpec does not itself render arbitrary charts into PPT; the case-specific adapter chooses chart types and placement.

```python
from consumer_intelligence import ChartSpec, Analytics
spec = ChartSpec('touch','Touch','bar','subtopic',breakdown='evidence',filters={'topic':'触控与显示','sentiment':-1},order='desc')
# chart = spec.evaluate(dataset)
```

## Outputs
`data.json` records; `summary.json` totals; `analysis.json` pivots, deep dives, clusters; `charts.json` configured chart results; `posts.csv` row-level export; `manifest.json` source hash; `index.html` dashboard; `TI_Pro.pptx` deck. Cluster and topic outputs are exploratory, not included as verified incidents in client narrative.

## Validation
10 unit/regression tests passed, including original-workbook regression and scoped subtopic chart. Browser interaction test passed (see outputs/browser_report.txt). Deck regenerated and rendered to PDF/PNG; layout is derived from previously reviewed TI Pro template. The revised single-slide deck was rendered and visually inspected. No GPT API used; no new sentiment labels fabricated.

## TU next steps
Use a SentimentProvider subclass or import structured model annotations, preserving original labels and fingerprints. Add newly identified negative topics, then compare TI/TU against the same source rows. Extend ChartSpec metrics and shared frontend rendering before making the report generator generic. Rework fixed case-specific copy and representative quotes for any new dataset. Do not reuse annotation JSON with unrelated source data. Do not treat model confidence or lexical clusters as proof of ground truth.

## Privacy and distribution
Do not publish the source workbook, posts, exports, or embedded HTML to a public GitHub repository. GitHub upload was intentionally omitted for this handoff. A private code-only repository can be created later after removing all source data and case-specific annotation files.

## Handoff additions
`examples/build_ti.py` reconstructs the TI outputs with tests and optional publishing. `examples/tu_workflow.py` exports actual source tasks without original sentiment, validates imported labels and outputs paired comparisons, without calling a model. See `TU_ROADMAP.md` for next steps.
