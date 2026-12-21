---
name: dark-ui-standards
description: Use when building or restyling web apps, dashboards, or interactive HTML tools, including standalone single-file HTML tools.
---

# Dark UI standards

New web apps, dashboards, and interactive HTML tools default to a clean modern dark theme, high-contrast type, and a layout that works on a phone and a desktop. Use real data wherever the product already has it.

## When to use

- New web apps, dashboards, admin screens, and interactive HTML tools
- Restyles the user asked for
- Standalone single-file HTML tools

Keep an existing product’s established look (for example the current budget site in `docs/`) unless the task asks to restyle it.

## Visual rules

1. Default palette: near-black background (`#0b0f14`–`#121820`), raised surfaces a step lighter, off-white text, muted secondary text that still meets contrast, one accent colour for primary actions.
2. Typography: readable size (16px body), clear hierarchy, sufficient line-height. Body text contrast at least WCAG AA against its background.
3. Layout: responsive from ~360px to desktop. No horizontal scroll on the main view. Tap targets large enough for touch. Visible focus states.
4. Data: if real figures, names, or samples exist, render those. Do not fill the UI with lorem ipsum, “Card title”, or fake metrics when real data is available.
5. Empty, loading, and error states must be designed, not left blank.
6. Interactive controls need labels. Charts and status colours need a text equivalent.

## Standalone single-file HTML tools

Use this path only when the deliverable is a standalone single-file HTML tool:

- One `.html` file. CSS and JavaScript live in that file. No bundler, no ES modules, no `import`.
- JavaScript is strict ES5: `var`, `function`, no arrow functions, no `let`/`const`, no template literals, no classes, no `async`/`await`.
- Works when opened as a local file where the task allows it.
- Same dark theme, contrast, and responsive rules as above.

Multi-file apps in this repo (`docs/`, `scripts/build_site.py`) keep their existing module setup. Do not rewrite them as ES5 unless the task asks for a standalone HTML tool.

## Done when

- Dark theme is the default for new UI work
- Layout holds at mobile and desktop widths
- Real data is shown where it exists
- Single-file tools are one HTML file and ES5 only
