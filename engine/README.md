当前发行版的 [中文项目说明与验收指标](../README.md) 和 [Winnie 用户手册](../USER.md) 位于项目根目录。下文为经典引擎技术参考。

# Consumer Intelligence — iPhone 16 Social Listening & Consumer Insight

**Release 1.3 · TI / TU dual-basis analysis · Python analytics · HTML workbench · native PowerPoint chart export**

This repository turns social-listening exports into a reproducible analysis and presentation workflow. It supports a fast, model-free delivery path using the source `sentiment_c` field, and an enhanced TU path that can reuse historical sentiment review, issue coding, ABSA, embedding and GPT Skill outputs when available.

> **Default principle:** source data is immutable. `sentiment_c` is retained as the original numeric label (`-1`, `0`, `1`). TU labels and model-derived observations are separate fields with provenance. A report is created from a versioned copy of the selected data scope; it never overwrites the master dataset or PowerPoint template.

## 本版入口

直接打开 `engine/outputs_tu13/TU_Dashboard.html`（从 engine 目录进入时省略 `engine/`）。「人工复核」支持两模型分歧筛选、原文证据、草稿导入导出及应用。「探索与导出」可比较各平台的负面占比和情感构成。使用步骤见 `USER_GUIDE.md` 第 I 节。

## 1. Quick start

### Requirements

- Python 3.10 or newer (tested in Python 3.13 in the build environment).
- Windows, macOS or Linux. PowerPoint is recommended for editing exported files; LibreOffice can be used to render/check them.
- The source workbook `AC Quiz(1).xlsx` should be placed next to the `engine/` directory, or pass another source file to Quick Delivery.

### Install

```bash
cd engine
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[test,report,browser]"
```

`python-pptx` is used for editable PowerPoint charts. No Spire license or cloud service is required. `node`/`npm` are not required for normal build or export; JSZip is vendored for the offline browser-based image export.

### Fast delivery — no TU, Skill, Embedding or API

```bash
python examples/build_quick_delivery.py "../AC Quiz(1).xlsx" \
  --out outputs_tu13/Quick_Delivery.html \
  --deck outputs_tu13/Quick_Delivery.pptx
```

This path reads the original `sentiment_c` field and generates a compact dashboard plus a one-page PowerPoint containing native doughnut, stacked bar and column charts. It does **not** claim to identify product issues, aspects, events or verified complaints.

For a different workbook, provide a column mapping:

```bash
python examples/build_quick_delivery.py "../new_export.xlsx" \
  --mapping config/column_mapping.example.json \
  --out outputs_tu13/Quick_Delivery.html \
  --deck outputs_tu13/Quick_Delivery.pptx
```

Edit the example mapping to match the actual source column names. The required logical fields are publication date, platform/source, text and `sentiment_c`.

### Enhanced TU dashboard and report

```bash
python examples/build_release.py
python examples/check_release.py
python examples/check_sentiment_basis.py
python examples/check_native_export.py
```

Then start the loopback-only local server:

```bash
python examples/serve_release.py --port 8765
```

Open `http://127.0.0.1:8765`. This enables the Python analysis endpoint and **native PowerPoint chart export**. The HTML file can also be opened directly for offline analysis and image-based PPTX export; the native export button will download a layout JSON and show the command needed to export it with Python.

## 2. Two sentiment bases

| Field / mode | Values | Meaning |
|---|---:|---|
| `sentiment_c` | `-1`, `0`, `1` | Immutable original source label. |
| `original_sentiment` | `-1`, `0`, `1` | Compatibility alias for the source label. |
| `revised_sentiment` | `-1`, `0`, `1`, `2`, `9` | TU historical/review label; `2` mixed and `9` unclear. |
| `sentiment_source` | source string | Provenance of the TU label. |
| `active_sentiment` | derived | Label currently selected for filtering/export; never stored over source fields. |

The Dashboard has a global analysis-basis selector:

- **TI / Quick:** `sentiment_c`; works without model artifacts.
- **TU / Enhanced:** `revised_sentiment`; uses the available historical TU snapshot.
- The comparison-column selector can cross-filter the other sentiment field. Python pivots and CSV exports preserve both columns and the selected basis.

Never rewrite `sentiment_c` to make the two distributions match. Do not treat a negative label as a verified product defect.

## 3. Dashboard and Deck workflow

1. Open the Dashboard and choose TI or TU in **分析口径**.
2. Filter date, platform, sentiment, comparison sentiment, topic, subtopic, evidence or text keyword.
3. Inspect the scope chips and current sample count. Clear individual chips or use reset.
4. Choose **组装 Deck**.
5. Create a **full copy** or a **current-filter copy**. The copy freezes the data snapshot, filters and sentiment basis.
6. Drag chart thumbnails into the report slots, or select a slot and click a chart. Edit the title, subtitle and three action lines. Save/export the layout JSON when continuing later.
7. Use **快速导出（图片版）** for a browser-only export, or **原生图表 PPTX** for editable chart objects. The native export button works directly when the Dashboard is opened from `serve_release.py`.

