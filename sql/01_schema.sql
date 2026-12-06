CREATE TABLE IF NOT EXISTS accounts (
    account_id CHAR(1) PRIMARY KEY,
    balance    INTEGER NOT NULL CHECK (balance >= 0)
);
