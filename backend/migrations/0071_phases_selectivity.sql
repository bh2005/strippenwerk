-- Energie: Last je Außenleiter (kVA) sowie Bemessungsstrom und Charakteristik des Schutzorgans (Selektivitäts-Grobprüfung).
ALTER TABLE devices ADD COLUMN load_l1_kva REAL;
ALTER TABLE devices ADD COLUMN load_l2_kva REAL;
ALTER TABLE devices ADD COLUMN load_l3_kva REAL;
ALTER TABLE devices ADD COLUMN rated_a     REAL;
ALTER TABLE devices ADD COLUMN trip_char   TEXT NOT NULL DEFAULT '';
