"""Strom und Umgebung je Rack/Location.

* Geplante Last: Summe der Leistungsaufnahme (``devices.power_w``) aller Geräte an der Location gegen die Kapazität (``locations.power_capacity_w``).
* Umgebung: Checkmk-Hosts (z. B. ``env-…``) mit Temperatur- und Feuchte-Sensoren werden Locations zugeordnet (``location_sensors``);
  ein Rack erbt die Sensoren seiner übergeordneten Räume und Gebäude.
"""
from __future__ import annotations

import json
import re
import time
import urllib.parse
from typing import Optional

from . import checkmk_api, db

WARN_AT = 0.8
ENV_TTL = 60
_env_cache: dict = {}
_NUM = re.compile(r"(-?\d+(?:[.,]\d+)?)\s*(°C|%)")


def status(capacity: Optional[float], planned: float) -> str:
    if not capacity:
        return "unknown"
    if planned > capacity:
        return "over"
    return "warn" if planned >= capacity * WARN_AT else "ok"


def plan(location_id: int) -> Optional[dict]:
    loc = db.row("SELECT id, name, kind, power_capacity_w FROM locations WHERE id = ?", (location_id,))
    if not loc:
        return None
    devs = db.rows("SELECT id, hostname, type, power_w, status FROM devices WHERE location_id = ? AND id > 0 ORDER BY rack_position DESC, hostname COLLATE NOCASE", (location_id,))
    planned = round(sum(d["power_w"] or 0 for d in devs), 1)
    cap = loc["power_capacity_w"]
    return {"location_id": loc["id"], "capacity_w": cap, "planned_w": planned, "free_w": round(cap - planned, 1) if cap else None,
            "pct": round(planned / cap * 100, 1) if cap else None, "status": status(cap, planned),
            "unknown_count": sum(1 for d in devs if d["power_w"] is None), "device_count": len(devs),
            "devices": [{"id": d["id"], "hostname": d["hostname"], "type": d["type"], "power_w": d["power_w"], "planned": d["status"] == "planned"} for d in devs]}


def sensors(location_id: int) -> list:
    """Zugeordnete Sensor-Hosts der Location und ihrer übergeordneten Locations (``inherited``: von oben geerbt)."""
    out, cur, seen = [], location_id, set()
    while cur and cur not in seen:
        seen.add(cur)
        loc = db.row("SELECT id, name, parent_id FROM locations WHERE id = ?", (cur,))
        if not loc:
            break
        for s in db.rows("SELECT id, cmk_host, note FROM location_sensors WHERE location_id = ? ORDER BY cmk_host", (cur,)):
            out.append({"id": s["id"], "cmk_host": s["cmk_host"], "note": s["note"], "location_id": cur, "location": loc["name"], "inherited": cur != location_id})
        cur = loc["parent_id"]
    return out


def parse_reading(description: str, output: str) -> Optional[dict]:
    """Temperatur (°C) oder Feuchte (%) aus einem Sensor-Service; ``None``, wenn es keiner von beiden ist."""
    m = _NUM.search(output or "")
    if not m:
        return None
    val, unit = float(m.group(1).replace(",", ".")), m.group(2)
    kind = "temperature" if unit == "°C" else "humidity"
    if kind == "temperature" and not re.search(r"temp", description, re.I):
        return None
    if kind == "humidity" and not re.search(r"humid|feucht", description, re.I):
        return None
    return {"kind": kind, "value": val, "unit": unit}


def env_live(hosts: list) -> dict:
    """Aktuelle Messwerte der Sensor-Hosts: ``{host: [{name, kind, value, unit, state}]}``; Fehler -> ``{"_error": Text}``."""
    hosts = sorted({h for h in hosts if h})
    if not hosts:
        return {}
    try:
        cfg = checkmk_api.configured()
        key = (cfg["api_url"], cfg["user"], tuple(hosts))
        hit = _env_cache.get(key)
        if hit and time.monotonic() - hit[0] < ENV_TTL:
            return hit[1]
        expr = {"op": "and", "expr": [{"op": "or", "expr": [{"op": "=", "left": "host_name", "right": h} for h in hosts]},
                                      {"op": "~~", "left": "description", "right": "temp|humid|feucht"}]}
        q = urllib.parse.quote(json.dumps(expr))
        st, js = checkmk_api.request(cfg, "GET", f"/domain-types/service/collections/all?columns=host_name&columns=description&columns=state&columns=plugin_output&query={q}", timeout=15)
        if st != 200:
            raise checkmk_api._fail(st, js)
        wanted = {h.lower(): h for h in hosts}
        out: dict = {h: [] for h in hosts}
        for x in (js or {}).get("value", []):
            e = x.get("extensions", {})
            desc = str(e.get("description") or "")
            r = parse_reading(desc, str(e.get("plugin_output") or ""))
            h = wanted.get(str(e.get("host_name") or "").lower())
            if r and h:
                out[h].append({"name": desc.replace("Sensor ", "", 1), "state": e.get("state"), **r})
        _env_cache[key] = (time.monotonic(), out)
        return out
    except Exception as ex:
        return {"_error": str(getattr(ex, "detail", ex))}
