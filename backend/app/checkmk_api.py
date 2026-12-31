"""Anbindung an die Checkmk-REST-API: prüfen, ob ein Gerät in Checkmk existiert, und es bei Bedarf dort anlegen.

Strippenwerk spricht ``<api_url>/check_mk/api/1.0`` mit einem Automation-User (``Authorization: Bearer <user> <secret>``).
Der User braucht Rechte zum Lesen und Anlegen von Hosts. Strippenwerk legt Hosts nur als ausstehende Änderung an. Aktivieren kann man in Checkmk oder
(auf Knopfdruck, nach Rückfrage) in Strippenwerk – dort nur, wenn **keine fremden** Änderungen anstehen; der User sollte deshalb das Recht ``wato.activate``,
aber **nicht** ``wato.activateforeign`` haben (Checkmk erzwingt das zusätzlich).
Neue Hosts bekommen nur den Host-Check (Ping): kein Agent, kein SNMP.
Standardmäßig aus; die Einstellungen pflegt die Verwaltung (Schlüssel ``checkmk_api`` in ``app_settings``).
"""
from __future__ import annotations

import json
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Optional

from fastapi import HTTPException

from . import db

SETTING_KEY = "checkmk_api"
DEFAULTS = {"enabled": False, "api_url": "", "user": "", "secret": "", "ca_pem": "", "verify_tls": True, "default_folder": "/"}
TIMEOUT = 15
_HOST = re.compile(r"^[A-Za-z0-9_.\-]{1,120}$")                 # Checkmk-Hostnamen: Buchstaben, Ziffern, _ . -


# ── Einstellungen ─────────────────────────────────────────────────────────────

def settings() -> dict:
    r = db.row("SELECT value FROM app_settings WHERE key = ?", (SETTING_KEY,))
    return {**DEFAULTS, **(json.loads(r["value"]) if r else {})}


def public() -> dict:
    s = settings()
    out = {k: v for k, v in s.items() if k != "secret"}
    out["secret_set"] = bool(s["secret"])
    out["plain_http"] = plain_http(s)
    return out


def plain_http(cfg: Optional[dict] = None) -> bool:
    """Adresse ohne TLS: Automation-User und Secret gingen im Klartext über das Netz."""
    return (cfg or settings())["api_url"].lower().startswith("http://")


def save(body: dict) -> dict:
    cur = settings()
    new = {**cur}
    for k in ("enabled", "api_url", "user", "ca_pem", "verify_tls", "default_folder"):
        if k in body and body[k] is not None:
            new[k] = body[k]
    if body.get("secret"):                                      # leer = unverändert
        new["secret"] = body["secret"]
    new["api_url"] = str(new["api_url"]).strip().rstrip("/")
    if new["api_url"] and not re.match(r"^https?://[^\s/]+(/[^\s?#]*)?$", new["api_url"], re.I):
        raise HTTPException(422, "Adresse im Format http(s)://host/site erwartet (ohne /check_mk/api)")
    new["default_folder"] = normalize_folder(new["default_folder"])
    db.put_settings({SETTING_KEY: json.dumps(new)})
    return public()


def normalize_folder(f: str) -> str:
    f = "/" + str(f or "").strip().strip("/")
    if not re.match(r"^/[A-Za-z0-9_\-/.]*$", f):
        raise HTTPException(422, "Ordner ungültig (Pfad wie /eu/de_germany)")
    return f


def configured(cfg: Optional[dict] = None) -> dict:
    cfg = cfg or settings()
    if not (cfg["enabled"] and cfg["api_url"] and cfg["user"] and cfg["secret"]):
        raise HTTPException(409, "Die Checkmk-Anbindung ist nicht eingerichtet (Verwaltung → Checkmk)")
    return cfg


# ── HTTP ──────────────────────────────────────────────────────────────────────

def _ctx(cfg: dict):
    if not cfg["api_url"].lower().startswith("https"):
        return None
    ctx = ssl.create_default_context()
    if cfg["ca_pem"].strip():
        ctx.load_verify_locations(cadata=cfg["ca_pem"])
    if not cfg["verify_tls"]:
        ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
    return ctx


