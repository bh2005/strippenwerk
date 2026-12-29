"""Wartungsverträge: Laufzeit, Kündigungstermin, automatische Verlängerung und Status.

Laufzeit: ``end_date`` ist das Ende der ersten Laufzeit. Mit ``renew_months`` verlängert sich der Vertrag automatisch um so viele Monate,
wenn er nicht bis ``notice_months`` vor dem Laufzeitende gekündigt wird. Der nächste **Kündigungstermin** ist daher das Ende der laufenden
Laufzeit minus Kündigungsfrist; ist er schon verstrichen, verlängert sich der Vertrag und es zählt der Termin der nächsten Laufzeit.

Status:

* ``notice``       der nächste Kündigungstermin liegt innerhalb von ``remind_days`` (bei Verträgen mit Verlängerung)
* ``ending``       der Vertrag läuft ohne Verlängerung innerhalb von ``remind_days`` aus
* ``expired``      abgelaufen (ohne Verlängerung); bleibt sichtbar, bis er abgeschaltet oder verlängert wird
* ``active``       läuft, nichts zu tun (auch unbefristet)
* ``not_started``  beginnt erst
* ``inactive``     abgeschaltet
"""
from __future__ import annotations

from datetime import date
from typing import Optional

from . import access, db
from .auth import Principal
from .inspections import add_months

STATUS = {"notice": "Kündigungstermin naht", "ending": "läuft aus", "expired": "abgelaufen", "active": "läuft", "not_started": "beginnt erst",
          "inactive": "abgeschaltet"}
ATTENTION = ("notice", "ending", "expired")
OBJECT_TYPES = ("device",)
VALID = ("notice", "ending", "active")          # Verträge, die ein Gerät gerade abdecken


def evaluate(c: dict, today: Optional[date] = None) -> dict:
    today = today or date.today()
    out = {"term_end": None, "notice_by": None, "action_date": None, "days_left": None, "status": "active"}
    end = date.fromisoformat(c["end_date"]) if c.get("end_date") else None
    renew, notice = c.get("renew_months") or 0, c.get("notice_months") or 0
    if end and renew:
        deadline = add_months(end, -notice)
        while deadline < today:                  # Termin verstrichen: Vertrag hat sich verlängert
            end = add_months(end, renew)
            deadline = add_months(end, -notice)
        out.update(term_end=end.isoformat(), notice_by=deadline.isoformat(), action_date=deadline.isoformat(), days_left=(deadline - today).days)
    elif end:
        out.update(term_end=end.isoformat(), action_date=end.isoformat(), days_left=(end - today).days)
    if not c["active"]:
        out["status"] = "inactive"
    elif c.get("start_date") and date.fromisoformat(c["start_date"]) > today:
        out["status"] = "not_started"
    elif end and not renew and end < today:
        out["status"] = "expired"
    elif out["days_left"] is not None and out["days_left"] <= c["remind_days"]:
        out["status"] = "notice" if renew else "ending"
    return out


_SQL = """SELECT c.*, s.code AS site_code, k.name AS contact_name, k.org AS contact_org, k.email AS contact_email, k.phone AS contact_phone,
       (SELECT COUNT(*) FROM maintenance_contract_objects o WHERE o.contract_id = c.id) AS object_count,
       (SELECT COUNT(*) FROM inspection_plans p WHERE p.contract_id = c.id) AS plan_count
FROM maintenance_contracts c LEFT JOIN sites s ON s.id = c.site_id LEFT JOIN contacts k ON k.id = c.contact_id"""


def company(c: dict) -> str:
    """Anzeigename der Firma: Organisation oder Name des Kontakts, sonst der freie Text."""
    return c.get("contact_org") or c.get("contact_name") or c.get("contractor") or ""


def _full(r: dict, today: Optional[date]) -> dict:
    return {**r, **evaluate(r, today), "company": company(r)}


def get(cid: int, today: Optional[date] = None) -> Optional[dict]:
    r = db.row(f"{_SQL} WHERE c.id = ?", (cid,))
    return _full(r, today) if r else None


