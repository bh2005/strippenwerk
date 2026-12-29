-- Wartungsverträge: Vertrag mit Firma, Laufzeit, Kündigungsfrist, automatischer Verlängerung und Kosten; deckt Objekte ab (zunächst Geräte).
-- Prüfpläne können auf den Vertrag verweisen, unter dem die Prüfung läuft.
CREATE TABLE IF NOT EXISTS maintenance_contracts (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    site_id           INTEGER REFERENCES sites(id) ON DELETE CASCADE,   -- NULL = standortübergreifend (nur global sichtbar und pflegbar)
    number            TEXT    NOT NULL DEFAULT '',                       -- Vertragsnummer
    title             TEXT    NOT NULL,
    contact_id        INTEGER REFERENCES contacts(id) ON DELETE SET NULL,
    contractor        TEXT    NOT NULL DEFAULT '',                       -- Firma als Text (wenn kein Kontakt gewählt)
    scope             TEXT    NOT NULL DEFAULT '',                       -- Leistungsumfang
    response_time     TEXT    NOT NULL DEFAULT '',                       -- z. B. „4 h, 24/7“
    start_date        TEXT,                                              -- JJJJ-MM-TT
    end_date          TEXT,                                              -- Ende der (ersten) Laufzeit; NULL = unbefristet
    notice_months     INTEGER NOT NULL DEFAULT 0,                        -- Kündigungsfrist vor Laufzeitende
    renew_months      INTEGER NOT NULL DEFAULT 0,                        -- automatische Verlängerung um n Monate; 0 = keine
    annual_cost       REAL,
    document_ref      TEXT    NOT NULL DEFAULT '',                       -- Ablage des Vertrags (Pfad, DMS-Nummer, Link)
    remind_days       INTEGER NOT NULL DEFAULT 90,
    active            INTEGER NOT NULL DEFAULT 1,
    note              TEXT    NOT NULL DEFAULT '',
    created_by        TEXT    NOT NULL DEFAULT '',
    created_at        REAL    NOT NULL,
    updated_at        REAL    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_contracts_site ON maintenance_contracts(site_id);

CREATE TABLE IF NOT EXISTS maintenance_contract_objects (
    contract_id  INTEGER NOT NULL REFERENCES maintenance_contracts(id) ON DELETE CASCADE,
    object_type  TEXT    NOT NULL,                                       -- device
    object_id    INTEGER NOT NULL,
    created_by   TEXT    NOT NULL DEFAULT '',
    created_at   REAL    NOT NULL,
    PRIMARY KEY (contract_id, object_type, object_id)
);
CREATE INDEX IF NOT EXISTS idx_contract_objects_object ON maintenance_contract_objects(object_type, object_id);

CREATE TRIGGER IF NOT EXISTS contract_objects_device_del AFTER DELETE ON devices
BEGIN DELETE FROM maintenance_contract_objects WHERE object_type = 'device' AND object_id = OLD.id; END;

ALTER TABLE inspection_plans ADD COLUMN contract_id INTEGER REFERENCES maintenance_contracts(id) ON DELETE SET NULL;
