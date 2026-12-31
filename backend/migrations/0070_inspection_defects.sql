-- Mängelverfolgung: Mängel aus einer Prüfung sind eigene Punkte mit Frist, Verantwortlichem und „behoben am“.
CREATE TABLE IF NOT EXISTS inspection_defects (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id     INTEGER NOT NULL REFERENCES inspection_plans(id) ON DELETE CASCADE,
    record_id   INTEGER NOT NULL REFERENCES inspection_records(id) ON DELETE CASCADE,
    title       TEXT    NOT NULL,
    assignee    TEXT    NOT NULL DEFAULT '',   -- Verantwortliche Person oder Firma
    due_on      TEXT,                          -- JJJJ-MM-TT, Frist zur Behebung
    done_on     TEXT,                          -- JJJJ-MM-TT, leer = offen
    done_by     TEXT    NOT NULL DEFAULT '',
    done_note   TEXT    NOT NULL DEFAULT '',
    created_by  TEXT    NOT NULL DEFAULT '',
    created_at  REAL    NOT NULL,
    updated_at  REAL    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_inspection_defects_plan ON inspection_defects(plan_id, done_on);
CREATE INDEX IF NOT EXISTS idx_inspection_defects_record ON inspection_defects(record_id);

-- Bestand: je Protokoll mit Mängeln ein Punkt. Folgte später eine Prüfung ohne Mängel, gilt er wie bisher als erledigt.
INSERT INTO inspection_defects(plan_id, record_id, title, done_on, done_note, created_by, created_at, updated_at)
SELECT r.plan_id, r.id, r.defects,
       (SELECT MIN(o.done_on) FROM inspection_records o WHERE o.plan_id = r.plan_id AND o.result = 'ok'
          AND (o.done_on > r.done_on OR (o.done_on = r.done_on AND o.id > r.id))),
       CASE WHEN EXISTS (SELECT 1 FROM inspection_records o WHERE o.plan_id = r.plan_id AND o.result = 'ok'
          AND (o.done_on > r.done_on OR (o.done_on = r.done_on AND o.id > r.id))) THEN 'Prüfung ohne Mängel' ELSE '' END,
       r.created_by, r.created_at, r.created_at
FROM inspection_records r
WHERE r.result <> 'ok' AND TRIM(r.defects) <> '';
