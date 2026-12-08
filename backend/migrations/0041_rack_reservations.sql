-- HE-Reservierungen: Höheneinheiten im Rack für ein Projekt/einen Zweck freihalten (wie Port-Reservierungen).
CREATE TABLE IF NOT EXISTS rack_reservations (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    location_id  INTEGER NOT NULL REFERENCES locations(id) ON DELETE CASCADE,
    position     INTEGER NOT NULL,                                   -- unterste HE
    height_u     INTEGER NOT NULL DEFAULT 1,
    mount_side   TEXT    NOT NULL DEFAULT 'both',                    -- front | rear | both
    purpose      TEXT    NOT NULL,
    reserved_by  TEXT    NOT NULL DEFAULT '',
    workorder_id INTEGER REFERENCES workorders(id) ON DELETE SET NULL,
    until        TEXT,                                               -- JJJJ-MM-TT (einschließlich), leer = unbefristet
    created_at   REAL    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_rack_reservations_loc ON rack_reservations(location_id);
