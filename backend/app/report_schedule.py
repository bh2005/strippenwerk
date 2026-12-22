"""Wiederkehrender E-Mail-Versand von Berichtsvorlagen (täglich, wöchentlich, monatlich).

Der Versand läuft mit den Rechten des Eigentümers der Vorlage (nicht des Empfängers) und nur, solange dessen Konto aktiv ist. Ein
Hintergrund-Thread prüft jede Minute, ob ein Termin fällig ist; je Termin wird höchstens einmal gesendet (auch bei Fehlern – der Fehler steht
in der Vorlage, „Jetzt senden“ wiederholt manuell)."""
from __future__ import annotations

import json
import logging
import threading
import time
from datetime import datetime, timedelta
from typing import Optional

from fastapi import HTTPException

from . import audit, db, mailer, reports
from .auth import Principal, parse_areas, parse_roles, scope_map
from .config import settings

log = logging.getLogger("opp.reports")
SCHEDULES = ("daily", "weekly", "monthly")
MAX_ATTACHMENT = 10 * 1024 * 1024
_bg_started = False


def parse_time(s: str) -> tuple[int, int]:
    try:
        h, m = s.split(":")
        h, m = int(h), int(m)
    except (ValueError, AttributeError):
        raise HTTPException(400, "Uhrzeit muss wie 06:30 angegeben werden")
    if not (0 <= h <= 23 and 0 <= m <= 59):
        raise HTTPException(400, "Uhrzeit muss zwischen 00:00 und 23:59 liegen")
    return h, m


def last_slot(schedule: str, send_time: str, weekday: int, monthday: int, now: datetime) -> datetime:
    """Letzter Termin des Zeitplans, der nicht nach ``now`` liegt."""
    h, m = parse_time(send_time)
    today = now.replace(hour=h, minute=m, second=0, microsecond=0)
    if schedule == "daily":
        return today if today <= now else today - timedelta(days=1)
    if schedule == "weekly":
        slot = today - timedelta(days=(now.weekday() - weekday) % 7)
        return slot if slot <= now else slot - timedelta(days=7)
    if schedule == "monthly":
        day = max(1, min(28, monthday))
        slot = today.replace(day=day)
        if slot <= now:
            return slot
        prev = (today.replace(day=1) - timedelta(days=1)).replace(day=day)
        return prev
    raise HTTPException(400, f"Zeitplan '{schedule}' ist ungültig (erlaubt: {', '.join(SCHEDULES)})")


def next_slot(schedule: str, send_time: str, weekday: int, monthday: int, now: datetime) -> datetime:
    """Nächster Termin nach ``now`` (für die Anzeige)."""
    cur = last_slot(schedule, send_time, weekday, monthday, now)
    probe = cur + timedelta(hours=1)
    while True:
        nxt = last_slot(schedule, send_time, weekday, monthday, probe)
        if nxt > now:
            return nxt
        probe += timedelta(days=1)


def _owner(name: str) -> Optional[Principal]:
    u = db.row("SELECT * FROM users WHERE username = ?", (name,))
    if not u or not u["active"]:
        return None
    return Principal("user", u["username"], set(parse_roles(u["roles"])), user_id=u["id"], scopes=scope_map(u["id"]),
                     areas=set(parse_areas(u["areas"])), lan=bool(u["lan_access"]))


def send_template(t: dict, by: str = "Zeitplan") -> str:
    """Erzeugt den Bericht und mailt ihn an die Empfänger der Vorlage; liefert den Statustext, wirft HTTPException bei Fehlern."""
    me = _owner(t["owner"])
    if not me:
        raise HTTPException(409, f"Eigentümer „{t['owner']}“ ist nicht (mehr) aktiv – Bericht nicht erzeugt")
    cfg = mailer.require_enabled()
    to = mailer.check_recipients(json.loads(t["recipients"]), cfg)
    content, mime, ext = reports.render(t["dataset"], json.loads(t["params"]), json.loads(t["columns"]), t["format"], t["name"], me)
    if len(content) > MAX_ATTACHMENT:
        raise HTTPException(413, f"Der Bericht ist mit {len(content) // 1024 // 1024} MB zu groß für eine E-Mail (Grenze {MAX_ATTACHMENT // 1024 // 1024} MB) – Filter einengen")
    rows = max(0, content.count(b"\n") - 1) if ext == "csv" else None
    fname = f"{t['name']}-{time.strftime('%Y%m%d')}.{ext}".replace("/", "_").replace("\\", "_")
    text = (f"Anbei der Bericht „{t['name']}“ ({reports.LABELS.get(t['dataset'], t['dataset'])}, {ext.upper()}) vom {time.strftime('%d.%m.%Y %H:%M')}.\n"
            + (f"Zeilen: {rows}\n" if rows is not None else "") + "\nDiese Nachricht wurde von Strippenwerk automatisch erzeugt.")
    mailer.send(cfg, to, f"Strippenwerk-Bericht: {t['name']}", text, attachments=[(fname, content, mime)])
    return f"gesendet an {len(to)} Empfänger ({by})"


def _record(tid: int, status: str, sent_at: float) -> None:
    db.execute("UPDATE report_templates SET last_sent_at = ?, last_status = ? WHERE id = ?", (sent_at, status[:300], tid))


def run_due(now: Optional[datetime] = None) -> int:
    """Sendet alle fälligen Berichte; liefert die Zahl der versuchten Sendungen."""
    now = now or datetime.now()
    n = 0
    for t in db.rows("SELECT * FROM report_templates WHERE schedule != ''"):
        try:
            slot = last_slot(t["schedule"], t["send_time"], t["weekday"], t["monthday"], now)
        except HTTPException:
            continue
        if t["last_sent_at"] is not None and t["last_sent_at"] >= slot.timestamp():
            continue
        n += 1
        try:
            status = "ok: " + send_template(t)
        except HTTPException as e:
            status = f"Fehler: {e.detail}"
        except Exception as e:                                          # Thread darf nie sterben
            log.exception("Berichtsversand %s", t["name"])
            status = f"Fehler: {type(e).__name__}: {e}"
        _record(t["id"], status, now.timestamp())
        audit.log("Zeitplan", "report.send", t["dataset"], t["id"], f"{t['name']}: {status}")
    return n


def start_background(interval: float = 60.0) -> None:
    global _bg_started
    if _bg_started or not settings.report_background:
        return
    _bg_started = True

    def loop() -> None:
        time.sleep(90)
        while True:
            try:
                run_due()
            except Exception:
                log.exception("Berichtsversand")
            time.sleep(interval)

    threading.Thread(target=loop, daemon=True, name="report-schedule").start()
