-- Sonderbereiche Gebäudetechnik (building) und Sicherheitstechnik (security): Kabelarten, generische Modelle, Schreibsperre.
-- Wie Energie (0047) und OT (0049): building_blocked()/security_blocked() = 1, wenn die Anfrage keine Freigabe für den Bereich hat.
INSERT OR IGNORE INTO cable_types(name, category, count_label, note, builtin, sort) VALUES
 ('KNX',              'serial', 'Adern', 'KNX-Busleitung (grün)',                 1, 62),
 ('Brandmeldekabel',  'serial', 'Adern', 'Brandmeldeleitung (rot, J-Y(St)Y BMK)', 1, 72);

INSERT OR IGNORE INTO device_models(vendor, model, type, height_u, description, ports, orientation, mount_side, side_slot, created_at, updated_at) VALUES
 ('Generisch', 'DDC-Controller (Hutschiene)', 'bms', 1, 'Gebäudeautomation: 2x LAN + 2x RS485', '[{"prefix": "LAN", "start": 1, "count": 2, "medium": "RJ45", "speed_mbps": 100, "dual": false, "back_suffix": "-back"}, {"prefix": "RS485-", "start": 1, "count": 2, "medium": "RS485", "speed_mbps": null, "dual": false, "back_suffix": "-back"}]', 'din_rail', 'both', '', strftime('%s','now'), strftime('%s','now')),
 ('Generisch', 'Klima-/Lüftungsanlage', 'hvac', 1, 'Steuerung einer Klima-, Lüftungs- oder Heizungsanlage', '[{"prefix": "LAN", "start": 1, "count": 1, "medium": "RJ45", "speed_mbps": 100, "dual": false, "back_suffix": "-back"}, {"prefix": "RS485-", "start": 1, "count": 1, "medium": "RS485", "speed_mbps": null, "dual": false, "back_suffix": "-back"}]', 'din_rail', 'both', '', strftime('%s','now'), strftime('%s','now')),
 ('Generisch', 'Lichtsteuerung (Hutschiene)', 'lighting', 1, 'Lichtsteuerung/Gateway: 1x LAN + 1x Bus', '[{"prefix": "LAN", "start": 1, "count": 1, "medium": "RJ45", "speed_mbps": 100, "dual": false, "back_suffix": "-back"}, {"prefix": "Bus", "start": 1, "count": 1, "medium": "Klemme", "speed_mbps": null, "dual": false, "back_suffix": "-back"}]', 'din_rail', 'both', '', strftime('%s','now'), strftime('%s','now')),
 ('Generisch', 'Gebäudesensor / Zähler', 'building_sensor', 1, 'Sensor oder Zähler mit Busanschluss', '[{"prefix": "Bus", "start": 1, "count": 1, "medium": "Klemme", "speed_mbps": null, "dual": false, "back_suffix": "-back"}]', 'din_rail', 'both', '', strftime('%s','now'), strftime('%s','now')),
 ('Generisch', 'Brandmeldezentrale', 'fire_panel', 1, 'BMZ: 1x LAN + 4 Ringe', '[{"prefix": "LAN", "start": 1, "count": 1, "medium": "RJ45", "speed_mbps": 100, "dual": false, "back_suffix": "-back"}, {"prefix": "Ring ", "start": 1, "count": 4, "medium": "Klemme", "speed_mbps": null, "dual": false, "back_suffix": "-back"}]', 'din_rail', 'both', '', strftime('%s','now'), strftime('%s','now')),
 ('Generisch', 'Brandmelder', 'fire_detector', 1, 'Melder in der Ringleitung (kommend/gehend)', '[{"prefix": "Ring ", "start": 1, "count": 2, "medium": "Klemme", "speed_mbps": null, "dual": false, "back_suffix": "-back"}]', 'din_rail', 'both', '', strftime('%s','now'), strftime('%s','now')),
 ('Generisch', 'Einbruchmeldezentrale', 'alarm_panel', 1, 'EMA: 1x LAN + 8 Linien', '[{"prefix": "LAN", "start": 1, "count": 1, "medium": "RJ45", "speed_mbps": 100, "dual": false, "back_suffix": "-back"}, {"prefix": "Linie ", "start": 1, "count": 8, "medium": "Klemme", "speed_mbps": null, "dual": false, "back_suffix": "-back"}]', 'din_rail', 'both', '', strftime('%s','now'), strftime('%s','now')),
 ('Generisch', 'Zutrittscontroller', 'access_control', 1, 'Zutrittssteuerung: 1x LAN + 4 Leseranschlüsse', '[{"prefix": "LAN", "start": 1, "count": 1, "medium": "RJ45", "speed_mbps": 100, "dual": false, "back_suffix": "-back"}, {"prefix": "Leser ", "start": 1, "count": 4, "medium": "RS485", "speed_mbps": null, "dual": false, "back_suffix": "-back"}]', 'din_rail', 'both', '', strftime('%s','now'), strftime('%s','now')),
 ('Generisch', 'Zutrittsleser', 'card_reader', 1, 'Kartenleser/Terminal', '[{"prefix": "Bus", "start": 1, "count": 1, "medium": "RS485", "speed_mbps": null, "dual": false, "back_suffix": "-back"}]', 'din_rail', 'both', '', strftime('%s','now'), strftime('%s','now')),
 ('Generisch', 'IP-Kamera', 'camera', 1, 'Netzwerkkamera, 1x RJ45', '[{"prefix": "LAN", "start": 1, "count": 1, "medium": "RJ45", "speed_mbps": 100, "dual": false, "back_suffix": "-back"}]', 'din_rail', 'both', '', strftime('%s','now'), strftime('%s','now')),
 ('Generisch', 'Videorekorder (NVR) 1 HE', 'video_recorder', 1, 'Netzwerk-Videorekorder, 2x RJ45', '[{"prefix": "LAN", "start": 1, "count": 2, "medium": "RJ45", "speed_mbps": 1000, "dual": false, "back_suffix": "-back"}]', 'horizontal', 'both', '', strftime('%s','now'), strftime('%s','now'));

