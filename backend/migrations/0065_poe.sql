-- PoE: Budget je Switch (Watt, manuell; sonst aus Checkmk "POE n consumption") und PoE-Leistungsaufnahme je Verbraucher (AP, Telefon, Kamera)
ALTER TABLE devices ADD COLUMN poe_budget_w REAL;
ALTER TABLE devices ADD COLUMN poe_draw_w   REAL;
