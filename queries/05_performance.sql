-- 05_performance.sql: do the indexes help? EXPLAIN QUERY PLAN shows how SQLite will run a query.
-- Both plans below run the SAME query, so the only difference is whether the index is allowed.

-- name: plan_with_index
-- Should say SEARCH ... USING INDEX idx_txn_payee_ts (only the matching rows are read)
EXPLAIN QUERY PLAN
SELECT COUNT(DISTINCT customer_id) FROM transactions WHERE payee_id = 450 AND txn_ts >= '2026-11-10 00:00:00';

-- name: plan_without_index
-- NOT INDEXED forbids every index, so SQLite must SCAN the whole transactions table
EXPLAIN QUERY PLAN
SELECT COUNT(DISTINCT customer_id) FROM transactions NOT INDEXED WHERE payee_id = 450 AND txn_ts >= '2026-11-10 00:00:00';
