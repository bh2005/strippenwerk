-- Port-Sperre Energie (0047) und OT (0049) auch für die Spalte poe (seit 0051). Über die API war das schon gesperrt,
-- weil sie immer auch den Namen schreibt; ein Update nur der Spalte poe wäre durchgegangen.

DROP TRIGGER IF EXISTS energy_port_upd;
CREATE TRIGGER IF NOT EXISTS energy_port_upd BEFORE UPDATE OF device_id, name, medium, speed_mbps, peer_port_id, description, poe ON ports
WHEN energy_blocked() AND EXISTS (SELECT 1 FROM devices d WHERE d.id IN (OLD.device_id, NEW.device_id) AND d.type IN ('transformer','distribution','fuse'))
BEGIN SELECT RAISE(ABORT, 'ENERGY_FORBIDDEN'); END;

DROP TRIGGER IF EXISTS ot_port_upd;
CREATE TRIGGER IF NOT EXISTS ot_port_upd BEFORE UPDATE OF device_id, name, medium, speed_mbps, peer_port_id, description, poe ON ports
WHEN ot_blocked() AND EXISTS (SELECT 1 FROM devices d WHERE d.id IN (OLD.device_id, NEW.device_id) AND d.type IN ('plc','hmi','io_module','drive'))
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;
