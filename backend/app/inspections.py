"""Wartungs- und Prüffristen: Fälligkeit je Prüfplan, Liste „fällig/überfällig“ und die Wochenmail an die Verantwortlichen.

Ein Prüfplan hängt an einem Objekt (zunächst Geräte) und hat ein Intervall in Monaten. Die nächste Fälligkeit ist die letzte Prüfung
plus Intervall; ohne Prüfung gilt ``first_due``, fehlt auch das, ist der Plan „noch nie geprüft“ und sofort fällig.

Status eines Plans:

* ``overdue``  Fälligkeit liegt vor heute
* ``due``      fällig innerhalb von ``remind_days`` Tagen
* ``ok``       später fällig
* ``never``    noch nie geprüft und kein erster Termin
* ``inactive`` abgeschaltet (wird nicht erinnert)

``defects_open``: mindestens ein Mangel aus den Prüfungen des Plans ist noch nicht als behoben eingetragen. Jede Zeile der
Mängelbeschreibung eines Protokolls wird ein eigener Punkt mit Frist und Verantwortlichem; eine spätere Prüfung ohne Mängel schließt
ihn nicht von selbst.

Die Wochenmail (mit allen offenen Mängeln) geht montags an die Bereichs-Administratoren der betroffenen Standorte und die globalen Administratoren (abbestellbar im
Profil), jeweils nur mit den Standorten, die der Empfänger sieht, und nur, wenn etwas überfällig, bald fällig oder nie geprüft ist.
"""
from __future__ import annotations

import calendar
import re
from datetime import date
from typing import Optional

from . import access, db
from .auth import Principal

KINDS = {"maintenance": "Wartung", "inspection": "Prüfung", "expert": "Sachverständigenprüfung"}
RESULTS = {"ok": "ohne Mängel", "defects": "mit Mängeln", "failed": "nicht bestanden"}
STATUS = {"overdue": "überfällig", "due": "bald fällig", "never": "noch nie geprüft", "ok": "in Ordnung", "inactive": "abgeschaltet"}
OBJECT_TYPES = ("device",)
ATTENTION = ("overdue", "due", "never")
DEFECT_STATES = ("open", "overdue", "done")


def add_months(day: date, months: int) -> date:
    """``day`` plus ``months`` Monate; der Tag wird auf das Monatsende gekürzt (31.01. + 1 = 28./29.02.)."""
    m = day.month - 1 + months
    y, m = day.year + m // 12, m % 12 + 1
    return date(y, m, min(day.day, calendar.monthrange(y, m)[1]))


def area_of_type(dtype: str) -> Optional[str]:
    """Sonderbereich eines Gerätetyps (Schreibrecht nur mit Freigabe), sonst ``None``."""
    from .lanview import LAN_TYPES
    from .routers.building import BUILDING_TYPES
    from .routers.energy import ENERGY_TYPES
    from .routers.ot import OT_TYPES
    from .routers.security import SECURITY_TYPES
    for area, types in (("lan", LAN_TYPES), ("energy", ENERGY_TYPES), ("ot", OT_TYPES), ("building", BUILDING_TYPES), ("security", SECURITY_TYPES)):
        if dtype in types:
            return area
    return None


def evaluate(plan: dict, today: Optional[date] = None) -> dict:
    """Fälligkeit und Status eines Plans; ``plan`` braucht ``last_done`` und ``open_defects`` (aus ``_PLAN_SQL``)."""
    today = today or date.today()
    last = date.fromisoformat(plan["last_done"]) if plan.get("last_done") else None
    if last:
        due = add_months(last, plan["interval_months"])
    elif plan.get("first_due"):
        due = date.fromisoformat(plan["first_due"])
    else:
        due = None
    if not plan["active"]:
        status = "inactive"
    elif due is None:
        status = "never"
    elif due < today:
        status = "overdue"
    elif (due - today).days <= plan["remind_days"]:
        status = "due"
    else:
        status = "ok"
    return {"next_due": due.isoformat() if due else None, "days_left": (due - today).days if due else None, "status": status,
            "defects_open": bool(plan.get("open_defects"))}


