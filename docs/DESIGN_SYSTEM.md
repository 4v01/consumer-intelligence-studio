# Cross-platform design system — Apple HIG inspired

References (accessed 2026-11-24):
- https://developer.apple.com/design/human-interface-guidelines/charts — data-first hierarchy, meaningful color, concise axes/annotations and alternative labels.
- https://developer.apple.com/design/human-interface-guidelines/layout — adaptable layout, margins and grouping.
- https://developer.apple.com/design/human-interface-guidelines/typography — consistent type hierarchy.
- https://developer.apple.com/design/human-interface-guidelines/color — consistent semantic color.
- https://developer.apple.com/design/resources/ and https://developer.apple.com/design/human-interface-guidelines/sf-symbols — official design resources have usage restrictions; do not assume public download is unrestricted reuse.

This is an independent cross-platform report, not an Apple product. Use original CSS, HTML, native PPT geometry, text and system font fallbacks; no bundled Apple fonts, SF Symbols, device frames or Apple trademark assets. The design references principles rather than copying official resources. No claim of native Swift Charts or full accessibility compliance.

## Current Studio

The shared palette is in `engine/examples/web/tokens.json`. Edit `shell.html`, `studio.css`, `dashboard.js`, `review.js` and `composer.js` under `engine/examples/web/studio`. Run `python examples/build_studio.py` from engine and open the result in delivery. The browser acceptance script exercises keyboard dismissal, report scope and mobile navigation.
