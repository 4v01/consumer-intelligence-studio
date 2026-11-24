# Final Engineering Handoff — Release 1.2

## What Winnie receives

- `outputs_tu13/TU_Dashboard.html`: interactive TI/TU Dashboard and template-based Deck Composer.
- `outputs_tu13/TU_Deck.pptx`: approved visual master Deck.
- `outputs_tu13/TU_Native_Deck.pptx`: same one-page commercial composition with four editable native PowerPoint charts and two complex image charts.
- `outputs_tu13/Quick_Delivery.html` / `Quick_Delivery.pptx`: model-free raw `sentiment_c` route; the PPTX contains three native charts.
- `README.md`: complete technical project structure, installation, commands, model/Skill limitations and reproducibility.
- `USER_GUIDE.md`: operator workflow and troubleshooting.
- `TRAINING.md`: optional model training objectives, methods and evaluation targets.

## Native chart export

The Composer has two paths:

1. Browser-only image export (works from a standalone HTML file).
2. Native PowerPoint chart export via `python-pptx` (open the Dashboard from `python examples/serve_release.py`, then use the Composer's `原生图表 PPTX` button). If opened as a local file, the button downloads a layout JSON; use `examples/export_native_deck.py --layout ...`.

Basic categorical bar/column, line, pie/doughnut and supported stacked charts are editable PowerPoint chart objects. Axes3D, custom scatter, heatmap, co-occurrence, residual and ML plots remain PNG images. Filtered copies regenerate the complex surface/scatter/evidence images from the locked scope rather than reusing full-snapshot chart cache.

## Data and modelling boundary

- `sentiment_c` remains immutable and numeric `-1/0/1`.
- `revised_sentiment` is a separate TU field; analysis basis is selectable.
- Quick Delivery needs no GPT API, Skill, Embedding or TU snapshot.
- Historical TU is not independent gold. ABSA coverage is selective. Event groups are candidate families. Embedding/LSA/KMeans/NMF are exploratory and must not be described as validated classifiers.
- Prompt/Skill assets are templates and repeat-run workflows, not evidence of a live GPT run. API credentials are intentionally not included.

## Verified commands

```bash
python -m pip install -e ".[test,report,browser]"
python examples/build_release.py
python -m pytest -q tests
python examples/check_release.py
python examples/check_sentiment_basis.py
python examples/check_native_export.py
```

Latest verification: 43 pytest tests, 27 release/browser checks, 22 additional TI/raw-mode checks, and native PowerPoint chart export tests passed. The native default deck was rendered via LibreOffice and checked for four `ppt/charts/chart*.xml` parts plus two picture assets; Quick Delivery contains three native charts and no chart images.

## Known limitations

- Native chart export is limited to supported chart families and the fixed reference-master slots.
- Complex charts remain images; the Axes3D surface is a smoothed interpolation visual, not a forecast.
- Quick Delivery is descriptive and does not infer product issues, ABSA or events.
- GPT API is not configured; Skill consistency targets are not achieved performance claims.
- New datasets require checking the column mapping, taxonomy compatibility, master text and report claims.
- The source workbook contains post-level information and must remain private. Do not push it or raw post exports to public GitHub.