_PLAN_SQL = """SELECT p.*,
       (SELECT r.done_on FROM inspection_records r WHERE r.plan_id = p.id ORDER BY r.done_on DESC, r.id DESC LIMIT 1) AS last_done,
       (SELECT r.result  FROM inspection_records r WHERE r.plan_id = p.id ORDER BY r.done_on DESC, r.id DESC LIMIT 1) AS last_result,
       (SELECT COUNT(*)  FROM inspection_records r WHERE r.plan_id = p.id) AS record_count,
       (SELECT COUNT(*)  FROM inspection_defects f WHERE f.plan_id = p.id AND f.done_on IS NULL) AS open_defects,
       (SELECT c.title  FROM maintenance_contracts c WHERE c.id = p.contract_id) AS contract_title,
       (SELECT c.number FROM maintenance_contracts c WHERE c.id = p.contract_id) AS contract_number
FROM inspection_plans p"""


def plans_of(object_type: str, object_id: int, today: Optional[date] = None) -> list[dict]:
    rows = db.rows(f"{_PLAN_SQL} WHERE p.object_type = ? AND p.object_id = ? ORDER BY p.active DESC, p.title COLLATE NOCASE", (object_type, object_id))
    return [{**r, **evaluate(r, today)} for r in rows]


def plan(pid: int, today: Optional[date] = None) -> Optional[dict]:
    r = db.row(f"{_PLAN_SQL} WHERE p.id = ?", (pid,))
    return {**r, **evaluate(r, today)} if r else None


def overview(me: Principal, site_id: Optional[int] = None, status: str = "", kind: str = "", q: str = "",
             today: Optional[date] = None) -> list[dict]:
    """Alle Prüfpläne an Geräten, die ``me`` sieht, mit Fälligkeit; überfällige zuerst, dann nach Termin."""
    where, args = ["x.object_type = 'device'"], []
    cl, a2 = access.device_clause(me, "d")
    if cl:
        where.append(cl); args += a2
    if site_id:
        where.append("l.site_id = ?"); args.append(site_id)
    if kind:
        where.append("x.kind = ?"); args.append(kind)
    if q.strip():
        where.append("(x.title LIKE ? OR x.standard LIKE ? OR x.contractor LIKE ? OR d.hostname LIKE ?)"); args += [f"%{q.strip()}%"] * 4
    rows = db.rows(f"""SELECT x.*, d.hostname, d.type AS device_type, d.location_id, l.site_id, s.code AS site_code
                       FROM ({_PLAN_SQL}) x JOIN devices d ON d.id = x.object_id
                       LEFT JOIN locations l ON l.id = d.location_id LEFT JOIN sites s ON s.id = l.site_id
                       WHERE {' AND '.join(where)}""", tuple(args))
    out = []
    for r in rows:
        r.update(evaluate(r, today))
        if status == "attention" and r["status"] not in ATTENTION:
            continue
        if status and status != "attention" and r["status"] != status:
            continue
        out.append(r)
    rank = {"overdue": 0, "never": 1, "due": 2, "ok": 3, "inactive": 4}
    out.sort(key=lambda r: (rank[r["status"]], r["next_due"] or "", r["site_code"] or "", r["hostname"].casefold()))
    return out


# ── Mängel ────────────────────────────────────────────────────────────────────

def split_defects(text: str) -> list[str]:
    """Mängelbeschreibung in einzelne Punkte: eine Zeile je Mangel, Aufzählungszeichen entfallen."""
    out = (re.sub(r"^\s*(?:[-*•]|\d{1,2}[.)](?=\s))\s*", "", line).strip() for line in text.splitlines())
    return [x for x in out if x]


def defect_view(row: dict, today: Optional[date] = None) -> dict:
    today = today or date.today()
    return {**row, "overdue": bool(not row["done_on"] and row["due_on"] and date.fromisoformat(row["due_on"]) < today)}


