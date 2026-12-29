-- Dateiablage: Bilder und Dokumente an Objekten (Gerät, Standort, Location, Kabel, Wartungsvertrag).
-- Die Dateien liegen unter <data_dir>/files/<stored_name> (Bilder zusätzlich <stored_name>.thumb.jpg); hier stehen nur die Metadaten.
CREATE TABLE IF NOT EXISTS attachments (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    object_type  TEXT    NOT NULL,                     -- device | site | location | cable | contract
    object_id    INTEGER NOT NULL,
    filename     TEXT    NOT NULL,                     -- ursprünglicher Name (bereinigt)
    stored_name  TEXT    NOT NULL UNIQUE,
    content_type TEXT    NOT NULL,
    kind         TEXT    NOT NULL,                     -- image | document
    size         INTEGER NOT NULL,
    sha256       TEXT    NOT NULL,
    width        INTEGER,
    height       INTEGER,
    caption      TEXT    NOT NULL DEFAULT '',
    created_by   TEXT    NOT NULL DEFAULT '',
    created_at   REAL    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_attachments_object ON attachments(object_type, object_id, created_at);

-- Mit dem Objekt verschwinden die Einträge; die Dateien räumt der Hintergrundlauf auf (attachments.sweep)
CREATE TRIGGER IF NOT EXISTS attachments_device_del AFTER DELETE ON devices
BEGIN DELETE FROM attachments WHERE object_type = 'device' AND object_id = OLD.id; END;
CREATE TRIGGER IF NOT EXISTS attachments_site_del AFTER DELETE ON sites
BEGIN DELETE FROM attachments WHERE object_type = 'site' AND object_id = OLD.id; END;
CREATE TRIGGER IF NOT EXISTS attachments_location_del AFTER DELETE ON locations
BEGIN DELETE FROM attachments WHERE object_type = 'location' AND object_id = OLD.id; END;
CREATE TRIGGER IF NOT EXISTS attachments_cable_del AFTER DELETE ON cables
BEGIN DELETE FROM attachments WHERE object_type = 'cable' AND object_id = OLD.id; END;
CREATE TRIGGER IF NOT EXISTS attachments_contract_del AFTER DELETE ON maintenance_contracts
BEGIN DELETE FROM attachments WHERE object_type = 'contract' AND object_id = OLD.id; END;
