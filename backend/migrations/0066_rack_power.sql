ALTER TABLE devices   ADD COLUMN power_w REAL;
ALTER TABLE locations ADD COLUMN power_capacity_w REAL;
CREATE TABLE IF NOT EXISTS location_sensors (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  location_id INTEGER NOT NULL REFERENCES locations(id) ON DELETE CASCADE,
  cmk_host    TEXT NOT NULL,
  note        TEXT NOT NULL DEFAULT '',
  UNIQUE(location_id, cmk_host)
);
