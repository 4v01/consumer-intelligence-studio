# Release 1.3 验证记录

| 范围 | 实测结果 |
|---|---|
| Python 单元与集成测试 | 55 项通过，含旧快照兼容、指纹与证据校验、外部 Skill 追加后重新加载 |
| 原有 Dashboard / Composer 验收 | 27 项通过 |
| 原有 TI / TU 口径验收 | 22 项通过 |
| 原生 PowerPoint 图表 | 完整构建与端点验收通过 |
| 新增复核流程 | 一条临时改标使负面筛选从 132 帖变为 133 帖。验证页面、Python、CSV、图片版与原生 PPTX，切回历史后恢复 132 帖 |
| 空范围与移动端 | 原生导出空范围的帖子数、家族数均为零；390px 宽复核页无整页横向溢出 |
| 离线 | Chromium 断网载入完整 HTML 后可复核、下载草稿和图片版 PPTX。云浏览器限制直接导航至 file://，离线验收使用相同 HTML 内容。 |

随包看板以历史快照打开，所有验收用的人工复核记录均位于临时会话。模型调优的逐类指标位于 engine/outputs_review_model/evaluation.json。

# Release 1.2 — Final Test Report

Date: 2026-11-24

## Build

- Canonical `examples/build_release.py` — PASS.
- Dashboard and Composer rebuild — PASS.
- Native default Deck build — PASS.
- Quick Delivery HTML/PPTX build — PASS.
- Fresh-source column mapping smoke test — PASS.

## Automated tests

| Test suite | Result |
|---|---:|
| `python -m pytest -q tests` | 44 passed |
| `examples/check_release.py` | 27 release/browser checks passed |
| `examples/check_sentiment_basis.py` | 22 additional TI/raw-mode checks passed |
| `examples/check_native_export.py` | PASS: native charts, complex-image fallback, filtered TI copy and export endpoint |
| Example source-column mapping | PASS; numeric `sentiment_c` retained |

The suites were executed individually in the packaged project. All completed successfully.

## PowerPoint OOXML verification

| Output | Slides | Native chart parts | Picture objects | ZIP integrity |
|---|---:|---:|---:|---|
| `TU_Native_Deck.pptx` | 1 | 4 | 2 | PASS |
| `Quick_Delivery.pptx` | 1 | 3 | 0 | PASS |

The TU native deck uses editable PowerPoint charts for compatible bar/column, line and pie/doughnut chart families. The Axes3D surface and custom scatter remain high-resolution images. The filtered-copy exporter regenerates surface, scatter and evidence image assets from the locked subset rather than reusing full-snapshot chart cache.

Both PPTX files were converted to PDF with LibreOffice and rendered to PNG for visual inspection.

## Security / data integrity checks

- Original `sentiment_c` is not overwritten.
- TI and TU sentiment bases remain separately selectable.
- Saved report copies bind to the source snapshot hash.
- Stale or malformed analysis and deck requests are rejected.
- The reference master deck remains unchanged during Composer export.
- Local Python service binds to loopback and validates Host / Origin.

## Known limits

- GPT API is not preconfigured; prompt and Skill assets are reproducibility aids, not a completed live model run.
- Historical TU labels are not an independent gold standard.
- Embedding, LSA/KMeans/NMF and event grouping remain exploratory / candidate-generation methods pending independent gold evaluation.
- Quick Delivery is descriptive and does not infer issue, ABSA or event labels.
