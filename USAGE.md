# Using Folioview

A tour of what the running app does, screen by screen. Start the server with
`python3 app.py` and sign in as `cenius@cenius.ai` / `cenius`.

## 1. Sign in

`/login` — the card shows the demo credentials and two ways in: **Use demo
credentials** fills the fields, **One-click demo sign in** posts them straight away.
The `Show` / `Hide` control toggles password masking. A wrong email and a wrong
password both return the same message, so the form never reveals which accounts
exist. After signing in you land on `/dashboard`; signed-out visitors are redirected
to this page with the originally requested route remembered.

## 2. Read the dashboard

`/dashboard`

- The inverted (light) block leads with **net portfolio value in USD** in oversized
  type, with invested cost and unrealised gain/loss underneath.
- The rail carries the 90-day change badge, account/holding/symbol counts, and a
  pointer to the Prices screen that drives every valuation.
- **Value over the last 90 days** draws market value (solid) against invested cost
  (dashed) from persisted price snapshots. Hover or tap to read an exact date and
  USD value.
- **Allocation** shows a donut plus a legend; the `Sector` / `Currency` switch
  swaps both to the currency breakdown, USD-converted through each symbol's FX rate.
- **Recent activity** lists the newest six ledger entries with their cash impact.

A brand-new account sees an empty state that invites the first activity instead of
empty charts.

## 3. Inspect holdings

`/holdings` — a totals strip, then positions grouped **by asset class** and again
**by account**. Click any group header to expand or collapse it. Columns: quantity,
average cost (in the symbol's currency), current price, market value in USD,
gain/loss with percentage, and portfolio weight.

`/holdings/<id>` — a single symbol page: price, FX rate and updated time, positions
per account, and the full activity history for that symbol with a link to add
another.

## 4. Maintain the ledger

`/activities` — the whole ledger, newest first, with type pills, quantity, price,
fee and cash impact (already net of the fee). Each row has **Edit** and a **Delete**
control that expands an inline confirmation before anything is removed.

`/activities/new` — the transaction form:

1. Pick **Buy**, **Sell** or **Dividend**.
2. The trade date defaults to today; the account and symbol selects are pre-filled
   with the first option.
3. Enter quantity and unit price; leave fee blank for zero.
4. A live cash-impact line updates as you type (`Cash out: -$1,151.25 (fee $1.00
   included)`).
5. Save — you return to the ledger with a confirmation, and the dashboard,
   holdings and allocation already reflect the new entry.

Validation lives on the server and is mirrored by the form: empty quantity, a
negative fee, a future date, a missing account/symbol or **a sell larger than the
position** all come back as inline field errors with every value you typed still in
place. Dividends record income without changing the share count.

## 5. Set prices

`/prices` — one row per symbol: class, sector, currency, editable **Price** and
**FX to USD**, last-updated time, and a per-row Save button. Saving writes the
asset, upserts a snapshot for today's date, and revalues the dashboard, holdings and
allocation on the next load. Negative or non-numeric input is rejected inline and
the old price stays.

## 6. Create another account

`/register` — display name, email, password and confirmation. Registration signs you
in and creates **two portfolios** (Main Brokerage, Retirement Account) so the
activity form is usable immediately. That account starts with an empty ledger and
its own private data: activities are always scoped to the signed-in user.

## Keyboard and accessibility notes

- Skip link to the main region on every page.
- Every input has a real `<label>`; errors are linked with `aria-describedby` and
  flagged with `aria-invalid`.
- Holdings groups are native `<details>` elements, so they expand with the keyboard.
- The chart exposes an `aria-label` summarising the series, and every chart is
  paired with textual figures.
- `prefers-reduced-motion: reduce` disables the page reveal animation.