def defects_of(plan_id: int, today: Optional[date] = None) -> list[dict]:
    """Mängel eines Plans: offene zuerst (nach Frist), dann die behobenen."""
    rows = db.rows("""SELECT f.*, r.done_on AS found_on FROM inspection_defects f JOIN inspection_records r ON r.id = f.record_id
                      WHERE f.plan_id = ? ORDER BY f.done_on IS NOT NULL, f.due_on IS NULL, f.due_on, f.id""", (plan_id,))
    return [defect_view(r, today) for r in rows]


def defects(me: Principal, site_id: Optional[int] = None, state: str = "open", q: str = "", today: Optional[date] = None) -> list[dict]:
    """Mängel an allen Geräten, die ``me`` sieht. ``state``: open | overdue | done | "" (alle)."""
    where, args = ["p.object_type = 'device'"], []
    cl, a2 = access.device_clause(me, "d")
    if cl:
        where.append(cl); args += a2
    if site_id:
        where.append("l.site_id = ?"); args.append(site_id)
    if state in ("open", "overdue"):
        where.append("f.done_on IS NULL")
    elif state == "done":
        where.append("f.done_on IS NOT NULL")
    if q.strip():
        where.append("(f.title LIKE ? OR f.assignee LIKE ? OR p.title LIKE ? OR d.hostname LIKE ?)"); args += [f"%{q.strip()}%"] * 4
    rows = db.rows(f"""SELECT f.*, r.done_on AS found_on, p.title AS plan_title, p.object_id, d.hostname, d.type AS device_type, l.site_id, s.code AS site_code
                       FROM inspection_defects f JOIN inspection_records r ON r.id = f.record_id JOIN inspection_plans p ON p.id = f.plan_id
                       JOIN devices d ON d.id = p.object_id
                       LEFT JOIN locations l ON l.id = d.location_id LEFT JOIN sites s ON s.id = l.site_id
                       WHERE {' AND '.join(where)}
                       ORDER BY f.done_on IS NOT NULL, f.due_on IS NULL, f.due_on, f.done_on DESC, s.code, d.hostname COLLATE NOCASE, f.id""", tuple(args))
    out = [defect_view(r, today) for r in rows]
    return [r for r in out if r["overdue"]] if state == "overdue" else out


# ── Wochenmail ────────────────────────────────────────────────────────────────

def _recipients(site_ids: set) -> list[dict]:
    """Globale Administratoren und die Bereichs-Administratoren der Standorte."""
    from . import notifications
    users = {u["id"]: u for u in notifications.global_admins()}
    if site_ids:
        ph = ",".join("?" * len(site_ids))
        for u in db.rows(f"""SELECT DISTINCT u.id, u.username, u.full_name, u.email, u.notify_prefs, u.roles, u.ui_prefs FROM users u
                             JOIN user_scopes s ON s.user_id = u.id WHERE u.active = 1 AND s.role = 'admin' AND s.site_id IN ({ph})""",
                         tuple(sorted(site_ids))):
            users.setdefault(u["id"], u)
    return list(users.values())


def _user_sites(u: dict) -> Optional[set]:
    """``None`` = alle Standorte (globale Rolle), sonst die Standorte des Benutzers."""
    if (u.get("roles") or "").strip(","):
        return None
    return {r["site_id"] for r in db.rows("SELECT site_id FROM user_scopes WHERE user_id = ?", (u["id"],))}