def visible_clause(me: Principal) -> tuple[str, list]:
    """Standortlose Verträge sehen nur globale Benutzer."""
    vs = access.visible_sites(me)
    if vs is None:
        return "", []
    cl, args = access.sites_clause(me, "c.site_id")
    return cl, args


def overview(me: Principal, site_id: Optional[int] = None, status: str = "", q: str = "", today: Optional[date] = None) -> list[dict]:
    where, args = ["1 = 1"], []
    cl, a2 = visible_clause(me)
    if cl:
        where.append(cl); args += a2
    if site_id:
        where.append("c.site_id = ?"); args.append(site_id)
    if q.strip():
        where.append("(c.title LIKE ? OR c.number LIKE ? OR c.contractor LIKE ? OR c.scope LIKE ? OR k.name LIKE ? OR k.org LIKE ?)")
        args += [f"%{q.strip()}%"] * 6
    rows = [_full(r, today) for r in db.rows(f"{_SQL} WHERE {' AND '.join(where)}", tuple(args))]
    if status == "attention":
        rows = [r for r in rows if r["status"] in ATTENTION]
    elif status:
        rows = [r for r in rows if r["status"] == status]
    rank = {"expired": 0, "notice": 1, "ending": 1, "active": 2, "not_started": 3, "inactive": 4}   # Kündigung und Auslaufen gemeinsam nach Datum
    rows.sort(key=lambda r: (rank[r["status"]], r["action_date"] or "9999", r["title"].casefold()))
    return rows


def objects(cid: int) -> list[dict]:
    rows = db.rows("""SELECT o.object_type, o.object_id, d.hostname, d.type AS device_type, d.status AS device_status, s.code AS site_code
                      FROM maintenance_contract_objects o JOIN devices d ON d.id = o.object_id
                      LEFT JOIN locations l ON l.id = d.location_id LEFT JOIN sites s ON s.id = l.site_id
                      WHERE o.contract_id = ? AND o.object_type = 'device' ORDER BY d.hostname COLLATE NOCASE""", (cid,))
    return rows


def covering(object_type: str, object_id: int, today: Optional[date] = None) -> list[dict]:
    """Verträge, die ein Objekt abdecken (alle Status), gültige zuerst."""
    rows = [_full(r, today) for r in db.rows(f"""{_SQL} JOIN maintenance_contract_objects o ON o.contract_id = c.id
                                                 WHERE o.object_type = ? AND o.object_id = ?""", (object_type, object_id))]
    rows.sort(key=lambda r: (r["status"] not in VALID, r["title"].casefold()))
    return rows


def uncovered(me: Principal, today: Optional[date] = None) -> list[dict]:
    """Geräte, die in einem Vertrag stehen, aber keinen gültigen mehr haben (alle abgelaufen, abgeschaltet oder noch nicht begonnen)."""
    where, args = ["o.object_type = 'device'"], []
    cl, a2 = access.device_clause(me, "d")
    if cl:
        where.append(cl); args += a2
    rows = db.rows(f"""SELECT o.object_id, o.contract_id, d.hostname, s.code AS site_code, l.site_id
                       FROM maintenance_contract_objects o JOIN devices d ON d.id = o.object_id
                       LEFT JOIN locations l ON l.id = d.location_id LEFT JOIN sites s ON s.id = l.site_id
                       WHERE {' AND '.join(where)} AND d.status <> 'retired'""", tuple(args))
    status = {}
    by_dev: dict[int, dict] = {}
    for r in rows:
        if r["contract_id"] not in status:
            status[r["contract_id"]] = get(r["contract_id"], today)
        c = status[r["contract_id"]]
        e = by_dev.setdefault(r["object_id"], {"device_id": r["object_id"], "hostname": r["hostname"], "site_code": r["site_code"],
                                               "site_id": r["site_id"], "valid": False, "contracts": []})
        e["valid"] = e["valid"] or c["status"] in VALID
        e["contracts"].append({"id": c["id"], "title": c["title"], "status": c["status"]})
    out = [e for e in by_dev.values() if not e["valid"]]
    out.sort(key=lambda e: (e["site_code"] or "", e["hostname"].casefold()))
    return out
