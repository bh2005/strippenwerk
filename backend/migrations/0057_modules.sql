-- Module (wie NetBox): Steckmodule (SFP), Linecards und Netzteile als eigene Objekte an einem Gerät.
-- Ein Modulmodell hat eine Port-Vorlage; beim Einbau in einen Schacht entstehen die Ports, der Schachtname steckt im Portnamen ({bay}, Zähler {n}).
CREATE TABLE IF NOT EXISTS module_models (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    vendor      TEXT NOT NULL DEFAULT '',
    model       TEXT NOT NULL,
    kind        TEXT NOT NULL DEFAULT 'sfp',              -- sfp | linecard | psu | other
    article_no  TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    ports       TEXT NOT NULL DEFAULT '[]',               -- JSON: [{pattern, start, count, medium, speed_mbps, poe, dual, back_suffix}]
    note        TEXT NOT NULL DEFAULT '',
    active      INTEGER NOT NULL DEFAULT 1,
    created_at  REAL NOT NULL,
    updated_at  REAL NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_module_models_name ON module_models(vendor COLLATE NOCASE, model COLLATE NOCASE);

CREATE TABLE IF NOT EXISTS device_modules (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id  INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
    model_id   INTEGER NOT NULL REFERENCES module_models(id),
    bay        TEXT NOT NULL,                             -- Schacht, z. B. "1", "Slot 2", "Gi1/0/49"
    serial     TEXT NOT NULL DEFAULT '',
    note       TEXT NOT NULL DEFAULT '',
    created_by TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL,
    UNIQUE (device_id, bay COLLATE NOCASE)
);
CREATE INDEX IF NOT EXISTS idx_device_modules_device ON device_modules(device_id);

ALTER TABLE ports ADD COLUMN module_id INTEGER REFERENCES device_modules(id) ON DELETE SET NULL;
CREATE INDEX IF NOT EXISTS idx_ports_module ON ports(module_id);

INSERT OR IGNORE INTO module_models(vendor, model, kind, description, ports, active, created_at, updated_at) VALUES
('Generisch', 'SFP 1G (Steckmodul)', 'sfp', 'Steckmodul SFP 1 Gbit/s, ein Port; der Port heißt wie der Schacht (z. B. Gi1/0/49)', '[{"pattern": "{bay}", "count": 1, "medium": "SFP", "speed_mbps": 1000}]', 1, strftime('%s','now'), strftime('%s','now')),
('Generisch', 'SFP+ 10G (Steckmodul)', 'sfp', 'Steckmodul SFP+ 10 Gbit/s, ein Port; der Port heißt wie der Schacht (z. B. Te1/0/1)', '[{"pattern": "{bay}", "count": 1, "medium": "SFP+", "speed_mbps": 10000}]', 1, strftime('%s','now'), strftime('%s','now')),
('Generisch', 'SFP28 25G (Steckmodul)', 'sfp', 'Steckmodul SFP28 25 Gbit/s, ein Port; der Port heißt wie der Schacht', '[{"pattern": "{bay}", "count": 1, "medium": "SFP28", "speed_mbps": 25000}]', 1, strftime('%s','now'), strftime('%s','now')),
('Generisch', 'QSFP+ 40G (Steckmodul)', 'sfp', 'Steckmodul QSFP+ 40 Gbit/s, ein Port; der Port heißt wie der Schacht', '[{"pattern": "{bay}", "count": 1, "medium": "QSFP", "speed_mbps": 40000}]', 1, strftime('%s','now'), strftime('%s','now')),
('Generisch', 'Linecard 24x RJ45', 'linecard', 'Einschub mit 24 RJ45-Ports; Ports heißen <Schacht>/1 bis <Schacht>/24', '[{"pattern": "{bay}/{n}", "count": 24, "medium": "RJ45", "speed_mbps": 1000}]', 1, strftime('%s','now'), strftime('%s','now')),
('Generisch', 'Linecard 48x RJ45 PoE', 'linecard', 'Einschub mit 48 RJ45-Ports mit PoE (802.3at); Ports heißen <Schacht>/1 bis <Schacht>/48', '[{"pattern": "{bay}/{n}", "count": 48, "medium": "RJ45", "speed_mbps": 1000, "poe": "at"}]', 1, strftime('%s','now'), strftime('%s','now')),
('Generisch', 'Linecard 24x SFP', 'linecard', 'Einschub mit 24 SFP-Käfigen; Ports heißen <Schacht>/1 bis <Schacht>/24', '[{"pattern": "{bay}/{n}", "count": 24, "medium": "SFP", "speed_mbps": 1000}]', 1, strftime('%s','now'), strftime('%s','now')),
('Generisch', 'Netzteil (Einschub)', 'psu', 'Austauschbares Netzteil ohne Datenports', '[]', 1, strftime('%s','now'), strftime('%s','now'));
