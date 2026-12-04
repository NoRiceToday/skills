---
name: html-visuals
description: Shared look and picture blocks for generated HTML pages (base CSS, block catalogue, assembly script). Reference for other skills, not a workflow.
disable-model-invocation: true
---

# html-visuals

One place for what every generated HTML page shares: colours for light and dark mode, typography, the head card and the picture blocks. A skill that writes such a page keeps only its own layout in its template and points here.

- `base.css`: the shared CSS.
- `blocks.md`: rules for every picture and the block catalogue with snippets.
- `scripts/assemble.sh <template.html> <out.html>`: copies a template and inlines `base.css` at the line `/* @base */`, so the page stays a single file.

A change here changes every page built afterwards; render one page per consuming template in a browser before relying on it.
