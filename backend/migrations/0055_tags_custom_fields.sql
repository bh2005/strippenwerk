-- Tags und eigene Felder (wie NetBox): frei vergebbare Schlagwörter und vom Administrator definierte Zusatzfelder an Geräten, Locations und Kabeln
CREATE TABLE IF NOT EXISTS tags (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    name  TEXT NOT NULL UNIQUE COLLATE NOCASE,
    color TEXT NOT NULL DEFAULT '#00594f',
    note  TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS tag_assignments (
    tag_id      INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    object_type TEXT    NOT NULL,                     -- device | location | cable
    object_id   INTEGER NOT NULL,
    PRIMARY KEY (tag_id, object_type, object_id)
);
CREATE INDEX IF NOT EXISTS idx_tag_assign_object ON tag_assignments(object_type, object_id);

CREATE TABLE IF NOT EXISTS custom_fields (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    key        TEXT NOT NULL UNIQUE,                  -- technischer Name, a-z 0-9 _
    label      TEXT NOT NULL,
    field_type TEXT NOT NULL DEFAULT 'text',          -- text | number | bool | date | select
    options    TEXT NOT NULL DEFAULT '[]',            -- JSON-Liste, nur bei select
    applies_to TEXT NOT NULL DEFAULT '["device","location","cable"]',   -- JSON-Liste der Objektarten
    sort       INTEGER NOT NULL DEFAULT 0,
    note       TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS custom_field_values (
    field_id    INTEGER NOT NULL REFERENCES custom_fields(id) ON DELETE CASCADE,
    object_type TEXT    NOT NULL,
    object_id   INTEGER NOT NULL,
    value       TEXT    NOT NULL,
    PRIMARY KEY (field_id, object_type, object_id)
);
CREATE INDEX IF NOT EXISTS idx_cf_values_object ON custom_field_values(object_type, object_id);