A saved report layout is tied to the exact dataset snapshot hash. If the source dataset changes, the old layout is rejected rather than silently applied to a different dataset.

## 4. Native PowerPoint chart export

The Composer supports two export paths:

### Browser image export

- Works offline from the standalone HTML.
- Uses the frozen PowerPoint master and inserts chart thumbnails as images.
- Useful for fast review and sharing.

### Python native export

- Run through the local server button, or export a layout JSON and run:

```bash
python examples/export_native_deck.py \
  --layout outputs_tu13/native_deck_layout.json \
  --out outputs_tu13/Editable_Deck.pptx
```

- Uses `python-pptx` and writes editable OOXML chart parts.
- Currently supported as native PowerPoint charts: bar/column, line, pie/doughnut and stacked category charts for compatible registry items (e.g. `rank`, `platform`, `daily`, `line`, `absa`, `evidence`, `platform_sent`, `sentiment`, `aspect_stack`).
- Complex or semantically specialised charts remain high-resolution images: Axes3D/PCHIP surface, scatter with custom annotations, heatmaps, co-occurrence matrices, residual maps, text evidence cards, histograms/boxplots where the current renderer does not provide a semantically faithful native equivalent, and ML embedding visualisations.
- The default reference Deck is generated with four native chart objects and two image-based complex charts. Verify the output in PowerPoint if you change chart mappings or the reference master.

The default native deck is `outputs_tu13/TU_Native_Deck.pptx`. The standard master deck `TU_Deck.pptx` is preserved as the approved reference visual. The exporter only replaces designated chart slots; other master text, KPI cards and design objects remain editable.

## 5. Project structure

```text
Consumer_Intelligence_Release/
├── README.md                         # this technical project guide
├── USER_GUIDE.md                     # Winnie-facing operating manual
├── RELEASE_NOTES.md                  # release history and known changes
├── AC Quiz(1).xlsx                   # original source workbook (private)
└── engine/
    ├── pyproject.toml                # Python package and optional dependencies
    ├── package.json                  # optional JS tooling metadata
    ├── .gitignore
    ├── README.md                     # engine-specific notes
    ├── TRAINING.md                   # model objectives, methods and metrics
    ├── DESIGN_SYSTEM.md              # UI / Deck visual tokens and references
    ├── FINAL_HANDOFF.md              # engineering handoff and caveats
    ├── TU_STAGE12.md / TU_STAGE13.md # prior-stage technical records
    ├── config/
    │   ├── prompts/                  # versioned prompt templates / manifests
    │   ├── local/                    # local model and embedding configuration
    │   ├── taxonomy*.json            # issue / aspect taxonomies
    │   ├── historical_tu.csv         # historical TU labels (weak supervision)
    │   ├── ti_annotations.json       # TI keyword / rule annotations
    │   ├── aspect_*.tsv              # ABSA seed and stage observations
    │   └── *.json / *.md             # report and annotation configuration
    ├── src/consumer_intelligence/
    │   ├── core.py                   # source reader and core data structures
    │   ├── analytics.py              # descriptive analytics and configurable specs
    │   ├── exchange.py               # versioned browser ↔ Python request contract
    │   ├── quick_delivery.py         # raw-only source ingestion and snapshot
    │   ├── workbench.py              # reproducible TU snapshot loading
    │   ├── clustering.py / models.py # exploratory modelling utilities
    │   └── ...                       # annotation, ABSA, evidence and helpers
    ├── examples/
    │   ├── build_release.py          # canonical release build
    │   ├── build_tu_stage10.py       # dashboard and data snapshot builder
    │   ├── build_composer13.py       # master template / Composer payload builder
    │   ├── build_native_default.py   # default editable-chart Deck builder
    │   ├── build_quick_delivery.py   # model-free TI report builder
    │   ├── export_native_deck.py     # saved layout → native PowerPoint charts
    │   ├── serve_release.py          # loopback Python API and PPTX export endpoint
    │   ├── chart_library.py          # Python chart registry and ML exploration plots
    │   ├── check_release.py          # browser, exchange, copy and edge-case tests
    │   ├── check_sentiment_basis.py  # TI/TU and raw-only delivery tests
    │   ├── check_native_export.py    # native chart object and export endpoint tests
    │   ├── web/                      # HTML, CSS, JS, tokens and Composer code
    │   └── templates/TU_reference.pptx # approved one-page commercial master
    ├── skills/consumer-intelligence/ # reusable Skill instructions and prompt assets
    ├── tests/                        # pytest unit and regression tests
    ├── third_party/jszip.min.js      # vendored browser ZIP library and license
    ├── outputs_tu/                   # imported historical TU CSV snapshot
    ├── outputs_tu3/                  # canonical issue, aspect and event outputs
    ├── outputs_tu5/                  # frozen Skill pilot and dual-channel tasks
    ├── outputs_tu6/                  # repeated Skill runs and stability summary
    ├── outputs_tu8/                  # historical deck data needed by stage builder
    ├── outputs_tu10/                 # previous-stage dashboard build input
    ├── outputs_tu12/                 # full chart cache, catalog and snapshot manifest
    └── outputs_tu13/                 # current HTML, decks, charts, previews and QA outputs
```

