# Cross-platform design system — Apple HIG inspired

References (accessed 2026-11-24):
- https://developer.apple.com/design/human-interface-guidelines/charts — data-first hierarchy, meaningful color, concise axes/annotations and alternative labels.
- https://developer.apple.com/design/human-interface-guidelines/layout — adaptable layout, margins and grouping.
- https://developer.apple.com/design/human-interface-guidelines/typography — consistent type hierarchy.
- https://developer.apple.com/design/human-interface-guidelines/color — consistent semantic color.
- https://developer.apple.com/design/resources/ and https://developer.apple.com/design/human-interface-guidelines/sf-symbols — official design resources have usage restrictions; do not assume public download is unrestricted reuse.

This is an independent cross-platform report, not an Apple product. Use original CSS, HTML, native PPT geometry, text and system font fallbacks; no bundled Apple fonts, SF Symbols, device frames or Apple trademark assets. The design references principles rather than copying official resources. No claim of native Swift Charts or full accessibility compliance.

Shared design tokens: `examples/web/tokens.json`; CSS: `theme.css`; client markup: `dashboard.html`; behavior: `dashboard.js`. Python composes single-file offline HTML, independently generates deck_data.json, and JS consumes the same palette. Deck uses native editable PPT shapes and Noto Sans CJK SC (install font locally if needed; no font distributed). White grouped surfaces, restrained blue accent, semantic sentiment palette and explicit value labels, visible keyboard focus and responsive layouts. Client dashboard excludes review queue; review workbench is internal. Both contain original posts, so share only where authorized. Historical analysis only; drafts do not update commercial metrics automatically.

Build from engine: `PYTHONPATH=src python examples/build_tu_design.py` (PowerShell: `$env:PYTHONPATH='src'; python examples/build_tu_design.py` or install editable package), then `npm install` and `node examples/build_tu_deck.js`. Outputs: outputs_tu8/TU_Dashboard.html, TU_Workbench.html, TU_Deck.pptx, deck_data.json. No API needed for this build; requires existing local business assets. Current deck uses case-specific narrative and three verified text excerpts, not a generic layout engine.
