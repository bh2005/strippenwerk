-- PoE je Port (Switchport liefert Strom): '' = kein/unbekannt, af (15,4 W), at (30 W), bt (60–90 W)
ALTER TABLE ports ADD COLUMN poe TEXT NOT NULL DEFAULT '';
