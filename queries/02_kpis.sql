-- 02_kpis.sql: business numbers, using GROUP BY, window functions and ranking

-- name: daily_summary
-- Running total and 7-day moving average with window functions
WITH daily AS (
    SELECT date(txn_ts) AS day, COUNT(*) AS txns, ROUND(SUM(amount), 0) AS value, SUM(is_fraud) AS fraud_txns
    FROM transactions GROUP BY date(txn_ts)
)
SELECT day, txns, value, fraud_txns,
       ROUND(100.0 * fraud_txns / txns, 2) AS fraud_rate_pct,
       SUM(value) OVER (ORDER BY day) AS running_value,
       ROUND(AVG(txns) OVER (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 1) AS txns_7day_avg
FROM daily ORDER BY day;

-- name: fraud_by_hour
SELECT CAST(strftime('%H', txn_ts) AS INTEGER) AS hour_of_day, COUNT(*) AS txns, SUM(is_fraud) AS fraud_txns,
       ROUND(100.0 * SUM(is_fraud) / COUNT(*), 2) AS fraud_rate_pct
FROM transactions GROUP BY hour_of_day ORDER BY hour_of_day;

-- name: top_payees_by_value
-- RANK gives tied values the same rank
SELECT RANK() OVER (ORDER BY SUM(t.amount) DESC) AS value_rank, p.upi_id, p.payee_type,
       COUNT(*) AS txns, COUNT(DISTINCT t.customer_id) AS distinct_senders, ROUND(SUM(t.amount), 0) AS total_value
FROM transactions t JOIN payees p ON p.payee_id = t.payee_id
GROUP BY p.payee_id ORDER BY value_rank LIMIT 10;

-- name: top_spender_per_city
-- ROW_NUMBER + PARTITION BY: the best row inside each group
WITH spend AS (
    SELECT c.city, c.full_name, c.customer_id, ROUND(SUM(t.amount), 0) AS total_spend,
           ROW_NUMBER() OVER (PARTITION BY c.city ORDER BY SUM(t.amount) DESC) AS rn
    FROM customers c JOIN transactions t ON t.customer_id = c.customer_id
    WHERE t.is_fraud = 0 GROUP BY c.customer_id
)
SELECT city, full_name, customer_id, total_spend FROM spend WHERE rn = 1 ORDER BY total_spend DESC;

-- name: amount_deciles
-- NTILE splits payments into 10 equal-sized groups, from smallest to largest
WITH bucketed AS (SELECT amount, is_fraud, NTILE(10) OVER (ORDER BY amount) AS decile FROM transactions)
SELECT decile, MIN(amount) AS from_amount, MAX(amount) AS to_amount, COUNT(*) AS txns,
       ROUND(100.0 * SUM(is_fraud) / COUNT(*), 2) AS fraud_rate_pct
FROM bucketed GROUP BY decile ORDER BY decile;

-- name: shortest_gaps_between_payments
-- LAG looks at the previous row of the same customer
WITH gaps AS (
    SELECT customer_id, txn_ts, is_fraud,
           ROUND((julianday(txn_ts) - julianday(LAG(txn_ts) OVER (PARTITION BY customer_id ORDER BY txn_ts))) * 1440, 1) AS minutes_since_previous
    FROM transactions
)
SELECT customer_id, txn_ts, minutes_since_previous, is_fraud
FROM gaps WHERE minutes_since_previous IS NOT NULL ORDER BY minutes_since_previous, customer_id LIMIT 10;