def request(cfg: dict, method: str, path: str, body: Optional[dict] = None, headers: Optional[dict] = None, timeout: int = TIMEOUT) -> tuple:
    """(Status, JSON|None). Netzwerkfehler werden zu 502 mit lesbarer Meldung; HTTP-Fehler der API kommen als Status zurück."""
    url = f"{cfg['api_url']}/check_mk/api/1.0{path}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {cfg['user']} {cfg['secret']}", "Accept": "application/json", "Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_ctx(cfg)) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw)
        except ValueError:
            return e.code, {"detail": raw[:200].decode("utf-8", "replace")}
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise HTTPException(502, f"Checkmk nicht erreichbar: {getattr(e, 'reason', e)}")


def _detail(js) -> str:
    if isinstance(js, dict):
        f = js.get("fields")
        return (js.get("detail") or js.get("title") or "") + (f" {json.dumps(f, ensure_ascii=False)[:300]}" if f else "")
    return ""


def _fail(status: int, js) -> HTTPException:
    if status in (401, 403):
        return HTTPException(502, f"Checkmk lehnt die Anmeldung/Berechtigung ab ({status}): {_detail(js)}")
    return HTTPException(502, f"Checkmk-Fehler {status}: {_detail(js)}")


# ── Funktionen ────────────────────────────────────────────────────────────────

def check_connection() -> dict:
    cfg = configured()
    st, js = request(cfg, "GET", "/version")
    if st != 200:
        raise _fail(st, js)
    st2, fl = request(cfg, "GET", "/domain-types/folder_config/collections/all?recursive=true&show_hosts=false")
    if st2 != 200:
        raise _fail(st2, fl)
    return {"version": (js or {}).get("versions", {}).get("checkmk", ""), "edition": (js or {}).get("edition", ""),
            "folders": len((fl or {}).get("value", [])), "plain_http": plain_http(cfg)}


def folders() -> list[dict]:
    cfg = configured()
    st, js = request(cfg, "GET", "/domain-types/folder_config/collections/all?recursive=true&show_hosts=false")
    if st != 200:
        raise _fail(st, js)
    out = []
    for f in (js or {}).get("value", []):
        fid = str(f.get("id") or "")
        path = "/" + fid.replace("~", "/").strip("/") if fid != "~" else "/"
        out.append({"path": path.replace("//", "/"), "title": f.get("title") or path})
    return sorted(out, key=lambda x: x["path"])


def host(name: str) -> dict:
    """Existiert der Host in Checkmk? (Antwort mit Ordner, IP und Link-Pfad, sonst ``exists: False``.)"""
    cfg = configured()
    n = str(name or "").strip()
    if not _HOST.match(n):
        raise HTTPException(422, "Hostname ungültig")
    st, js = request(cfg, "GET", f"/objects/host_config/{urllib.parse.quote(n)}")
    if st == 404:
        return {"exists": False, "host_name": n}
    if st != 200:
        raise _fail(st, js)
    ext = (js or {}).get("extensions", {})
    attrs = ext.get("attributes", {})
    return {"exists": True, "host_name": (js or {}).get("id", n), "folder": ext.get("folder", ""), "ipaddress": attrs.get("ipaddress", ""),
            "labels": attrs.get("labels", {})}


