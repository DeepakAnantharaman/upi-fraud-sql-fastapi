-- 04_rules_evaluation.sql: how good are the rules in sql/views.sql? We compare decisions with the answer key (is_fraud)

-- name: decisions_vs_truth
SELECT decision, COUNT(*) AS payments, SUM(is_fraud = 1) AS really_fraud, SUM(is_fraud = 0) AS genuine
FROM v_decisions GROUP BY decision ORDER BY CASE decision WHEN 'DECLINE' THEN 1 WHEN 'STEP_UP' THEN 2 ELSE 3 END;

-- name: precision_recall
-- Flagged = DECLINE or STEP_UP.  precision = flagged that are truly fraud.  recall = frauds that we flagged.
WITH m AS (
    SELECT SUM(is_fraud = 1 AND decision <> 'APPROVE') AS tp, SUM(is_fraud = 0 AND decision <> 'APPROVE') AS fp,
           SUM(is_fraud = 1 AND decision = 'APPROVE')  AS fn, SUM(is_fraud = 0 AND decision = 'APPROVE')  AS tn
    FROM v_decisions
)
SELECT tp AS caught_fraud, fp AS false_alarms, fn AS missed_fraud, tn AS correctly_approved,
       ROUND(100.0 * tp / (tp + fp), 1) AS precision_pct, ROUND(100.0 * tp / (tp + fn), 1) AS recall_pct,
       ROUND(100.0 * fp / (fp + tn), 2) AS false_alarm_rate_pct
FROM m;

-- name: rule_hits
-- How much work does each rule do on its own?
SELECT 'new device + big amount' AS rule, SUM(r_new_device) AS hits, SUM(r_new_device * is_fraud) AS fraud_hits FROM v_decisions
UNION ALL SELECT 'night + new receiver + big amount', SUM(r_night_new_payee), SUM(r_night_new_payee * is_fraud) FROM v_decisions
UNION ALL SELECT '3+ payments in 10 minutes', SUM(r_velocity), SUM(r_velocity * is_fraud) FROM v_decisions
UNION ALL SELECT 'amount 5x usual', SUM(r_amount_spike), SUM(r_amount_spike * is_fraud) FROM v_decisions
UNION ALL SELECT 'mule person account (6+ senders)', SUM(r_mule_payee), SUM(r_mule_payee * is_fraud) FROM v_decisions
UNION ALL SELECT 'blocklisted receiver', SUM(r_blocklisted), SUM(r_blocklisted * is_fraud) FROM v_decisions;

-- name: missed_fraud_sample
SELECT txn_id, txn_ts, customer_id, payee_id, amount, risk_score, payee_senders_7d, device_age_hours
FROM v_decisions WHERE is_fraud = 1 AND decision = 'APPROVE' ORDER BY amount DESC LIMIT 8;

-- name: false_alarm_sample
SELECT txn_id, txn_ts, customer_id, amount, risk_score, decision, hour_of_day, first_time_payee, amount_vs_avg
FROM v_decisions WHERE is_fraud = 0 AND decision <> 'APPROVE' ORDER BY risk_score DESC, amount DESC LIMIT 8;
