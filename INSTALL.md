# Installing Folioview

Folioview is a single Python service. There is one package manager (pip, driven by
`requirements.txt`) and no frontend build step.

## Prerequisites

- **Python 3.11 or newer** (`python3 --version`)
- `pip` for that interpreter (`python3 -m pip --version`)
- SQLite support — bundled with Python; no separate package or server needed
- Nothing else. No Node, no database server, no API keys.

## Step 1 — install dependencies

```bash
python3 -m pip install --upgrade pip setuptools wheel
python3 -m pip install -r requirements.txt
```

Or run the bundled installer, which does the same and then seeds the database:

```bash
bash install.sh
```

`install.sh` installs dependencies, creates the schema, seeds the demo portfolio and
**exits**. It never starts the server.

## Step 2 — seed the demo data

This is its own step, and it is idempotent — running it twice creates nothing twice.

```bash
python3 -m folioview.seed
```

It prints how many users, symbols, snapshots and activities it created. The app also
self-heals on boot: if the database is empty when `python3 app.py` starts, the same
seed runs first.

Optional: copy the environment defaults. Every value already has an in-code default,
so this is only needed if you want to change the port or database location.

```bash
cp .env.example .env
```

## Step 3 — run in development

```bash
python3 app.py
```

The server binds `0.0.0.0:8000` (or `$PORT`) and prints
`Folioview listening on 0.0.0.0:8000`. Open <http://localhost:8000> and sign in with
the demo account:

| Email | Role | Password |
| --- | --- | --- |
| `cenius@cenius.ai` | Owner — full access to every screen | `cenius` |
| `demo@folioview.app` | Owner — the plan's demo portfolio | `demo1234` |

## Step 4 — verify

```bash
python3 -m pytest        # 26 end-to-end tests
bash scripts/smoke.sh    # HTTP smoke check against a throwaway database
```

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `PORT` | `8000` | HTTP port |
| `HOST` | `0.0.0.0` | Bind address |
| `DATABASE_PATH` | `./data/folioview.db` | SQLite file; the directory is created on boot |

Values are read from the environment first, then from an optional `.env` file in
the project root (existing environment variables always win).

## Troubleshooting

- **`Address already in use`** — something else holds the port; `PORT=8100 python3 app.py`.
- **`ModuleNotFoundError: sanic`** — step 1 was skipped or used a different interpreter.
- **Empty dashboard** — run `python3 -m folioview.seed`; it is safe on an existing database.
- **Reset everything** — stop the server and delete `data/folioview.db`, then seed again.