def create_host(name: str, ip: str = "", folder: str = "", labels: Optional[dict] = None, location_tag: str = "") -> dict:
    """Host nur mit Host-Check (Ping) anlegen: kein Agent, kein SNMP. Die Änderung bleibt ausstehend (Aktivierung in Checkmk)."""
    cfg = configured()
    n = str(name or "").strip()
    if not _HOST.match(n):
        raise HTTPException(422, "Hostname ungültig (erlaubt: Buchstaben, Ziffern, _ . -)")
    ip = str(ip or "").strip().split("/")[0]
    attrs: dict = {"tag_agent": "no-agent", "tag_snmp_ds": "no-snmp", "labels": {"source": "strippenwerk", **(labels or {})}}
    if ip:
        if not re.match(r"^[0-9a-fA-F:.]{3,45}$", ip):
            raise HTTPException(422, "IP-Adresse ungültig")
        attrs["ipaddress"] = ip
        attrs["tag_address_family"] = "ip-v6-only" if ":" in ip else "ip-v4-only"
    tag = str(location_tag or "").strip()
    if tag:                                                    # Tag-Gruppe ``location``; ob der Wert existiert, prüft Checkmk beim Anlegen
        if not re.match(r"^[A-Za-z0-9_\-]{1,40}$", tag):
            raise HTTPException(422, "Standort-Tag ungültig")
        attrs["tag_location"] = tag
    st, js = request(cfg, "POST", "/domain-types/host_config/collections/all?bake_agent=false",
                     {"host_name": n, "folder": normalize_folder(folder or cfg["default_folder"]), "attributes": attrs})
    if st == 400 and "already" in _detail(js).lower():
        raise HTTPException(409, "Der Host existiert in Checkmk bereits")
    if st == 400 and tag and ("tag-group" in _detail(js).lower() or "tag_location" in _detail(js)):      # z. B. „Invalid value for tag-group 'Location'“
        raise HTTPException(422, f"Das Standort-Tag „{tag}“ gibt es in Checkmk nicht")
    if st not in (200, 201):
        raise _fail(st, js)
    return {"host_name": n, "folder": normalize_folder(folder or cfg["default_folder"]), "ping_only": True, "pending_activation": True, "location_tag": tag}


# ── Host-Zustände (Up/Down) ──────────────────────────────────────────────────

STATE_TTL = 60                                                  # Sekunden; die Geräteliste soll Checkmk nicht bei jedem Blättern fragen
_STATES = {0: "up", 1: "down", 2: "unreach"}
_state_cache: dict = {}                                         # (Adresse, User) -> (Zeit, {hostname klein: Zustand})


def _no_reply(output: str) -> bool:
    """Meldet der Ping, dass gar nichts zurückkommt?"""
    return "lost 100%" in output or output.startswith("No IP packet received")


def _services(cfg: dict, description: str) -> dict:
    """``{hostname (klein): (Zustand, Ausgabe)}`` für alle Services mit diesem Namen."""
    query = urllib.parse.quote(json.dumps({"op": "=", "left": "description", "right": description}))
    st, js = request(cfg, "GET", f"/domain-types/service/collections/all?columns=host_name&columns=state&columns=plugin_output&query={query}", timeout=10)
    if st != 200:
        raise _fail(st, js)
    out = {}
    for x in (js or {}).get("value", []):
        e = x.get("extensions", {})
        out[str(e.get("host_name") or "").lower()] = (e.get("state"), str(e.get("plugin_output") or ""))
    return out


def host_states() -> dict:
    """Zustand aller für den User sichtbaren Hosts: ``{hostname (klein): up|down|unreach|pending}``.

    Checkmk kann per Regel einen Ausfall als UP anzeigen („Host-Status-Übersetzung“). Deshalb zählt zusätzlich der Ping selbst:
    1. ``Check_MK`` hat per SNMP oder Agent Daten geholt: up. (Ein Fehlschlag allein heißt nicht down – oft ist nur SNMP/Agent falsch eingerichtet.)
    2. sonst entscheidet der Service ``PING``, falls es ihn gibt,
    3. sonst die Ping-Meldung des Hosts.
    """
    cfg = configured()
    key = (cfg["api_url"], cfg["user"])
    hit = _state_cache.get(key)
    if hit and time.monotonic() - hit[0] < STATE_TTL:
        return hit[1]
    st, js = request(cfg, "GET", "/domain-types/host/collections/all?columns=name&columns=state&columns=has_been_checked&columns=plugin_output", timeout=10)
    if st != 200:
        raise _fail(st, js)
    ping_lost = {n: state == 2 and _no_reply(o) for n, (state, o) in _services(cfg, "PING").items()}
    answered = {n for n, (state, o) in _services(cfg, "Check_MK").items() if state != 3 and ("[snmp] Success" in o or "[agent] Success" in o)}
    out = {}
    for h in (js or {}).get("value", []):
        e = h.get("extensions", {})
        name = str(e.get("name") or h.get("id") or "").lower()
        state = _STATES.get(e.get("state"), "pending") if e.get("has_been_checked", 1) else "pending"
        if state == "up" and name not in answered and ping_lost.get(name, _no_reply(str(e.get("plugin_output") or ""))):
            state = "down"
        out[name] = state
    _state_cache[key] = (time.monotonic(), out)
    return out