-- Gebäudetechnik
CREATE TRIGGER IF NOT EXISTS bld_dev_ins BEFORE INSERT ON devices
WHEN building_blocked() AND NEW.type IN ('bms','hvac','lighting','building_sensor')
BEGIN SELECT RAISE(ABORT, 'BUILDING_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS bld_dev_upd BEFORE UPDATE ON devices
WHEN building_blocked() AND (OLD.type IN ('bms','hvac','lighting','building_sensor') OR NEW.type IN ('bms','hvac','lighting','building_sensor'))
BEGIN SELECT RAISE(ABORT, 'BUILDING_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS bld_dev_del BEFORE DELETE ON devices
WHEN building_blocked() AND OLD.type IN ('bms','hvac','lighting','building_sensor')
BEGIN SELECT RAISE(ABORT, 'BUILDING_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS bld_port_ins BEFORE INSERT ON ports
WHEN building_blocked() AND EXISTS (SELECT 1 FROM devices d WHERE d.id = NEW.device_id AND d.type IN ('bms','hvac','lighting','building_sensor'))
BEGIN SELECT RAISE(ABORT, 'BUILDING_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS bld_port_upd BEFORE UPDATE OF device_id, name, medium, speed_mbps, peer_port_id, description, poe ON ports
WHEN building_blocked() AND EXISTS (SELECT 1 FROM devices d WHERE d.id IN (OLD.device_id, NEW.device_id) AND d.type IN ('bms','hvac','lighting','building_sensor'))
BEGIN SELECT RAISE(ABORT, 'BUILDING_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS bld_port_del BEFORE DELETE ON ports
WHEN building_blocked() AND EXISTS (SELECT 1 FROM devices d WHERE d.id = OLD.device_id AND d.type IN ('bms','hvac','lighting','building_sensor'))
BEGIN SELECT RAISE(ABORT, 'BUILDING_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS bld_cable_ins BEFORE INSERT ON cables
WHEN building_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (NEW.port_a_id, NEW.port_b_id) AND d.type IN ('bms','hvac','lighting','building_sensor'))
BEGIN SELECT RAISE(ABORT, 'BUILDING_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS bld_cable_upd BEFORE UPDATE ON cables
WHEN building_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (OLD.port_a_id, OLD.port_b_id, NEW.port_a_id, NEW.port_b_id) AND d.type IN ('bms','hvac','lighting','building_sensor'))
BEGIN SELECT RAISE(ABORT, 'BUILDING_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS bld_cable_del BEFORE DELETE ON cables
WHEN building_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (OLD.port_a_id, OLD.port_b_id) AND d.type IN ('bms','hvac','lighting','building_sensor'))
BEGIN SELECT RAISE(ABORT, 'BUILDING_FORBIDDEN'); END;

-- Auftragspositionen: Anlegen, Ändern der Ports und Löschen (die Ausführung scheitert zusätzlich an den Kabel-Triggern)
CREATE TRIGGER IF NOT EXISTS bld_wi_ins BEFORE INSERT ON workitems
WHEN building_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (NEW.port_a_id, NEW.port_b_id, NEW.old_port_b_id) AND d.type IN ('bms','hvac','lighting','building_sensor'))
BEGIN SELECT RAISE(ABORT, 'BUILDING_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS bld_wi_upd BEFORE UPDATE ON workitems
WHEN building_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (OLD.port_a_id, OLD.port_b_id, OLD.old_port_b_id, NEW.port_a_id, NEW.port_b_id, NEW.old_port_b_id)
                                    AND d.type IN ('bms','hvac','lighting','building_sensor'))
BEGIN SELECT RAISE(ABORT, 'BUILDING_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS bld_wi_del BEFORE DELETE ON workitems
WHEN building_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (OLD.port_a_id, OLD.port_b_id, OLD.old_port_b_id) AND d.type IN ('bms','hvac','lighting','building_sensor'))
BEGIN SELECT RAISE(ABORT, 'BUILDING_FORBIDDEN'); END;

-- Sicherheitstechnik
CREATE TRIGGER IF NOT EXISTS sec_dev_ins BEFORE INSERT ON devices
WHEN security_blocked() AND NEW.type IN ('fire_panel','fire_detector','alarm_panel','access_control','card_reader','camera','video_recorder')
BEGIN SELECT RAISE(ABORT, 'SECURITY_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS sec_dev_upd BEFORE UPDATE ON devices
WHEN security_blocked() AND (OLD.type IN ('fire_panel','fire_detector','alarm_panel','access_control','card_reader','camera','video_recorder') OR NEW.type IN ('fire_panel','fire_detector','alarm_panel','access_control','card_reader','camera','video_recorder'))
BEGIN SELECT RAISE(ABORT, 'SECURITY_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS sec_dev_del BEFORE DELETE ON devices
WHEN security_blocked() AND OLD.type IN ('fire_panel','fire_detector','alarm_panel','access_control','card_reader','camera','video_recorder')
BEGIN SELECT RAISE(ABORT, 'SECURITY_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS sec_port_ins BEFORE INSERT ON ports
WHEN security_blocked() AND EXISTS (SELECT 1 FROM devices d WHERE d.id = NEW.device_id AND d.type IN ('fire_panel','fire_detector','alarm_panel','access_control','card_reader','camera','video_recorder'))
BEGIN SELECT RAISE(ABORT, 'SECURITY_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS sec_port_upd BEFORE UPDATE OF device_id, name, medium, speed_mbps, peer_port_id, description, poe ON ports
WHEN security_blocked() AND EXISTS (SELECT 1 FROM devices d WHERE d.id IN (OLD.device_id, NEW.device_id) AND d.type IN ('fire_panel','fire_detector','alarm_panel','access_control','card_reader','camera','video_recorder'))
BEGIN SELECT RAISE(ABORT, 'SECURITY_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS sec_port_del BEFORE DELETE ON ports
WHEN security_blocked() AND EXISTS (SELECT 1 FROM devices d WHERE d.id = OLD.device_id AND d.type IN ('fire_panel','fire_detector','alarm_panel','access_control','card_reader','camera','video_recorder'))
BEGIN SELECT RAISE(ABORT, 'SECURITY_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS sec_cable_ins BEFORE INSERT ON cables
WHEN security_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (NEW.port_a_id, NEW.port_b_id) AND d.type IN ('fire_panel','fire_detector','alarm_panel','access_control','card_reader','camera','video_recorder'))
BEGIN SELECT RAISE(ABORT, 'SECURITY_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS sec_cable_upd BEFORE UPDATE ON cables
WHEN security_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (OLD.port_a_id, OLD.port_b_id, NEW.port_a_id, NEW.port_b_id) AND d.type IN ('fire_panel','fire_detector','alarm_panel','access_control','card_reader','camera','video_recorder'))
BEGIN SELECT RAISE(ABORT, 'SECURITY_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS sec_cable_del BEFORE DELETE ON cables
WHEN security_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (OLD.port_a_id, OLD.port_b_id) AND d.type IN ('fire_panel','fire_detector','alarm_panel','access_control','card_reader','camera','video_recorder'))
BEGIN SELECT RAISE(ABORT, 'SECURITY_FORBIDDEN'); END;

-- Auftragspositionen: Anlegen, Ändern der Ports und Löschen (die Ausführung scheitert zusätzlich an den Kabel-Triggern)
CREATE TRIGGER IF NOT EXISTS sec_wi_ins BEFORE INSERT ON workitems
WHEN security_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (NEW.port_a_id, NEW.port_b_id, NEW.old_port_b_id) AND d.type IN ('fire_panel','fire_detector','alarm_panel','access_control','card_reader','camera','video_recorder'))
BEGIN SELECT RAISE(ABORT, 'SECURITY_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS sec_wi_upd BEFORE UPDATE ON workitems
WHEN security_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (OLD.port_a_id, OLD.port_b_id, OLD.old_port_b_id, NEW.port_a_id, NEW.port_b_id, NEW.old_port_b_id)
                                    AND d.type IN ('fire_panel','fire_detector','alarm_panel','access_control','card_reader','camera','video_recorder'))
BEGIN SELECT RAISE(ABORT, 'SECURITY_FORBIDDEN'); END;

CREATE TRIGGER IF NOT EXISTS sec_wi_del BEFORE DELETE ON workitems
WHEN security_blocked() AND EXISTS (SELECT 1 FROM ports p JOIN devices d ON d.id = p.device_id
                                  WHERE p.id IN (OLD.port_a_id, OLD.port_b_id, OLD.old_port_b_id) AND d.type IN ('fire_panel','fire_detector','alarm_panel','access_control','card_reader','camera','video_recorder'))
BEGIN SELECT RAISE(ABORT, 'SECURITY_FORBIDDEN'); END;