Historical `outputs_tu*` folders are retained where required for reproducibility and provenance. Do not delete `outputs_tu8/deck_data.json`, `outputs_tu10/`, or `outputs_tu12/` without updating the canonical builder.

## 6. Python package / API quick reference

```python
from consumer_intelligence.workbench import load
from consumer_intelligence.exchange import client_snapshot, analyze_request
from consumer_intelligence.analytics import Analytics

# Load the frozen TU snapshot
source, _ = load("/path/to/engine")
snapshot = client_snapshot(source)

# TI quick statistics
analytics_ti = Analytics(source, sentiment_basis="sentiment_c")
print(analytics_ti.summary())

# TU statistics, when historical labels are available
analytics_tu = Analytics(source, sentiment_basis="revised_sentiment")
print(analytics_tu.summary())
```

The HTTP contract is versioned (`ci.analysis.v1`). Every request carries the snapshot SHA-256. The service rejects stale snapshots, unknown filters, unsupported pivot dimensions, malformed JSON, oversized requests, invalid hosts and cross-origin requests.

## 7. Models and Skills — current limitations

The following points are important when handing this project to another analyst:

1. **No live OpenAI API is configured.** Prompt templates and an API adapter/interface are included, but a live GPT correction run is not implied by the presence of a Skill or prompt file. The user must provide their own authorised API credentials and check applicable data policy before sending source text to an external service.
2. **Historical TU sentiment is not a human gold standard.** It is a targeted historical re-evaluation snapshot. It can be used for exploratory refinement and comparison, but it should not be described as verified ground truth.
3. **Embedding is a candidate-retrieval channel, not a final classifier.** Similarity scores and nearest-neighbour candidates depend on the corpus, preprocessing and embedding model. They require evaluation against independently reviewed labels before being used for automated decisions.
4. **Skill output is not guaranteed deterministic.** Temperature, model versions, prompt revisions, context truncation and ordering can change results. The project includes prompt hashes and repeat-run comparison workflows, but repeatability targets in `TRAINING.md` are targets, not achieved scores.
5. **ABSA coverage is selective.** Current aspect observations are targeted seed/historical observations, not an exhaustive aspect census of all 1,000 posts. Absence of an ABSA record does not mean absence of an experience issue.
6. **Issue coding is multi-label and selective.** Topic counts are issue units unless explicitly deduplicated to posts. A post can contribute to multiple topics. Historical coding and direct quoted spans have different evidential strength.
7. **Event families are candidates.** Small event-family groups are not proof of complete or unique media events. Check original URLs and publication context before making PR claims.
8. **LSA/KMeans/NMF are exploratory.** Clusters are descriptive groupings of this corpus, not verified product taxonomies. Current silhouette is weak; do not present clusters as model accuracy or confirmed user segments.
9. **Model training metrics are acceptance goals, not measured performance.** See `TRAINING.md` for split strategy, baselines, loss functions, target metrics and leakage controls. Use family/group-level splits and independent gold labels before reporting performance.
10. **Quick Delivery deliberately does less.** It uses only `sentiment_c` and descriptive counts. It does not run issue coding, ABSA, event clustering, GPT or Embedding.

## 8. Reproducibility and release checks

```bash
python -m pytest -q tests
python examples/check_release.py
python examples/check_sentiment_basis.py
python examples/check_native_export.py
```

The build environment used Chromium + Playwright for browser checks and LibreOffice + Poppler for visual PPTX rendering. These are test/render dependencies, not required for the end-user to open the HTML or edit a generated PPTX.

## 9. Data governance

- Keep source workbook and any post text, author identifiers or URLs private.
- Do not push raw workbook, post-level exports, local model caches, credentials or API keys to a public GitHub repository.
- Do not fabricate or backfill labels. Store manual adjudication as a separate, attributable layer.
- Keep raw counts, multi-label issue-unit counts, post-level unique counts and sentiment denominators clearly distinguished.
- Report negative sentiment as a label distribution, not a verified defect rate or market-wide consumer share.
