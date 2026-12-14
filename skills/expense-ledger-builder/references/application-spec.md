# Personal expense tracker specification

Use this specification when building or reviewing the generated application.

## Default scope

- Audience: one person recording daily income and expenses.
- Locale: Simplified Chinese; default currency CNY.
- Architecture: static HTML, CSS, and JavaScript; no framework, backend, login, cloud sync, or build step.
- Persistence: `localStorage`, with a versioned storage key and safe defaults for invalid or older data.
- Hosting: repository root on GitHub Pages.

## Transaction model

Each transaction contains:

| Field | Rule |
| --- | --- |
| `id` | Unique string generated locally |
| `type` | `income` or `expense` |
| `amountCents` | Positive integer |
| `category` | Non-empty predefined category appropriate to the type |
| `date` | Valid `YYYY-MM-DD` local date |
| `note` | Optional trimmed text, length-limited |

Use predefined categories with stable IDs. Keep labels separate from IDs so labels can change without migrating records.

## Required behavior

1. Add, edit, and delete transactions with clear validation messages.
2. Preserve data after refresh and handle unavailable or corrupted storage gracefully.
3. Sort the transaction list newest first and show date, type, category, note, and formatted amount.
4. Filter by month, type, category, and case-insensitive note keyword; provide a one-action reset.
5. Show income, expenses, net balance, and average daily expense for the active period.
6. Chart monthly income/expense trend and expense share by category. Do not draw empty charts; show a useful empty state instead.
7. Export the active data as UTF-8 CSV with a BOM for spreadsheet compatibility.
8. Import CSV with quoted-field support, row-level validation, duplicate handling, and a summary of accepted and rejected rows.
9. Offer optional sample data, but never overwrite existing records without confirmation.
10. Provide a confirm step before deleting one or all transactions.

## UX and accessibility

- Use a compact responsive dashboard that works at 360 px and desktop widths.
- Keep primary actions reachable without hover.
- Label every input; associate errors with their field; allow complete keyboard operation.
- Use restrained colors and clear contrast. Type and trend must be identifiable without color alone.
- Format currency and dates consistently; round only presentation values, never stored values.
- Include useful empty states and avoid fake statistics.

## Validation checklist

- Add income and expense records; edit and delete them; values remain correct after refresh.
- Boundary amounts and invalid dates are rejected without creating a record.
- Monthly filtering and every summary total agree with a manual calculation.
- Category chart totals equal filtered expenses; trend totals equal grouped records by month.
- CSV export followed by import preserves records, including commas, quotes, and line breaks in notes.
- Malformed CSV rows are reported and do not corrupt existing data.
- Narrow-screen layout, keyboard-only use, chart alternatives, and focus states pass manual checks.
- GitHub Pages serves the app without broken asset paths or console errors.
