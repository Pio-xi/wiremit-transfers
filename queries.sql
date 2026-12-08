-- A. Pending transfers older than one hour (UTC).
SELECT t.id AS transfer_id, c.name AS customer_name, r.name AS recipient_name,
       printf('%d.%02d', t.amount_cents / 100, t.amount_cents % 100) AS amount_usd,
       t.created_at
FROM transfers AS t
JOIN customers AS c ON c.id = t.customer_id
JOIN recipients AS r ON r.id = t.recipient_id AND r.customer_id = t.customer_id
WHERE t.status = 'PENDING'
  AND t.created_at < strftime('%Y-%m-%dT%H:%M:%SZ', 'now', '-1 hour')
ORDER BY t.created_at, t.id;

-- B. Amounts and fees for transfers created this UTC month, across all statuses.
WITH monthly_totals AS (
    SELECT c.id AS customer_id, c.name AS customer_name,
           sum(t.amount_cents) AS amount_cents, sum(t.fee_cents) AS fee_cents
    FROM transfers AS t
    JOIN customers AS c ON c.id = t.customer_id
    WHERE t.created_at >= strftime('%Y-%m-%dT%H:%M:%SZ', 'now', 'start of month')
      AND t.created_at < strftime('%Y-%m-%dT%H:%M:%SZ', 'now', 'start of month', '+1 month')
    GROUP BY c.id, c.name
)
SELECT customer_id, customer_name,
       printf('%d.%02d', amount_cents / 100, amount_cents % 100) AS total_amount_usd,
       printf('%d.%02d', fee_cents / 100, fee_cents % 100) AS total_fees_usd
FROM monthly_totals
ORDER BY amount_cents DESC, customer_id;

-- C. Customers who have never created a transfer.
SELECT c.id AS customer_id, c.name AS customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1 FROM transfers AS t WHERE t.customer_id = c.id
)
ORDER BY c.id;
