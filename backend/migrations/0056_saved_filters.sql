-- Gespeicherte Filter für Listenansichten (Geräte, Kabel): persönlich oder von Administratoren für alle freigegeben
CREATE TABLE IF NOT EXISTS saved_filters (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    view       TEXT    NOT NULL,                      -- devices | cables
    name       TEXT    NOT NULL,
    params     TEXT    NOT NULL DEFAULT '{}',         -- JSON: die Filterwerte der Ansicht
    owner      TEXT    NOT NULL,
    shared     INTEGER NOT NULL DEFAULT 0,
    created_at REAL    NOT NULL,
    UNIQUE (view, owner, name)
);
CREATE INDEX IF NOT EXISTS idx_saved_filters_view ON saved_filters(view, shared);