# ── Ausstehende Änderungen und Aktivierung ───────────────────────────────────

def site_name(cfg: Optional[dict] = None) -> str:
    """Name der Checkmk-Site: letztes Pfadstück der API-Adresse (``http://host/test`` → ``test``)."""
    cfg = cfg or settings()
    return urllib.parse.urlparse(cfg["api_url"]).path.strip("/").split("/")[-1]


def pending() -> dict:
    """Ausstehende Änderungen in Checkmk, getrennt nach eigenen (vom Strippenwerk-User) und fremden."""
    cfg = configured()
    st, js = request(cfg, "GET", "/domain-types/activation_run/collections/pending_changes")
    if st != 200:
        raise _fail(st, js)
    changes = [{"user": str(c.get("user_id") or ""), "text": str(c.get("text") or c.get("action_name") or ""), "time": c.get("time") or ""}
               for c in (js or {}).get("value", [])]
    own = [c for c in changes if c["user"] == cfg["user"]]
    return {"count": len(changes), "own": len(own), "foreign": len(changes) - len(own), "changes": changes[:50], "site": site_name(cfg)}


def activate() -> dict:
    """Ausstehende Änderungen aktivieren – nur wenn es keine fremden gibt. Wartet auf den Abschluss."""
    cfg = configured()
    p = pending()
    if not p["count"]:
        return {"activated": False, "message": "Es stehen keine Änderungen an.", **p}
    if p["foreign"]:
        users = sorted({c["user"] for c in p["changes"] if c["user"] != cfg["user"]})
        raise HTTPException(409, f"Es gibt {p['foreign']} fremde ausstehende Änderung(en) von {', '.join(users) or 'anderen Benutzern'} – "
                                 "bitte in Checkmk prüfen und dort aktivieren.")
    st, js = request(cfg, "POST", "/domain-types/activation_run/actions/activate-changes/invoke",
                     {"redirect": False, "sites": [p["site"]], "force_foreign_changes": False}, headers={"If-Match": "*"}, timeout=60)
    if st == 409:
        raise HTTPException(409, "In Checkmk läuft gerade eine Aktivierung – bitte kurz warten und erneut versuchen.")
    if st not in (200, 201, 202):
        raise _fail(st, js)
    act_id = (js or {}).get("id")
    if act_id:
        st2, js2 = request(cfg, "GET", f"/objects/activation_run/{urllib.parse.quote(str(act_id))}/actions/wait-for-completion/invoke", timeout=120)
        if st2 not in (200, 204):
            raise _fail(st2, js2)
    return {"activated": True, "message": f"{p['count']} Änderung(en) aktiviert.", "count": p["count"], "site": p["site"]}


# ── Downtimes ────────────────────────────────────────────────────────────────

def set_downtime(host_names: list[str], start, end, comment: str) -> dict:
    """Host-Downtime je Host setzen (wirkt sofort, ohne Aktivierung). Liefert ``{"set": [...], "failed": [{host_name, error}]}``."""
    cfg = configured()
    done, failed = [], []
    for name in host_names:
        if not _HOST.match(name):
            failed.append({"host_name": name, "error": "Hostname ungültig"})
            continue
        st, js = request(cfg, "POST", "/domain-types/downtime/collections/host",
                         {"downtime_type": "host", "host_name": name, "start_time": start.isoformat(), "end_time": end.isoformat(), "comment": comment})
        if st in (200, 201, 204):
            done.append(name)
        else:
            failed.append({"host_name": name, "error": f"{st}: {_detail(js)}"})
    return {"set": done, "failed": failed}
