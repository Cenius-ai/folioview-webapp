# Smoke checklist (manual, browser)

Run `bash scripts/smoke.sh` for the automated HTTP version of this list. The manual
pass below covers what HTTP cannot see.

## Setup

1. `python3 -m folioview.seed`
2. `python3 app.py`
3. Visit <http://localhost:8000> — you land on `/login`.

## Checks

| # | Step | Expected |
| --- | --- | --- |
| 1 | Click **Use demo credentials** | Email and password fields fill; focus moves to Sign in |
| 2 | Click **Show** | Password becomes readable; button flips to **Hide** |
| 3 | Sign in with a wrong password | One banner: "Email or password is incorrect."; no hint that the email exists |
| 4 | Sign in as `cenius@cenius.ai` / `cenius` | Redirect to `/dashboard` with seeded values, chart and allocation |
| 5 | Hover the chart | Tooltip shows the date and USD portfolio value |
| 6 | Toggle **Currency** in Allocation | Donut and legend show USD, EUR and GBP converted to USD |
| 7 | Open `/holdings` | Groups by asset class and by account; clicking a header collapses/expands |
| 8 | Click a symbol | Detail page: price, FX, positions per account, activity history |
| 9 | Open `/activities/new`, save a BUY of 5 @ 230, fee 1 | Redirect to the ledger; the row is at the top |
| 10 | Reload `/holdings` | The position grew by 5 shares |
| 11 | Submit a SELL larger than the position | Inline quantity error; no row added |
| 12 | Edit that activity's fee, save | Ledger shows the new fee |
| 13 | Delete it (confirm) | Row disappears; holdings return to the previous quantity |
| 14 | Open `/prices`, set AAPL price to 300, save | Row updates; reload `/dashboard` → value changed |
| 15 | Enter `-5` as a price | Inline error; the stored price is unchanged |
| 16 | Sign out | Back to `/login`; `/dashboard` redirects to login |
| 17 | Set the viewport to 390 px wide | No horizontal page scroll; tables stack as label/value cards; nav wraps |
| 18 | Open the browser console on every screen | No errors, no failed asset requests |
| 19 | Block all non-loopback traffic and reload | Styles, fonts, icons and charts still render (everything is self-hosted) |
| 20 | Register a new account | Signed in, dashboard shows the empty-state prompt, two accounts exist |
