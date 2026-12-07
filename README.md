# Folioview — complete Full-stack app personal finance tracker example app

**Folioview** gives you two paths: self-host the Apache-2.0-licensed Full-stack app source as your own personal finance tracker, or [open it on cenius.ai](https://cenius.ai/marketplace/p/folioview?ref=gh&utm_campaign=folioview-webapp), describe the changes you want, and receive a new Folioview build with full rebrand rights. Folioview Investment Portfolio Tracker is a web-only, zero-external-dependency MVP built on Sanic async Python and SQLite, with email/password accounts, a seeded demo login, persisted accounts/assets/activities/price…. Everything ships in this repo — no paywall, no hidden features, no separate Folioview download.


[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE) ![Stack](https://img.shields.io/badge/Stack-Full--stack%20app-3b82f6) [![Built with cenius.ai](https://img.shields.io/badge/Built%20with-cenius.ai-8b5cf6)](https://cenius.ai)

[![Open in cenius.ai](https://img.shields.io/badge/▶%20Open%20%26%20edit%20in-cenius.ai-8b5cf6?style=for-the-badge)](https://cenius.ai/marketplace/p/folioview?ref=gh&utm_campaign=folioview-webapp)

> **▶ [Open & edit in cenius.ai](https://cenius.ai/marketplace/p/folioview?ref=gh&utm_campaign=folioview-webapp)** — one click to an editable workspace: describe changes in plain English, get an instant preview, one-click deploy and host. Modifications made on the platform come with full rebrand & relicense rights.

_Local clone? See [Quick start](#quick-start) below. cenius.ai is the zero-setup path._

## Demo

![Folioview — personal finance tracker](.github/media/poster.png)

![Folioview demo — personal finance tracker built with Full-stack app](.github/media/hero_flagship.gif)

▶ **[Watch the full demo video](https://cenius.ai/marketplace/p/folioview?ref=gh&utm_campaign=folioview-webapp)** — the complete walkthrough, playing on the project's cenius.ai page · [MP4 file](.github/media/demo.mp4)

## Screenshots

<img src=".github/media/shot-1.png" width="32%" alt="Folioview personal finance tracker screenshot 1"/> <img src=".github/media/shot-2.png" width="32%" alt="Folioview personal finance tracker screenshot 2"/> <img src=".github/media/shot-3.png" width="32%" alt="Folioview personal finance tracker screenshot 3"/>

## Quick start

```bash
./install.sh   # installs dependencies + seeds demo data
```

See [`INSTALL.md`](INSTALL.md) for full setup and usage instructions.

## Features

- Email/password accounts and sessions
- Dashboard portfolio overview and performance chart
- Holdings grouped by asset class and account
- Buy, sell, and dividend activity CRUD with fees
- Allocation breakdown by sector and currency
- Editable price-per-symbol table
- Seeded demo portfolio and zero-config bootstrap

## Architecture

The repository contains 64 files of Full-stack app source, organised under `data/`, `folioview/`, `scripts/`, `static/`, `templates/`, `tests/`. `install.sh` provisions dependencies and seeds demo data so the app starts with something real to explore. See [`INSTALL.md`](INSTALL.md) for complete setup instructions.

## Usage guide

A tour of what the running app does, screen by screen. Start the server with
`python3 app.py` and sign in as `cenius@cenius.ai` / `cenius`.

### 1. Sign in

`/login` — the card shows the demo credentials and two ways in: **Use demo
credentials** fills the fields, **One-click demo sign in** posts them straight away.
The `Show` / `Hide` control toggles password masking. A wrong email and a wrong
password both return the same message, so the form never reveals which accounts
exist. After signing in you land on `/dashboard`; signed-out visitors are redirected
to this page with the originally requested route remembered.

### 2. Read the dashboard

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

### 3. Inspect holdings

_Full guide: [`USAGE.md`](USAGE.md)_

## FAQ

### How do I run Folioview on my own server?

It runs entirely on your own machine. Clone, run `./install.sh`, and follow [`INSTALL.md`](INSTALL.md) — the whole stack is in this repo, no external dependencies required.

### Can I remove the Folioview name and use my own?

Yes. The MIT license lets you remove the original branding and ship under your own name. For a guided approach, [remix it on cenius.ai](https://cenius.ai/marketplace/p/folioview?ref=gh&utm_campaign=folioview-webapp): you get a fresh build with full rebrand and relicense rights.

### What if I want to add features to Folioview without coding?

Yes — [load it on cenius.ai](https://cenius.ai/marketplace/p/folioview?ref=gh&utm_campaign=folioview-webapp), describe the change in plain English, and you get back a fresh build with your modification applied.

### How is Folioview built technically?

Full-stack app end-to-end. Every file you need to run the app is here in this repository — code, configuration, seed data. Highlights include editable price-per-symbol table.

### Is Folioview free for commercial use?

Yes — it ships under the Apache-2.0 license, which permits commercial use, modification and redistribution. The full text is in [LICENSE](LICENSE).

## License & rebranding

Released under the [Apache License 2.0](LICENSE) (© 2026 Cenius AI) — free for personal and commercial use. The Cenius name/logo are trademarks (see NOTICE).

**Need a customized version?** [Remix this app on cenius.ai](https://cenius.ai/marketplace/p/folioview?ref=gh&utm_campaign=folioview-webapp) — modifications made on the platform come with **full rebrand & relicense rights** over your derivative.

## Built with cenius.ai

This entire application — code, design, seeded demo data — was generated on **[cenius.ai](https://cenius.ai)** from a plain-English description.

- 🚀 [Build your own app on cenius.ai](https://cenius.ai)
- 🎛️ [Remix Folioview on the marketplace](https://cenius.ai/marketplace/p/folioview?ref=gh&utm_campaign=folioview-webapp) — open it in a workspace, prompt for changes, and ship your own version.

More open-source apps: [the Cenius-ai catalog](https://github.com/Cenius-ai) · [showcase index](https://github.com/Cenius-ai/showcase)
