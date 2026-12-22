-- Berichtsvorlagen: wiederkehrender Versand per E-Mail
ALTER TABLE report_templates ADD COLUMN schedule     TEXT    NOT NULL DEFAULT '';        -- '' | daily | weekly | monthly
ALTER TABLE report_templates ADD COLUMN send_time    TEXT    NOT NULL DEFAULT '06:00';   -- HH:MM (Serverzeit)
ALTER TABLE report_templates ADD COLUMN weekday      INTEGER NOT NULL DEFAULT 0;         -- 0 = Montag … 6 = Sonntag (weekly)
ALTER TABLE report_templates ADD COLUMN monthday     INTEGER NOT NULL DEFAULT 1;         -- 1–28 (monthly)
ALTER TABLE report_templates ADD COLUMN recipients   TEXT    NOT NULL DEFAULT '[]';      -- JSON-Liste von E-Mail-Adressen
ALTER TABLE report_templates ADD COLUMN last_sent_at REAL;
ALTER TABLE report_templates ADD COLUMN last_status  TEXT    NOT NULL DEFAULT '';
