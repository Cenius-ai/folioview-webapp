#!/usr/bin/env bash
# Folioview installer: dependencies + schema + demo seed. It EXITS when done —
# the server is started separately (see "Run" in README.md).
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"

echo "==> Python: $($PYTHON --version)"
$PYTHON -m pip install --upgrade pip setuptools wheel
$PYTHON -m pip install -r requirements.txt

echo "==> Creating the SQLite schema and seeding demo data"
$PYTHON -m folioview.seed

echo "==> Import self-check"
$PYTHON -c "import app" && echo "    app imports cleanly"

cat <<'DONE'

Folioview is installed.
  Run:   python3 app.py            (binds 0.0.0.0:$PORT, default 8000)
  Demo:  cenius@cenius.ai / cenius
DONE
