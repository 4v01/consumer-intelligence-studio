# Release Notes

## Release 1.2 — Native PowerPoint Charts and User Handoff

- Added a Python-pptx native chart export path to the Deck Composer.
- Common charts (bar/column, line, pie/doughnut and compatible stacked charts) are exported as editable PowerPoint chart objects.
- Axes3D/PCHIP, custom scatter, heatmap, co-occurrence, residual and ML plots remain high-resolution images.
- Added `/api/export-deck` to the loopback-only Python service. The Composer can invoke it directly when opened through `serve_release.py`.
- Offline HTML still supports image-based PPTX export and downloads a saved layout JSON for native export through the CLI.
- Added `USER_GUIDE.md`, expanded technical `README.md`, mapping example and native export tests.
- Preserved immutable `sentiment_c`, TU label provenance, snapshot copies and the approved commercial master.

## Current caveats

- Native chart support is intentionally limited to chart types that have a faithful categorical representation in the current report slots.
- Axes3D, custom evidence/scatter/heatmap/ML plots remain images.
- Historical TU labels are not independent gold labels. GPT API is not preconfigured; Skill and embedding results require independent validation.
- Quick Delivery only provides descriptive statistics on the source sentiment field; it does not infer issue, ABSA or event labels.
