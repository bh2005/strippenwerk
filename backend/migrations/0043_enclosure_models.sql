-- Gehäuse-Katalog: Racks, Wandgehäuse und Schaltschränke (Rittal) als Vorlage beim Anlegen; Maße = Breite × Höhe × Tiefe in mm (Richtwerte, mit Datenblatt abgleichen)
CREATE TABLE IF NOT EXISTS enclosure_models (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    vendor    TEXT NOT NULL DEFAULT '',
    series    TEXT NOT NULL DEFAULT '',
    model     TEXT NOT NULL,
    kind      TEXT NOT NULL DEFAULT 'rack',            -- rack | wallrack | cabinet
    rack_units INTEGER,                                -- HE; leer = keine HE-Teilung
    width_mm  INTEGER, height_mm INTEGER, depth_mm INTEGER,
    note      TEXT NOT NULL DEFAULT '',
    builtin   INTEGER NOT NULL DEFAULT 0,
    active    INTEGER NOT NULL DEFAULT 1,
    UNIQUE(vendor, model)
);
ALTER TABLE locations ADD COLUMN model TEXT NOT NULL DEFAULT '';   -- gewähltes Gehäusemodell (Text, unabhängig vom Katalog)
INSERT OR IGNORE INTO enclosure_models(vendor, series, model, kind, rack_units, width_mm, height_mm, depth_mm, note, builtin) VALUES
 ('Rittal','TS IT','TS IT 42 HE 600×2000×800','rack',42,600,2000,800,'',1),
 ('Rittal','TS IT','TS IT 42 HE 600×2000×1000','rack',42,600,2000,1000,'',1),
 ('Rittal','TS IT','TS IT 42 HE 600×2000×1200','rack',42,600,2000,1200,'',1),
 ('Rittal','TS IT','TS IT 42 HE 800×2000×800','rack',42,800,2000,800,'',1),
 ('Rittal','TS IT','TS IT 42 HE 800×2000×1000','rack',42,800,2000,1000,'',1),
 ('Rittal','TS IT','TS IT 42 HE 800×2000×1200','rack',42,800,2000,1200,'',1),
 ('Rittal','TS IT','TS IT 47 HE 600×2200×1000','rack',47,600,2200,1000,'',1),
 ('Rittal','TS IT','TS IT 47 HE 600×2200×1200','rack',47,600,2200,1200,'',1),
 ('Rittal','TS IT','TS IT 47 HE 800×2200×800','rack',47,800,2200,800,'',1),
 ('Rittal','TS IT','TS IT 47 HE 800×2200×1000','rack',47,800,2200,1000,'',1),
 ('Rittal','TS IT','TS IT 47 HE 800×2200×1200','rack',47,800,2200,1200,'',1),
 ('Rittal','VX IT','VX IT 42 HE 600×2000×1000','rack',42,600,2000,1000,'',1),
 ('Rittal','VX IT','VX IT 42 HE 800×2000×1000','rack',42,800,2000,1000,'',1),
 ('Rittal','VX IT','VX IT 42 HE 800×2000×1200','rack',42,800,2000,1200,'',1),
 ('Rittal','VX IT','VX IT 47 HE 800×2200×1200','rack',47,800,2200,1200,'',1),
 ('Rittal','Wandgehäuse 19"','Netzwerk-Wandgehäuse 19" 6 HE','wallrack',6,NULL,NULL,NULL,'Maße nach Datenblatt ergänzen',1),
 ('Rittal','Wandgehäuse 19"','Netzwerk-Wandgehäuse 19" 9 HE','wallrack',9,NULL,NULL,NULL,'Maße nach Datenblatt ergänzen',1),
 ('Rittal','Wandgehäuse 19"','Netzwerk-Wandgehäuse 19" 12 HE','wallrack',12,NULL,NULL,NULL,'Maße nach Datenblatt ergänzen',1),
 ('Rittal','Wandgehäuse 19"','Netzwerk-Wandgehäuse 19" 15 HE','wallrack',15,NULL,NULL,NULL,'Maße nach Datenblatt ergänzen',1),
 ('Rittal','TS 8','TS 8 Schaltschrank 600×2000×500','cabinet',NULL,600,2000,500,'Montageplatte/Hutschiene, keine HE-Teilung',1),
 ('Rittal','TS 8','TS 8 Schaltschrank 600×2000×600','cabinet',NULL,600,2000,600,'Montageplatte/Hutschiene, keine HE-Teilung',1),
 ('Rittal','TS 8','TS 8 Schaltschrank 800×2000×500','cabinet',NULL,800,2000,500,'Montageplatte/Hutschiene, keine HE-Teilung',1),
 ('Rittal','TS 8','TS 8 Schaltschrank 800×2000×600','cabinet',NULL,800,2000,600,'Montageplatte/Hutschiene, keine HE-Teilung',1),
 ('Rittal','TS 8','TS 8 Schaltschrank 1000×2000×600','cabinet',NULL,1000,2000,600,'Montageplatte/Hutschiene, keine HE-Teilung',1),
 ('Rittal','TS 8','TS 8 Schaltschrank 1200×2000×600','cabinet',NULL,1200,2000,600,'Montageplatte/Hutschiene, keine HE-Teilung',1),
 ('Rittal','TS 8','TS 8 Schaltschrank 1200×2000×800','cabinet',NULL,1200,2000,800,'Montageplatte/Hutschiene, keine HE-Teilung',1),
 ('Rittal','VX25','VX25 Schaltschrank 800×2000×600','cabinet',NULL,800,2000,600,'Montageplatte/Hutschiene, keine HE-Teilung',1),
 ('Rittal','VX25','VX25 Schaltschrank 1200×2000×600','cabinet',NULL,1200,2000,600,'Montageplatte/Hutschiene, keine HE-Teilung',1);
