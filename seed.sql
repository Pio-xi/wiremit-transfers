INSERT INTO customers (id, name) VALUES
    (1, 'Demo Customer A'),
    (2, 'Demo Customer B'),
    (3, 'Demo Customer C');

INSERT INTO recipients (id, customer_id, name) VALUES
    (1, 1, 'Demo Recipient A'),
    (2, 1, 'Demo Recipient B'),
    (3, 2, 'Demo Recipient C'),
    (4, 3, 'Demo Recipient D');

INSERT INTO transfers (
    customer_id, recipient_id, amount_cents, fee_cents, total_cents, status, created_at
) VALUES
    (1, 1,  1000,  200,   1200, 'PENDING',   strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    (1, 2,  5000,  200,   5200, 'PENDING',   strftime('%Y-%m-%dT%H:%M:%SZ', 'now', '-2 hours')),
    (1, 1,  6667,  200,   6867, 'PAID',      strftime('%Y-%m-%dT%H:%M:%SZ', 'now', '-1 day')),
    (1, 2, 10000,  300,  10300, 'FAILED',    strftime('%Y-%m-%dT%H:%M:%SZ', 'now', '-2 days')),
    (1, 2,  7500,  225,   7725, 'CANCELLED', strftime('%Y-%m-%dT%H:%M:%SZ', 'now', '-3 days')),
    (2, 3, 20000,  600,  20600, 'PAID',      strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    (2, 3,  6717,  202,   6919, 'PAID',      strftime('%Y-%m-%dT%H:%M:%SZ', 'now', '-16 hours')),
    (2, 3, 30000,  900,  30900, 'FAILED',    strftime('%Y-%m-%dT%H:%M:%SZ', 'now', '-4 days')),
    (2, 3,  1500,  200,   1700, 'PENDING',   strftime('%Y-%m-%dT%H:%M:%SZ', 'now', '-5 days')),
    (2, 3, 100000, 3000, 103000, 'CANCELLED', strftime('%Y-%m-%dT%H:%M:%SZ', 'now', '-40 days'));
