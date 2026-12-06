INSERT INTO accounts (account_id, balance)
VALUES
    ('A', 1000),
    ('B', 1000),
    ('C', 1000)
ON CONFLICT (account_id) DO UPDATE
SET balance = EXCLUDED.balance;
