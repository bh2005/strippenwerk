-- Kontakte und Rollen (wie NetBox Contacts): Ansprechpartner einmal pflegen, an Standort, Location/Rack und WAN-Leitung mit Rolle verknüpfen
CREATE TABLE IF NOT EXISTS contacts (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    org        TEXT NOT NULL DEFAULT '',
    email      TEXT NOT NULL DEFAULT '',
    phone      TEXT NOT NULL DEFAULT '',
    mobile     TEXT NOT NULL DEFAULT '',
    note       TEXT NOT NULL DEFAULT '',
    active     INTEGER NOT NULL DEFAULT 1,
    created_by TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_contacts_name ON contacts(name COLLATE NOCASE, org COLLATE NOCASE);

CREATE TABLE IF NOT EXISTS contact_links (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    contact_id  INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
    object_type TEXT    NOT NULL,                      -- site | location | wan
    object_id   INTEGER NOT NULL,
    role        TEXT    NOT NULL DEFAULT '',           -- frei, z. B. Ansprechpartner vor Ort, Störungsmeldung, Vertrag
    created_by  TEXT    NOT NULL DEFAULT '',
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE (contact_id, object_type, object_id, role)
);
CREATE INDEX IF NOT EXISTS idx_contact_links_object ON contact_links(object_type, object_id);
