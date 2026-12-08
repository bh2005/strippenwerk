-- Schreibsperre für OT / Anlagennetz: Steuerungen (SPS), Bedienpanels (HMI), I/O-Module, Antriebe und Kabel/Auftragspositionen an diesen Geräten.
-- Wie Energie (0047): ot_blocked() = 1, wenn die aktuelle Anfrage keine Freigabe für den Bereich OT hat; außerhalb von Anfragen 0.
-- Industrie-Kabelarten für die OT-Ansicht.
INSERT OR IGNORE INTO cable_types(name, category, count_label, note, builtin, sort) VALUES
 ('Profinet', 'copper', '', 'PROFINET-Leitung (Industrial Ethernet, Typ A/B/C)', 1, 15),
 ('Profibus', 'serial', '', 'PROFIBUS-DP-Leitung (violett)',                      1, 60);

CREATE TRIGGER IF NOT EXISTS ot_dev_ins BEFORE INSERT ON devices
WHEN ot_blocked() AND NEW.type IN ('plc','hmi','io_module','drive')
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS ot_dev_upd BEFORE UPDATE ON devices
WHEN ot_blocked() AND (OLD.type IN ('plc','hmi','io_module','drive') OR NEW.type IN ('plc','hmi','io_module','drive'))
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS ot_dev_del BEFORE DELETE ON devices
WHEN ot_blocked() AND OLD.type IN ('plc','hmi','io_module','drive')
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS ot_port_ins BEFORE INSERT ON ports
WHEN ot_blocked() AND EXISTS (SELECT 1 FROM devices d WHERE d.id = NEW.device_id AND d.type IN ('plc','hmi','io_module','drive'))
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS ot_port_upd BEFORE UPDATE OF device_id, name, medium, speed_mbps, peer_port_id, description ON ports
WHEN ot_blocked() AND EXISTS (SELECT 1 FROM devices d WHERE d.id IN (OLD.device_id, NEW.device_id) AND d.type IN ('plc','hmi','io_module','drive'))
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS ot_port_del BEFORE DELETE ON ports
WHEN ot_blocked() AND EXISTS (SELECT 1 FROM devices d WHERE d.id = OLD.device_id AND d.type IN ('plc','hmi','io_module','drive'))
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS ot_cable_ins BEFORE INSERT ON cables
WHEN ot_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (NEW.port_a_id, NEW.port_b_id) AND d.type IN ('plc','hmi','io_module','drive'))
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS ot_cable_upd BEFORE UPDATE ON cables
WHEN ot_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (OLD.port_a_id, OLD.port_b_id, NEW.port_a_id, NEW.port_b_id) AND d.type IN ('plc','hmi','io_module','drive'))
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS ot_cable_del BEFORE DELETE ON cables
WHEN ot_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (OLD.port_a_id, OLD.port_b_id) AND d.type IN ('plc','hmi','io_module','drive'))
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;

-- Auftragspositionen: Anlegen, Ändern der Ports und Löschen (die Ausführung scheitert zusätzlich an den Kabel-Triggern)
CREATE TRIGGER IF NOT EXISTS ot_wi_ins BEFORE INSERT ON workitems
WHEN ot_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (NEW.port_a_id, NEW.port_b_id, NEW.old_port_b_id) AND d.type IN ('plc','hmi','io_module','drive'))
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS ot_wi_upd BEFORE UPDATE ON workitems
WHEN ot_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (OLD.port_a_id, OLD.port_b_id, OLD.old_port_b_id, NEW.port_a_id, NEW.port_b_id, NEW.old_port_b_id)
                                    AND d.type IN ('plc','hmi','io_module','drive'))
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS ot_wi_del BEFORE DELETE ON workitems
WHEN ot_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (OLD.port_a_id, OLD.port_b_id, OLD.old_port_b_id) AND d.type IN ('plc','hmi','io_module','drive'))
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;
