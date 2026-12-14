---
name: expense-ledger-builder
description: Build local-first personal expense tracking web apps with analytics, CSV import/export, and GitHub Pages deployment.
---

# Expense Ledger Builder

Create a polished, self-contained Chinese personal bookkeeping app that can be hosted as static files.

## Workflow

1. Read [references/application-spec.md](references/application-spec.md) before implementation or review.
2. If the user has not specified otherwise, use the approved defaults in the reference: CNY, Chinese UI, browser storage, no account or backend, and GitHub Pages deployment.
3. Build a small static application with no required build step. Keep source files directly deployable from the repository root.
4. Implement the required data model, CRUD flow, filters, summaries, charts, local persistence, and CSV round trip.
5. Verify the acceptance checklist in the reference, including calculations, refresh persistence, import validation, keyboard access, and narrow-screen layout.
6. Deploy only when the user asks and has provided the repository or authorized access. Never infer production deployment from a build request.

## Product constraints

- Keep financial data on the user's device. Do not imply cloud synchronization or backup.
- Store transaction amounts in integer minor units and dates as local ISO dates (`YYYY-MM-DD`) to avoid floating-point and timezone errors.
- Use semantic form labels, visible focus states, non-color status cues, and accessible chart alternatives.
- Protect imported and stored data: validate every imported row, do not silently discard valid rows, and ask before destructive bulk actions.
- Render user-provided notes and categories with text nodes rather than raw HTML.
- Do not ship credentials, analytics trackers, or network calls other than static asset delivery.

## Chart guidance

Use Chart.js 4.4.1 UMD for the two required charts. Keep the chart's legend available as HTML, add `role="img"` and a descriptive `aria-label` to every canvas, and provide a nearby text or table fallback. Show key values without requiring hover.

## Delivery

When implementation is complete, provide the entry file, test results, and the exact local run command. For GitHub Pages, explain the selected branch/folder if deployment settings require user action.
