-- Wartungs- und Prüffristen: Prüfpläne an Objekten (zunächst Geräte; Türen und Meldergruppen folgen) und Prüfprotokolle.
-- Die nächste Fälligkeit ergibt sich aus der letzten Prüfung plus Intervall, ohne Prüfung aus ``first_due``.
CREATE TABLE IF NOT EXISTS inspection_plans (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    object_type     TEXT    NOT NULL,                     -- device
    object_id       INTEGER NOT NULL,
    kind            TEXT    NOT NULL DEFAULT 'inspection', -- maintenance | inspection | expert
    title           TEXT    NOT NULL,
    interval_months INTEGER NOT NULL,                     -- 1 … 120
    standard        TEXT    NOT NULL DEFAULT '',          -- Grundlage, z. B. DIN 14675, VdS 2095, DGUV V3
    contractor      TEXT    NOT NULL DEFAULT '',          -- ausführende Firma / Prüfer
    first_due       TEXT,                                 -- JJJJ-MM-TT, Fälligkeit solange noch nie geprüft
    remind_days     INTEGER NOT NULL DEFAULT 30,          -- so viele Tage vorher gilt die Prüfung als „bald fällig“
    active          INTEGER NOT NULL DEFAULT 1,
    note            TEXT    NOT NULL DEFAULT '',
    created_by      TEXT    NOT NULL DEFAULT '',
    created_at      REAL    NOT NULL,
    updated_at      REAL    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_inspection_plans_object ON inspection_plans(object_type, object_id);

CREATE TABLE IF NOT EXISTS inspection_records (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id     INTEGER NOT NULL REFERENCES inspection_plans(id) ON DELETE CASCADE,
    done_on     TEXT    NOT NULL,                         -- JJJJ-MM-TT
    done_by     TEXT    NOT NULL DEFAULT '',              -- Prüfer / Firma
    result      TEXT    NOT NULL DEFAULT 'ok',            -- ok | defects | failed
    defects     TEXT    NOT NULL DEFAULT '',
    note        TEXT    NOT NULL DEFAULT '',
    created_by  TEXT    NOT NULL DEFAULT '',
    created_at  REAL    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_inspection_records_plan ON inspection_records(plan_id, done_on);

-- Mit dem Gerät verschwinden auch seine Prüfpläne (die Protokolle über ON DELETE CASCADE)
CREATE TRIGGER IF NOT EXISTS inspection_plans_device_del AFTER DELETE ON devices
BEGIN DELETE FROM inspection_plans WHERE object_type = 'device' AND object_id = OLD.id; END;