def mail_lines(items: list[dict], lang: str = "de", deals: Optional[list[dict]] = None, open_defects: Optional[list[dict]] = None) -> list[str]:
    from . import contracts, i18n
    t = lambda s, **kw: i18n.t(lang, s, **kw)                                                   # noqa: E731
    lines = []
    if items:
        lines.append(t("Wartungs- und Prüffristen – diese Prüfungen sind fällig:"))
        for key in ATTENTION:
            n = sum(1 for x in items if x["status"] == key)
            if n:
                lines.append(f"• {t(STATUS[key])}: {n}")
        for x in items[:40]:
            when = x["next_due"] or t("kein Termin")
            lines.append(t("  – {site} {host}: {title} ({kind}), fällig {when}", site=x["site_code"] or "–", host=x["hostname"], title=x["title"],
                           kind=t(KINDS[x["kind"]]), when=when) + (t(" – Mängel offen") if x["defects_open"] else ""))
        if len(items) > 40:
            lines.append(t("  … und {n} weitere", n=len(items) - 40))
    if open_defects:
        lines.append(t("Offene Mängel:"))
        for x in open_defects[:40]:
            due = t("Frist {d}", d=x["due_on"]) if x["due_on"] else t("ohne Frist")
            if x["overdue"]:
                due += t(" – überfällig")
            who = f", {x['assignee']}" if x["assignee"] else ""
            lines.append(t("  – {site} {host}: {title} ({due}{who})", site=x["site_code"] or "–", host=x["hostname"], title=x["title"], due=due, who=who))
        if len(open_defects) > 40:
            lines.append(t("  … und {n} weitere", n=len(open_defects) - 40))
    if deals:
        lines.append(t("Wartungsverträge mit Handlungsbedarf:"))
        for c in deals[:40]:
            name = " ".join(x for x in (c["number"], c["title"]) if x)
            if c["status"] == "notice":
                what = t("kündbar bis {d}, sonst Verlängerung bis {e}", d=c["notice_by"], e=add_months(date.fromisoformat(c["term_end"]), c["renew_months"]).isoformat())
            elif c["status"] == "ending":
                what = t("läuft aus am {d}", d=c["term_end"])
            else:
                what = t("abgelaufen seit {d}", d=c["term_end"])
            lines.append(t("  – {site} {name} ({company}): {what}", site=c["site_code"] or t("alle Standorte"), name=name, company=c["company"] or "–", what=what))
    lines.append(t("Details unter „Prüffristen“ und „Wartungsverträge“ in Strippenwerk.") if deals else t("Details unter „Prüffristen“ in Strippenwerk."))
    return lines


def weekly_mail(today: Optional[date] = None, force: bool = False) -> int:
    """Montags einmal je Kalenderwoche (``force``: sofort). Jeder Empfänger bekommt nur die Standorte, die er sieht
    (standortübergreifende Verträge nur globale Benutzer). Liefert die Zahl der Mails."""
    from . import cleanup, contracts, i18n, mailer, notifications
    today = today or date.today()
    key = cleanup.week_key(today)
    if not force and (today.weekday() != 0 or db.get_setting("inspection_report_week") == key):
        return 0
    db.put_settings({"inspection_report_week": key})
    items = overview(cleanup.SYSTEM, status="attention", today=today)
    deals = contracts.overview(cleanup.SYSTEM, status="attention", today=today)
    faults = defects(cleanup.SYSTEM, today=today)
    if not items and not deals and not faults:
        return 0
    link = notifications._link(mailer.settings(), "/inspections")
    sent = 0
    for u in _recipients({x["site_id"] for x in [*items, *deals, *faults] if x["site_id"]}):
        sites = _user_sites(u)
        mine = [x for x in items if sites is None or x["site_id"] in sites]
        my_deals = [c for c in deals if sites is None or (c["site_id"] is not None and c["site_id"] in sites)]
        my_faults = [x for x in faults if sites is None or x["site_id"] in sites]
        if not mine and not my_deals and not my_faults:
            continue

        def compose(lang: str, mine=mine, my_deals=my_deals, my_faults=my_faults):
            if my_faults:
                subject = i18n.t(lang, "[Strippenwerk] Prüffristen und Mängel: {n} Punkte", n=len(mine) + len(my_deals) + len(my_faults))
            elif my_deals:
                subject = i18n.t(lang, "[Strippenwerk] Prüffristen und Verträge: {n} Punkte", n=len(mine) + len(my_deals))
            else:
                subject = i18n.t(lang, "[Strippenwerk] Prüffristen: {n} Prüfungen fällig", n=len(mine))
            return subject, mail_lines(mine, lang, my_deals, my_faults)
        sites_of = {x["site_id"] for x in [*mine, *my_deals, *my_faults]}
        sent += notifications._deliver([u], "inspection_due", compose, link, "inspection_due", "report", "inspections",
                                       eligible=lambda d, sites_of=sites_of: all(notifications.can_see(d, s) for s in sites_of), wait=True) > 0
    return sent
