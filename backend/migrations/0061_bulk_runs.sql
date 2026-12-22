-- Protokoll der Massenänderungen: je Lauf die vorherigen Werte, damit sich ein Lauf rückgängig machen lässt
CREATE TABLE IF NOT EXISTS bulk_runs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    object_type TEXT    NOT NULL,                      -- device | cable
    actor       TEXT    NOT NULL,
    created_at  REAL    NOT NULL,
    summary     TEXT    NOT NULL DEFAULT '',
    changed     INTEGER NOT NULL DEFAULT 0,
    undone_at   REAL,
    undone_by   TEXT
);
CREATE TABLE IF NOT EXISTS bulk_run_items (
    run_id    INTEGER NOT NULL REFERENCES bulk_runs(id) ON DELETE CASCADE,
    object_id INTEGER NOT NULL,
    label     TEXT    NOT NULL DEFAULT '',
    data      TEXT    NOT NULL,                        -- JSON: vorher/nachher je Spalte, Tags, Felder
    PRIMARY KEY (run_id, object_id)
);
