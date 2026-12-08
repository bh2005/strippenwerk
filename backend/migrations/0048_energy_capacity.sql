-- Energie-Kapazitätsplanung: Nennleistung (Trafo/Verteiler/Sicherung) und geplante Last in kVA
ALTER TABLE devices ADD COLUMN rated_kva REAL;
ALTER TABLE devices ADD COLUMN load_kva  REAL;
