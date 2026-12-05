PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT NOT NULL UNIQUE,
    display_name  TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    password_salt TEXT NOT NULL,
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);

CREATE TABLE IF NOT EXISTS accounts (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name       TEXT NOT NULL,
    type       TEXT NOT NULL,
    currency   TEXT NOT NULL DEFAULT 'USD',
    created_at TEXT NOT NULL,
    UNIQUE (user_id, name)
);

CREATE TABLE IF NOT EXISTS assets (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol        TEXT NOT NULL UNIQUE,
    name          TEXT NOT NULL,
    asset_class   TEXT NOT NULL CHECK (asset_class IN ('Stock', 'ETF', 'Bond')),
    sector        TEXT NOT NULL,
    currency      TEXT NOT NULL,
    current_price REAL NOT NULL CHECK (current_price > 0),
    fx_to_usd     REAL NOT NULL DEFAULT 1.0 CHECK (fx_to_usd > 0),
    updated_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS price_snapshots (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_id      INTEGER NOT NULL REFERENCES assets(id) ON DELETE CASCADE,
    snapshot_date TEXT NOT NULL,
    price         REAL NOT NULL,
    fx_to_usd     REAL NOT NULL,
    UNIQUE (asset_id, snapshot_date)
);

CREATE TABLE IF NOT EXISTS activities (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    asset_id   INTEGER NOT NULL REFERENCES assets(id),
    type       TEXT NOT NULL CHECK (type IN ('BUY', 'SELL', 'DIVIDEND')),
    trade_date TEXT NOT NULL,
    quantity   REAL NOT NULL CHECK (quantity > 0),
    unit_price REAL NOT NULL CHECK (unit_price > 0),
    fee        REAL NOT NULL DEFAULT 0 CHECK (fee >= 0),
    note       TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_activities_user ON activities(user_id, trade_date DESC);
CREATE INDEX IF NOT EXISTS idx_activities_asset ON activities(asset_id);
