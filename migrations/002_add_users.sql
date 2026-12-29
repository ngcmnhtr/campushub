-- Add login accounts to a database created before the users table existed.
-- New databases created from schema.sql do not need this file.

BEGIN;

CREATE TABLE users (
    user_id SERIAL PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL
        CHECK (username <> '' AND username = lower(btrim(username))),
    password_hash TEXT NOT NULL,
    role VARCHAR(20) NOT NULL
        CHECK (role IN ('admin', 'viewer'))
);

COMMIT;
