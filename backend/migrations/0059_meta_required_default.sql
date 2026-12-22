-- Eigene Felder: Pflichtfeld und Standardwert
ALTER TABLE custom_fields ADD COLUMN required      INTEGER NOT NULL DEFAULT 0;
ALTER TABLE custom_fields ADD COLUMN default_value TEXT    NOT NULL DEFAULT '';
