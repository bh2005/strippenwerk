-- Kabelbündel: Name + Beschreibung gruppiert Kabel (z. B. Trunk mit 24 Kabeln, Leerrohr). Ein Kabel gehört zu höchstens einem Bündel.
CREATE TABLE IF NOT EXISTS cable_bundles (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    description TEXT    NOT NULL DEFAULT '',
    created_by  TEXT    NOT NULL DEFAULT '',
    created_at  REAL    NOT NULL
);
ALTER TABLE cables    ADD COLUMN bundle_id INTEGER REFERENCES cable_bundles(id) ON DELETE SET NULL;
ALTER TABLE workitems ADD COLUMN bundle_id INTEGER REFERENCES cable_bundles(id) ON DELETE SET NULL;
CREATE INDEX IF NOT EXISTS idx_cables_bundle ON cables(bundle_id);
