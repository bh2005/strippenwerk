"""PoE-Budget je Switch: Summe der Verbraucher (PoE-Leistungsaufnahme der angeschlossenen Geräte) gegen das Budget des Netzteils,
dazu der aktuelle Verbrauch aus Checkmk (Services ``POE<n> consumption``).

Verbraucher eines Ports ist das aktive Gerät am Ende der Strecke (über Patchfelder und Dosen hinweg). Ohne Angabe der Leistungsaufnahme
zählt der Verbraucher als „ohne Angabe“; der Worst-Case rechnet stattdessen mit der PoE-Klasse des Ports (802.3af 15,4 W, at 30 W, bt 60 W).
"""
from __future__ import annotations

import re
import time
import urllib.parse
import json
from typing import Optional

from . import checkmk_api, db, pathtrace
from .compare import THROUGH_TYPES

CLASS_WATTS = {"af": 15.4, "at": 30.0, "bt": 60.0}
WARN_AT = 0.8                                                    # ab 80 % des Budgets: Warnung
_USAGE = re.compile(r"\(\s*([\d.,]+)\s*W\s*/\s*([\d.,]+)\s*W\s*\)")      # "POE usage (9W/740W): : 1.22%"
_NAME = re.compile(r"^POE(\d+) consumption$")
LIVE_TTL = 60
_live_cache: dict = {}                                           # (URL, User) -> (Zeit, {hostname klein: [Services]})


def _num(s: str) -> float:
    return float(s.replace(",", "."))


def parse_usage(output: str) -> Optional[tuple]:
    """``(verbraucht_W, Budget_W)`` aus der Ausgabe des Checkmk-PoE-Checks, sonst ``None``."""
    m = _USAGE.search(output or "")
    return (_num(m.group(1)), _num(m.group(2))) if m else None


def live_all() -> dict:
    """Aktueller PoE-Verbrauch aller Switches: ``{hostname (klein): [{name, state, used_w, budget_w, pct, output}]}``.
    Wirft ``HTTPException``, wenn Checkmk nicht eingerichtet oder nicht erreichbar ist; Aufrufer fangen das ab."""
    cfg = checkmk_api.configured()
    key = (cfg["api_url"], cfg["user"])
    hit = _live_cache.get(key)
    if hit and time.monotonic() - hit[0] < LIVE_TTL:
        return hit[1]
    query = urllib.parse.quote(json.dumps({"op": "~", "left": "description", "right": "^POE[0-9]+ consumption$"}))
    st, js = checkmk_api.request(cfg, "GET", f"/domain-types/service/collections/all?columns=host_name&columns=description&columns=state&columns=plugin_output&query={query}", timeout=15)
    if st != 200:
        raise checkmk_api._fail(st, js)
    out: dict = {}
    for x in (js or {}).get("value", []):
        e = x.get("extensions", {})
        desc = str(e.get("description") or "")
        if not _NAME.match(desc):
            continue
        text = str(e.get("plugin_output") or "")
        u = parse_usage(text)
        out.setdefault(str(e.get("host_name") or "").lower(), []).append({
            "name": desc, "state": e.get("state"), "output": text, "used_w": u[0] if u else None, "budget_w": u[1] if u else None,
            "pct": round(u[0] / u[1] * 100, 1) if u and u[1] else None})
    for v in out.values():
        v.sort(key=lambda s: int(_NAME.match(s["name"]).group(1)))
    _live_cache[key] = (time.monotonic(), out)
    return out


def live_for(hostname: str) -> dict:
    """Live-Block für die Oberfläche; Fehler und fehlende Anbindung sind kein Abbruch, sondern ``available: False`` mit Grund."""
    try:
        svc = live_all().get(hostname.lower(), [])
    except Exception as e:                                       # HTTPException (nicht eingerichtet/erreichbar) u. Ä.
        return {"available": False, "reason": str(getattr(e, "detail", e)), "services": []}
    used = [s["used_w"] for s in svc if s["used_w"] is not None]
    budget = [s["budget_w"] for s in svc if s["budget_w"] is not None]
    return {"available": True, "services": svc, "used_w": round(sum(used), 1) if used else None, "budget_w": round(sum(budget), 1) if budget else None,
            "pct": round(sum(used) / sum(budget) * 100, 1) if used and budget and sum(budget) else None}


