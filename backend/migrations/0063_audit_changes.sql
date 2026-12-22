-- Change-Log: Vorher/Nachher je geändertem Feld (zu einem Audit-Eintrag)
CREATE TABLE audit_changes (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    audit_id INTEGER NOT NULL REFERENCES audit_log(id) ON DELETE CASCADE,
    field    TEXT NOT NULL,
    label    TEXT NOT NULL DEFAULT '',
    old      TEXT,
    new      TEXT
);
CREATE INDEX idx_audit_changes_audit ON audit_changes(audit_id);
