-- Reminders demo app schema
-- Data classification:
--   users.username       -> internal identifier (low sensitivity)
--   users.password_hash  -> AUTH secret (pbkdf2:sha256, salted)
--   reminders.text       -> user-generated, treat as confidential
--   reminders.remind_at  -> low sensitivity
--   reminders.tag        -> low sensitivity
-- Retention: reminders are deleted on cascade with the owning user.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS reminders (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL,
    text       TEXT    NOT NULL,
    remind_at  TIMESTAMP NULL,
    tag        TEXT    NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_reminders_user       ON reminders(user_id);
CREATE INDEX IF NOT EXISTS idx_reminders_user_tag   ON reminders(user_id, tag);
CREATE INDEX IF NOT EXISTS idx_reminders_user_date  ON reminders(user_id, remind_at);
