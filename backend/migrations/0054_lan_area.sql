-- LAN als geschützter Bereich: Benutzer und API-Zugänge haben ihn standardmäßig (lan_access = 1); ohne ihn sind Netzdetails
-- beim Lesen verborgen (app/lanview.py) und Änderungen gesperrt (Trigger unten). Stromanschlüsse der Netzwerkgeräte bleiben frei.
ALTER TABLE users ADD COLUMN lan_access INTEGER NOT NULL DEFAULT 1;
ALTER TABLE api_tokens ADD COLUMN lan_access INTEGER NOT NULL DEFAULT 1;

INSERT OR IGNORE INTO device_models(vendor, model, type, height_u, description, ports, orientation, mount_side, side_slot, created_at, updated_at) VALUES
 ('Generisch', 'OT-Switch 8 Port (Hutschiene)', 'ot_switch', 1, 'Switch im Schaltschrank/Anlagennetz, 8x RJ45', '[{"prefix": "X1 P", "start": 1, "count": 8, "medium": "RJ45", "speed_mbps": 100, "dual": false, "back_suffix": "-back"}]', 'din_rail', 'both', '', strftime('%s','now'), strftime('%s','now'));

-- Industrie-Switch gehört zum Bereich OT: OT-Sperre neu anlegen
DROP TRIGGER IF EXISTS ot_dev_ins;
DROP TRIGGER IF EXISTS ot_dev_upd;
DROP TRIGGER IF EXISTS ot_dev_del;
DROP TRIGGER IF EXISTS ot_port_ins;
DROP TRIGGER IF EXISTS ot_port_upd;
DROP TRIGGER IF EXISTS ot_port_del;
DROP TRIGGER IF EXISTS ot_cable_ins;
DROP TRIGGER IF EXISTS ot_cable_upd;
DROP TRIGGER IF EXISTS ot_cable_del;
DROP TRIGGER IF EXISTS ot_wi_ins;
DROP TRIGGER IF EXISTS ot_wi_upd;
DROP TRIGGER IF EXISTS ot_wi_del;

CREATE TRIGGER IF NOT EXISTS ot_dev_ins BEFORE INSERT ON devices
WHEN ot_blocked() AND NEW.type IN ('plc','hmi','io_module','drive','ot_switch')
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS ot_dev_upd BEFORE UPDATE ON devices
WHEN ot_blocked() AND (OLD.type IN ('plc','hmi','io_module','drive','ot_switch') OR NEW.type IN ('plc','hmi','io_module','drive','ot_switch'))
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS ot_dev_del BEFORE DELETE ON devices
WHEN ot_blocked() AND OLD.type IN ('plc','hmi','io_module','drive','ot_switch')
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS ot_port_ins BEFORE INSERT ON ports
WHEN ot_blocked() AND EXISTS (SELECT 1 FROM devices d WHERE d.id = NEW.device_id AND d.type IN ('plc','hmi','io_module','drive','ot_switch'))
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS ot_port_upd BEFORE UPDATE OF device_id, name, medium, speed_mbps, peer_port_id, description, poe ON ports
WHEN ot_blocked() AND EXISTS (SELECT 1 FROM devices d WHERE d.id IN (OLD.device_id, NEW.device_id) AND d.type IN ('plc','hmi','io_module','drive','ot_switch'))
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS ot_port_del BEFORE DELETE ON ports
WHEN ot_blocked() AND EXISTS (SELECT 1 FROM devices d WHERE d.id = OLD.device_id AND d.type IN ('plc','hmi','io_module','drive','ot_switch'))
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS ot_cable_ins BEFORE INSERT ON cables
WHEN ot_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (NEW.port_a_id, NEW.port_b_id) AND d.type IN ('plc','hmi','io_module','drive','ot_switch'))
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS ot_cable_upd BEFORE UPDATE ON cables
WHEN ot_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (OLD.port_a_id, OLD.port_b_id, NEW.port_a_id, NEW.port_b_id) AND d.type IN ('plc','hmi','io_module','drive','ot_switch'))
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS ot_cable_del BEFORE DELETE ON cables
WHEN ot_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (OLD.port_a_id, OLD.port_b_id) AND d.type IN ('plc','hmi','io_module','drive','ot_switch'))
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;