def plan(device_id: int) -> Optional[dict]:
    """Plan eines Switches: Budget, Verbraucher (Summe der PoE-Leistungsaufnahme), Worst-Case, Rest. ``None``, wenn es das Gerät nicht gibt."""
    d = db.row("SELECT id, hostname, type, poe_budget_w FROM devices WHERE id = ?", (device_id,))
    if not d:
        return None
    consumers, planned, worst, unknown, poe_ports = [], 0.0, 0.0, 0, 0
    for p in db.rows("SELECT id, name, poe FROM ports WHERE device_id = ? ORDER BY idx, name", (device_id,)):
        cls = p["poe"] or ""
        if cls:
            poe_ports += 1
        start = pathtrace._port(p["id"])
        chain, _ = pathtrace._walk(start, "cable")
        if not chain:
            continue
        end = chain[-1][1]
        if end["type"] in THROUGH_TYPES or end["device_id"] == device_id:
            continue                                             # offenes Ende bzw. Schleife
        dev = db.row("SELECT poe_draw_w FROM devices WHERE id = ?", (end["device_id"],))
        draw = dev["poe_draw_w"] if dev else None
        if draw is None and not cls:
            continue                                             # kein PoE-Port, kein bekannter Verbraucher: nicht relevant
        if draw is not None:
            planned += draw
        elif cls:
            unknown += 1
        if cls:
            worst += CLASS_WATTS.get(cls, 0.0)
        consumers.append({"port_id": p["id"], "port": p["name"], "class": cls, "device_id": end["device_id"], "device": end["hostname"], "type": end["type"], "draw_w": draw})
    live = live_for(d["hostname"])
    budget, source = d["poe_budget_w"], ("manual" if d["poe_budget_w"] else None)
    if budget is None and live.get("budget_w"):
        budget, source = live["budget_w"], "checkmk"
    out = {"device_id": device_id, "hostname": d["hostname"], "budget_w": budget, "budget_source": source, "planned_w": round(planned, 1), "worst_case_w": round(worst, 1),
           "unknown_count": unknown, "poe_ports": poe_ports, "connected_count": len(consumers), "consumers": consumers, "live": live}
    out["free_w"] = round(budget - planned, 1) if budget else None
    out["status"] = status(budget, planned, worst)
    return out


def status(budget: Optional[float], planned: float, worst: float) -> str:
    """``unknown`` (kein Budget), ``ok``, ``warn`` (geplant ab 80 %), ``over`` (geplant über Budget) oder ``risk`` (nur der Worst-Case übersteigt das Budget)."""
    if not budget:
        return "unknown"
    if planned > budget:
        return "over"
    if planned >= budget * WARN_AT:
        return "warn"
    return "risk" if worst > budget else "ok"


# ---- Checkmk-Live für die Geräteseite: Host-Status und Netzteil-Services -------------------------------------------------------------

_POWER = re.compile(r"(power supply|psu|netzteil|power consumption|power usage)", re.I)
HOST_STATES = {0: "UP", 1: "DOWN", 2: "UNREACHABLE"}
_host_cache: dict = {}                                           # (URL, User, Host) -> (Zeit, Ergebnis)
HOST_TTL = 30


def cmk_live(hostname: str) -> dict:
    """Aktueller Host-Status und Netzteil-/Strom-Services eines Hosts aus Checkmk. Fehler und fehlende Anbindung ergeben ``available: False``."""
    try:
        cfg = checkmk_api.configured()
        key = (cfg["api_url"], cfg["user"], hostname.lower())
        hit = _host_cache.get(key)
        if hit and time.monotonic() - hit[0] < HOST_TTL:
            return hit[1]
        q = urllib.parse.quote(json.dumps({"op": "=", "left": "name", "right": hostname}))
        st, js = checkmk_api.request(cfg, "GET", f"/domain-types/host/collections/all?columns=name&columns=state&columns=plugin_output&columns=last_check&query={q}", timeout=15)
        if st != 200:
            raise checkmk_api._fail(st, js)
        hosts = (js or {}).get("value", [])
        if not hosts:
            res = {"available": True, "known": False, "host": None, "power": []}
        else:
            e = hosts[0].get("extensions", {})
            sq = urllib.parse.quote(json.dumps({"op": "and", "expr": [{"op": "=", "left": "host_name", "right": hostname},
                                                                     {"op": "~~", "left": "description", "right": "power supply|psu|netzteil|power consumption|power usage"}]}))
            st2, js2 = checkmk_api.request(cfg, "GET", f"/domain-types/service/collections/all?columns=description&columns=state&columns=plugin_output&query={sq}", timeout=15)
            power = []
            for x in ((js2 or {}).get("value", []) if st2 == 200 else []):
                s = x.get("extensions", {})
                if _POWER.search(str(s.get("description") or "")):
                    power.append({"name": s.get("description"), "state": s.get("state"), "output": str(s.get("plugin_output") or "")})
            res = {"available": True, "known": True, "power": power,
                   "host": {"state": e.get("state"), "text": HOST_STATES.get(e.get("state"), "?"), "output": str(e.get("plugin_output") or ""), "last_check": e.get("last_check")}}
        _host_cache[key] = (time.monotonic(), res)
        return res
    except Exception as ex:                                      # HTTPException (nicht eingerichtet/erreichbar) u. Ä.
        return {"available": False, "reason": str(getattr(ex, "detail", ex)), "host": None, "power": []}
