-- Energie: ausdrückliche Speiserichtung je Kabel (NULL = aus Gerätetyp und Seite A abgeleitet)
ALTER TABLE cables ADD COLUMN feed_dir TEXT CHECK (feed_dir IN ('a_to_b', 'b_to_a'));
