-- Starkstrom in der Kabelliste: Aufbau je Kabel als Zahlen (Anzahl parallel, Adern je Kabel, Querschnitt mm²) -> "3x (1×300 mm²)",
-- Starkstrom-Kabelarten; Gerätetypen Transformator/Verteiler und Port-Art Klemme siehe schemas.py
ALTER TABLE cables ADD COLUMN parallel_count     INTEGER;
ALTER TABLE cables ADD COLUMN core_count         INTEGER;
ALTER TABLE cables ADD COLUMN cross_section_mm2  REAL;
ALTER TABLE workitems ADD COLUMN parallel_count     INTEGER;
ALTER TABLE workitems ADD COLUMN core_count         INTEGER;
ALTER TABLE workitems ADD COLUMN cross_section_mm2  REAL;
INSERT OR IGNORE INTO cable_types(name, category, count_label, note, builtin, sort) VALUES
 ('NYY-J',  'power', '', 'Starkstromkabel PVC, Erdkabel/Innenraum',   1, 42),
 ('N2XY',   'power', '', 'Starkstromkabel VPE/PVC',                    1, 43),
 ('NA2XY',  'power', '', 'Starkstromkabel Aluminium, VPE/PVC',         1, 44);
