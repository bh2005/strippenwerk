-- Schreibsperre für Energie-Objekte (Transformatoren, Verteiler, Sicherungen) und Kabel an diesen Geräten.
-- energy_blocked() liefert 1, wenn die aktuelle Anfrage keine Freigabe für den Bereich Energie hat (siehe db.py / main.py);
-- außerhalb von Anfragen liefert sie 0. So greift die Sperre in allen Pfaden (Oberfläche, Assistenten, Aufträge, Importe, API).

CREATE TRIGGER IF NOT EXISTS energy_dev_ins BEFORE INSERT ON devices
WHEN energy_blocked() AND NEW.type IN ('transformer','distribution','fuse')
BEGIN SELECT RAISE(ABORT, 'ENERGY_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS energy_dev_upd BEFORE UPDATE ON devices
WHEN energy_blocked() AND (OLD.type IN ('transformer','distribution','fuse') OR NEW.type IN ('transformer','distribution','fuse'))
BEGIN SELECT RAISE(ABORT, 'ENERGY_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS energy_dev_del BEFORE DELETE ON devices
WHEN energy_blocked() AND OLD.type IN ('transformer','distribution','fuse')
BEGIN SELECT RAISE(ABORT, 'ENERGY_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS energy_port_ins BEFORE INSERT ON ports
WHEN energy_blocked() AND EXISTS (SELECT 1 FROM devices d WHERE d.id = NEW.device_id AND d.type IN ('transformer','distribution','fuse'))
BEGIN SELECT RAISE(ABORT, 'ENERGY_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS energy_port_upd BEFORE UPDATE OF device_id, name, medium, speed_mbps, peer_port_id, description ON ports
WHEN energy_blocked() AND EXISTS (SELECT 1 FROM devices d WHERE d.id IN (OLD.device_id, NEW.device_id) AND d.type IN ('transformer','distribution','fuse'))
BEGIN SELECT RAISE(ABORT, 'ENERGY_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS energy_port_del BEFORE DELETE ON ports
WHEN energy_blocked() AND EXISTS (SELECT 1 FROM devices d WHERE d.id = OLD.device_id AND d.type IN ('transformer','distribution','fuse'))
BEGIN SELECT RAISE(ABORT, 'ENERGY_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS energy_cable_ins BEFORE INSERT ON cables
WHEN energy_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (NEW.port_a_id, NEW.port_b_id) AND d.type IN ('transformer','distribution','fuse'))
BEGIN SELECT RAISE(ABORT, 'ENERGY_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS energy_cable_upd BEFORE UPDATE ON cables
WHEN energy_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (OLD.port_a_id, OLD.port_b_id, NEW.port_a_id, NEW.port_b_id) AND d.type IN ('transformer','distribution','fuse'))
BEGIN SELECT RAISE(ABORT, 'ENERGY_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS energy_cable_del BEFORE DELETE ON cables
WHEN energy_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (OLD.port_a_id, OLD.port_b_id) AND d.type IN ('transformer','distribution','fuse'))
BEGIN SELECT RAISE(ABORT, 'ENERGY_FORBIDDEN'); END;

-- Auftragspositionen: Anlegen, Ändern der Ports und Löschen (die Ausführung scheitert zusätzlich an den Kabel-Triggern)
CREATE TRIGGER IF NOT EXISTS energy_wi_ins BEFORE INSERT ON workitems
WHEN energy_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (NEW.port_a_id, NEW.port_b_id, NEW.old_port_b_id) AND d.type IN ('transformer','distribution','fuse'))
BEGIN SELECT RAISE(ABORT, 'ENERGY_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS energy_wi_upd BEFORE UPDATE ON workitems
WHEN energy_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (OLD.port_a_id, OLD.port_b_id, OLD.old_port_b_id, NEW.port_a_id, NEW.port_b_id, NEW.old_port_b_id)
                                    AND d.type IN ('transformer','distribution','fuse'))
BEGIN SELECT RAISE(ABORT, 'ENERGY_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS energy_wi_del BEFORE DELETE ON workitems
WHEN energy_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (OLD.port_a_id, OLD.port_b_id, OLD.old_port_b_id) AND d.type IN ('transformer','distribution','fuse'))
BEGIN SELECT RAISE(ABORT, 'ENERGY_FORBIDDEN'); END;
