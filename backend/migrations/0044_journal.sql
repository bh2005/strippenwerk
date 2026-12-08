-- Journal (wie NetBox): Einträge mit Art (info/success/warning/danger) an Geräten, Locations und Kabeln; bleiben über die Lebensdauer des Objekts erhalten
CREATE TABLE IF NOT EXISTS journal_entries (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    object_type TEXT    NOT NULL,                     -- device | location | cable
    object_id   INTEGER NOT NULL,
    kind        TEXT    NOT NULL DEFAULT 'info',      -- info | success | warning | danger
    comment     TEXT    NOT NULL,
    created_by  TEXT    NOT NULL DEFAULT '',
    created_at  REAL    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_journal_object ON journal_entries(object_type, object_id, created_at);