-- Auftragspositionen: Anlegen, Ändern der Ports und Löschen (die Ausführung scheitert zusätzlich an den Kabel-Triggern)
CREATE TRIGGER IF NOT EXISTS ot_wi_ins BEFORE INSERT ON workitems
WHEN ot_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (NEW.port_a_id, NEW.port_b_id, NEW.old_port_b_id) AND d.type IN ('plc','hmi','io_module','drive','ot_switch'))
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS ot_wi_upd BEFORE UPDATE ON workitems
WHEN ot_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (OLD.port_a_id, OLD.port_b_id, OLD.old_port_b_id, NEW.port_a_id, NEW.port_b_id, NEW.old_port_b_id)
                                    AND d.type IN ('plc','hmi','io_module','drive','ot_switch'))
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS ot_wi_del BEFORE DELETE ON workitems
WHEN ot_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (OLD.port_a_id, OLD.port_b_id, OLD.old_port_b_id) AND d.type IN ('plc','hmi','io_module','drive','ot_switch'))
BEGIN SELECT RAISE(ABORT, 'OT_FORBIDDEN'); END;

-- LAN-Schreibsperre
CREATE TRIGGER IF NOT EXISTS lan_dev_ins BEFORE INSERT ON devices
WHEN lan_blocked() AND NEW.type IN ('switch','router','firewall')
BEGIN SELECT RAISE(ABORT, 'LAN_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS lan_dev_upd BEFORE UPDATE ON devices
WHEN lan_blocked() AND (OLD.type IN ('switch','router','firewall') OR NEW.type IN ('switch','router','firewall'))
BEGIN SELECT RAISE(ABORT, 'LAN_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS lan_dev_del BEFORE DELETE ON devices
WHEN lan_blocked() AND OLD.type IN ('switch','router','firewall')
BEGIN SELECT RAISE(ABORT, 'LAN_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS lan_port_ins BEFORE INSERT ON ports
WHEN lan_blocked() AND NEW.medium NOT IN ('C13','C14','Schuko','Klemme') AND EXISTS (SELECT 1 FROM devices d WHERE d.id = NEW.device_id AND d.type IN ('switch','router','firewall'))
BEGIN SELECT RAISE(ABORT, 'LAN_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS lan_port_upd BEFORE UPDATE ON ports
WHEN lan_blocked() AND (OLD.medium NOT IN ('C13','C14','Schuko','Klemme') OR NEW.medium NOT IN ('C13','C14','Schuko','Klemme')) AND EXISTS (SELECT 1 FROM devices d WHERE d.id IN (OLD.device_id, NEW.device_id) AND d.type IN ('switch','router','firewall'))
BEGIN SELECT RAISE(ABORT, 'LAN_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS lan_port_del BEFORE DELETE ON ports
WHEN lan_blocked() AND OLD.medium NOT IN ('C13','C14','Schuko','Klemme') AND EXISTS (SELECT 1 FROM devices d WHERE d.id = OLD.device_id AND d.type IN ('switch','router','firewall'))
BEGIN SELECT RAISE(ABORT, 'LAN_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS lan_cable_ins BEFORE INSERT ON cables
WHEN lan_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
             WHERE p.id IN (NEW.port_a_id, NEW.port_b_id) AND d.type IN ('switch','router','firewall') AND p.medium NOT IN ('C13','C14','Schuko','Klemme'))
BEGIN SELECT RAISE(ABORT, 'LAN_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS lan_cable_upd BEFORE UPDATE ON cables
WHEN lan_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
             WHERE p.id IN (OLD.port_a_id, OLD.port_b_id, NEW.port_a_id, NEW.port_b_id) AND d.type IN ('switch','router','firewall') AND p.medium NOT IN ('C13','C14','Schuko','Klemme'))
BEGIN SELECT RAISE(ABORT, 'LAN_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS lan_cable_del BEFORE DELETE ON cables
WHEN lan_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
             WHERE p.id IN (OLD.port_a_id, OLD.port_b_id) AND d.type IN ('switch','router','firewall') AND p.medium NOT IN ('C13','C14','Schuko','Klemme'))
BEGIN SELECT RAISE(ABORT, 'LAN_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS lan_wi_ins BEFORE INSERT ON workitems
WHEN lan_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
             WHERE p.id IN (NEW.port_a_id, NEW.port_b_id, NEW.old_port_b_id) AND d.type IN ('switch','router','firewall') AND p.medium NOT IN ('C13','C14','Schuko','Klemme'))
BEGIN SELECT RAISE(ABORT, 'LAN_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS lan_wi_upd BEFORE UPDATE ON workitems
WHEN lan_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
             WHERE p.id IN (OLD.port_a_id, OLD.port_b_id, OLD.old_port_b_id, NEW.port_a_id, NEW.port_b_id, NEW.old_port_b_id) AND d.type IN ('switch','router','firewall') AND p.medium NOT IN ('C13','C14','Schuko','Klemme'))
BEGIN SELECT RAISE(ABORT, 'LAN_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS lan_wi_del BEFORE DELETE ON workitems
WHEN lan_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
             WHERE p.id IN (OLD.port_a_id, OLD.port_b_id, OLD.old_port_b_id) AND d.type IN ('switch','router','firewall') AND p.medium NOT IN ('C13','C14','Schuko','Klemme'))
BEGIN SELECT RAISE(ABORT, 'LAN_FORBIDDEN'); END;

-- Backbone-Glasfaser zwischen Patchfeldern: ebenfalls nur mit LAN-Freigabe änderbar

CREATE TRIGGER IF NOT EXISTS lan_trunk_cable_ins BEFORE INSERT ON cables
WHEN lan_blocked() AND (EXISTS (SELECT 1 FROM ports pa JOIN devices da ON da.id = pa.device_id, ports pb JOIN devices db_ ON db_.id = pb.device_id
             WHERE pa.id = NEW.port_a_id AND pb.id = NEW.port_b_id AND da.type = 'patchpanel' AND db_.type = 'patchpanel'
               AND (NEW.cable_type IN (SELECT name FROM cable_types WHERE category = 'fiber') OR pa.medium IN ('LWL','SFP','SFP+','SFP28','QSFP') OR pb.medium IN ('LWL','SFP','SFP+','SFP28','QSFP'))))
BEGIN SELECT RAISE(ABORT, 'LAN_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS lan_trunk_cable_upd BEFORE UPDATE ON cables
WHEN lan_blocked() AND (EXISTS (SELECT 1 FROM ports pa JOIN devices da ON da.id = pa.device_id, ports pb JOIN devices db_ ON db_.id = pb.device_id
             WHERE pa.id = OLD.port_a_id AND pb.id = OLD.port_b_id AND da.type = 'patchpanel' AND db_.type = 'patchpanel'
               AND (OLD.cable_type IN (SELECT name FROM cable_types WHERE category = 'fiber') OR pa.medium IN ('LWL','SFP','SFP+','SFP28','QSFP') OR pb.medium IN ('LWL','SFP','SFP+','SFP28','QSFP')))
  OR EXISTS (SELECT 1 FROM ports pa JOIN devices da ON da.id = pa.device_id, ports pb JOIN devices db_ ON db_.id = pb.device_id
             WHERE pa.id = NEW.port_a_id AND pb.id = NEW.port_b_id AND da.type = 'patchpanel' AND db_.type = 'patchpanel'
               AND (NEW.cable_type IN (SELECT name FROM cable_types WHERE category = 'fiber') OR pa.medium IN ('LWL','SFP','SFP+','SFP28','QSFP') OR pb.medium IN ('LWL','SFP','SFP+','SFP28','QSFP'))))
BEGIN SELECT RAISE(ABORT, 'LAN_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS lan_trunk_cable_del BEFORE DELETE ON cables
WHEN lan_blocked() AND (EXISTS (SELECT 1 FROM ports pa JOIN devices da ON da.id = pa.device_id, ports pb JOIN devices db_ ON db_.id = pb.device_id
             WHERE pa.id = OLD.port_a_id AND pb.id = OLD.port_b_id AND da.type = 'patchpanel' AND db_.type = 'patchpanel'
               AND (OLD.cable_type IN (SELECT name FROM cable_types WHERE category = 'fiber') OR pa.medium IN ('LWL','SFP','SFP+','SFP28','QSFP') OR pb.medium IN ('LWL','SFP','SFP+','SFP28','QSFP'))))
BEGIN SELECT RAISE(ABORT, 'LAN_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS lan_trunk_wi_ins BEFORE INSERT ON workitems
WHEN lan_blocked() AND (EXISTS (SELECT 1 FROM ports pa JOIN devices da ON da.id = pa.device_id, ports pb JOIN devices db_ ON db_.id = pb.device_id
             WHERE pa.id = NEW.port_a_id AND pb.id = NEW.port_b_id AND da.type = 'patchpanel' AND db_.type = 'patchpanel'
               AND (NEW.cable_type IN (SELECT name FROM cable_types WHERE category = 'fiber') OR pa.medium IN ('LWL','SFP','SFP+','SFP28','QSFP') OR pb.medium IN ('LWL','SFP','SFP+','SFP28','QSFP'))))
BEGIN SELECT RAISE(ABORT, 'LAN_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS lan_trunk_wi_upd BEFORE UPDATE ON workitems
WHEN lan_blocked() AND (EXISTS (SELECT 1 FROM ports pa JOIN devices da ON da.id = pa.device_id, ports pb JOIN devices db_ ON db_.id = pb.device_id
             WHERE pa.id = OLD.port_a_id AND pb.id = OLD.port_b_id AND da.type = 'patchpanel' AND db_.type = 'patchpanel'
               AND (OLD.cable_type IN (SELECT name FROM cable_types WHERE category = 'fiber') OR pa.medium IN ('LWL','SFP','SFP+','SFP28','QSFP') OR pb.medium IN ('LWL','SFP','SFP+','SFP28','QSFP')))
  OR EXISTS (SELECT 1 FROM ports pa JOIN devices da ON da.id = pa.device_id, ports pb JOIN devices db_ ON db_.id = pb.device_id
             WHERE pa.id = NEW.port_a_id AND pb.id = NEW.port_b_id AND da.type = 'patchpanel' AND db_.type = 'patchpanel'
               AND (NEW.cable_type IN (SELECT name FROM cable_types WHERE category = 'fiber') OR pa.medium IN ('LWL','SFP','SFP+','SFP28','QSFP') OR pb.medium IN ('LWL','SFP','SFP+','SFP28','QSFP'))))
BEGIN SELECT RAISE(ABORT, 'LAN_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS lan_trunk_wi_del BEFORE DELETE ON workitems
WHEN lan_blocked() AND (EXISTS (SELECT 1 FROM ports pa JOIN devices da ON da.id = pa.device_id, ports pb JOIN devices db_ ON db_.id = pb.device_id
             WHERE pa.id = OLD.port_a_id AND pb.id = OLD.port_b_id AND da.type = 'patchpanel' AND db_.type = 'patchpanel'
               AND (OLD.cable_type IN (SELECT name FROM cable_types WHERE category = 'fiber') OR pa.medium IN ('LWL','SFP','SFP+','SFP28','QSFP') OR pb.medium IN ('LWL','SFP','SFP+','SFP28','QSFP'))))
BEGIN SELECT RAISE(ABORT, 'LAN_FORBIDDEN'); END;
