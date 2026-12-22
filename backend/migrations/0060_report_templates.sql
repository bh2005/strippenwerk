-- Berichtsvorlagen: gespeicherte Auswertung (Datenart, Filter, feste Spalten, Format) für CSV und PDF
CREATE TABLE IF NOT EXISTS report_templates (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT    NOT NULL,
    dataset    TEXT    NOT NULL,                       -- devices | cables | workorders | wan
    params     TEXT    NOT NULL DEFAULT '{}',          -- JSON: Filter wie in der Liste
    columns    TEXT    NOT NULL DEFAULT '[]',          -- JSON: Spaltenschlüssel in Reihenfolge
    format     TEXT    NOT NULL DEFAULT 'csv',         -- csv | pdf
    shared     INTEGER NOT NULL DEFAULT 0,
    owner      TEXT    NOT NULL,
    created_at REAL    NOT NULL,
    UNIQUE (owner, name)
);
