-- Request-ID: alle Audit-Einträge einer Aktion (ein API-Aufruf) tragen dieselbe ID
ALTER TABLE audit_log ADD COLUMN request_id TEXT NOT NULL DEFAULT '';
CREATE INDEX idx_audit_request ON audit_log(request_id) WHERE request_id != '';
