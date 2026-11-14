-- =====================================================================
-- Portfolio 1: Relational schema for AfriPay Microfinance Bank (simulated)
-- Engine: SQLite 3.45 (run with Python's sqlite3 module); types are kept
-- ANSI-friendly so the script ports to PostgreSQL with minor changes
-- (INTEGER PRIMARY KEY -> GENERATED ... AS IDENTITY, TEXT -> VARCHAR).
-- =====================================================================
PRAGMA foreign_keys = ON;

CREATE TABLE branch (
    branch_id   INTEGER PRIMARY KEY,
    branch_name TEXT NOT NULL UNIQUE,
    city        TEXT NOT NULL,
    state       TEXT NOT NULL
);

CREATE TABLE customer (
    customer_id INTEGER PRIMARY KEY,
    full_name   TEXT NOT NULL,
    email       TEXT NOT NULL UNIQUE,
    phone       TEXT NOT NULL UNIQUE,
    bvn         TEXT NOT NULL UNIQUE CHECK (length(bvn) = 11),   -- national ID
    branch_id   INTEGER NOT NULL REFERENCES branch(branch_id),
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE account (
    account_id     INTEGER PRIMARY KEY,
    account_number TEXT NOT NULL UNIQUE CHECK (length(account_number) = 10),
    customer_id    INTEGER NOT NULL REFERENCES customer(customer_id),
    account_type   TEXT NOT NULL CHECK (account_type IN ('SAVINGS','CURRENT')),
    -- money stored as integer kobo to avoid floating point rounding errors
    balance_kobo   INTEGER NOT NULL DEFAULT 0 CHECK (balance_kobo >= 0),
    status         TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','FROZEN','CLOSED')),
    opened_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

-- A transfer is the business event (one row per customer-initiated transfer)
CREATE TABLE transfer (
    transfer_id     INTEGER PRIMARY KEY,
    from_account_id INTEGER NOT NULL REFERENCES account(account_id),
    to_account_id   INTEGER NOT NULL REFERENCES account(account_id),
    amount_kobo     INTEGER NOT NULL CHECK (amount_kobo > 0),
    status          TEXT NOT NULL DEFAULT 'PENDING'
                    CHECK (status IN ('PENDING','COMPLETED','FAILED','REVERSED')),
    reference       TEXT NOT NULL UNIQUE,         -- idempotency key
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    CHECK (from_account_id <> to_account_id)
);

-- The ledger: one row per balance movement (a transfer produces 2 rows)
CREATE TABLE txn_ledger (
    txn_id             INTEGER PRIMARY KEY,
    account_id         INTEGER NOT NULL REFERENCES account(account_id),
    transfer_id        INTEGER REFERENCES transfer(transfer_id),  -- NULL for cash deposits/withdrawals
    txn_type           TEXT NOT NULL CHECK (txn_type IN ('DEPOSIT','WITHDRAWAL','TRANSFER_OUT','TRANSFER_IN','REVERSAL')),
    amount_kobo        INTEGER NOT NULL CHECK (amount_kobo > 0),
    balance_after_kobo INTEGER NOT NULL CHECK (balance_after_kobo >= 0),
    created_at         TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE audit_log (
    audit_id   INTEGER PRIMARY KEY,
    account_id INTEGER NOT NULL REFERENCES account(account_id),
    event      TEXT NOT NULL,
    detail     TEXT,
    logged_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Baseline indexes only (FKs used by joins). Portfolio 2 adds/measures the rest.
-- Deliberately NOT indexed here so Portfolio 2 can show before/after evidence.
