-- schema.sql: tables, constraints, indexes and triggers for the UPI fraud analytics database
PRAGMA foreign_keys = ON;

CREATE TABLE customers (
    customer_id  INTEGER PRIMARY KEY,
    full_name    TEXT NOT NULL,
    city         TEXT NOT NULL,
    kyc_level    TEXT NOT NULL CHECK (kyc_level IN ('min', 'full')),
    signup_date  TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'blocked'))
);

CREATE TABLE devices (
    device_id    TEXT PRIMARY KEY,
    customer_id  INTEGER NOT NULL REFERENCES customers (customer_id),
    first_seen   TEXT NOT NULL                       -- when this phone was first used
);

CREATE TABLE payees (
    payee_id     INTEGER PRIMARY KEY,
    upi_id       TEXT NOT NULL UNIQUE,
    payee_type   TEXT NOT NULL CHECK (payee_type IN ('person', 'merchant'))
);

CREATE TABLE transactions (
    txn_id       INTEGER PRIMARY KEY,
    txn_ts       TEXT NOT NULL,                      -- 'YYYY-MM-DD HH:MM:SS'
    customer_id  INTEGER NOT NULL REFERENCES customers (customer_id),
    payee_id     INTEGER NOT NULL REFERENCES payees (payee_id),
    device_id    TEXT NOT NULL REFERENCES devices (device_id),
    amount       REAL NOT NULL CHECK (amount > 0),
    is_fraud     INTEGER NOT NULL DEFAULT 0 CHECK (is_fraud IN (0, 1))   -- the answer key, used only to evaluate rules
);

CREATE TABLE blocklist (                             -- receivers confirmed as fraud by the fraud team
    payee_id     INTEGER PRIMARY KEY REFERENCES payees (payee_id),
    reason       TEXT NOT NULL,
    added_at     TEXT NOT NULL
);

CREATE TABLE audit_log (                             -- filled automatically by triggers
    log_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    table_name   TEXT NOT NULL,
    record_id    INTEGER NOT NULL,
    action       TEXT NOT NULL,
    old_value    TEXT,
    new_value    TEXT,
    changed_at   TEXT NOT NULL
);

-- Indexes: the rules look up "this customer's recent payments" and "this payee's recent senders"
CREATE INDEX idx_txn_customer_ts ON transactions (customer_id, txn_ts);
CREATE INDEX idx_txn_payee_ts    ON transactions (payee_id, txn_ts);
CREATE INDEX idx_txn_ts          ON transactions (txn_ts);
CREATE INDEX idx_txn_device      ON transactions (device_id);

-- Trigger 1: a blocked customer cannot make a payment
CREATE TRIGGER trg_block_customer_txn
BEFORE INSERT ON transactions
WHEN (SELECT status FROM customers WHERE customer_id = NEW.customer_id) = 'blocked'
BEGIN
    SELECT RAISE(ABORT, 'Customer is blocked: payment rejected');
END;

-- Trigger 2: every change of a customer's status is written to the audit log
CREATE TRIGGER trg_audit_customer_status
AFTER UPDATE OF status ON customers
WHEN OLD.status <> NEW.status
BEGIN
    INSERT INTO audit_log (table_name, record_id, action, old_value, new_value, changed_at)
    VALUES ('customers', NEW.customer_id, 'STATUS_CHANGE', OLD.status, NEW.status, datetime('now'));
END;

-- Trigger 3: every blocklist addition is audited
CREATE TRIGGER trg_audit_blocklist
AFTER INSERT ON blocklist
BEGIN
    INSERT INTO audit_log (table_name, record_id, action, old_value, new_value, changed_at)
    VALUES ('blocklist', NEW.payee_id, 'BLOCKLIST_ADD', NULL, NEW.reason, datetime('now'));
END;
