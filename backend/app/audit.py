"""Audit-Log: wer hat wann was geändert (Tabelle audit_log)."""
from __future__ import annotations

import contextvars
import time
from typing import Optional

from . import db


# Request-ID der laufenden Aktion (setzt die Middleware je API-Aufruf); außerhalb eines Aufrufs (Hintergrundjobs) leer
request_id_var: contextvars.ContextVar = contextvars.ContextVar("request_id", default="")

MAX_VALUE = 500          # längere Werte (z. B. Notizen) werden im Change-Log gekürzt


def log(actor: str, action: str, entity: str = "", entity_id: object = "", detail: str = "") -> int:
    """Schreibt einen Audit-Eintrag und liefert dessen ID."""
    return db.execute(
        "INSERT INTO audit_log(ts, actor, action, entity, entity_id, detail, request_id) VALUES (?,?,?,?,?,?,?)",
        (time.time(), actor or "?", action, entity, str(entity_id), detail[:2000], request_id_var.get()),
    )


def _show(v: object) -> Optional[str]:
    if v is None:
        return None
    if isinstance(v, bool):
        return "ja" if v else "nein"
    s = str(v)
    return s if len(s) <= MAX_VALUE else s[:MAX_VALUE] + " …"


def diff(before: dict, after: dict, labels: Optional[dict] = None, fields: Optional[list] = None) -> list[dict]:
    """Geänderte Felder zwischen zwei Zuständen: ``[{field, label, old, new}]``. Gleichwertige Werte (``1`` und ``"1"``, ``None`` und ``""``) gelten als gleich."""
    labels = labels or {}
    out = []
    for f in fields or list(after):
        if f not in before or f not in after:
            continue
        o, n = _show(before[f]), _show(after[f])
        if (o or "") != (n or ""):
            out.append({"field": f, "label": labels.get(f, f), "old": o, "new": n})
    return out


def log_changes(actor: str, action: str, entity: str, entity_id: object, detail: str, changes: list[dict]) -> int:
    """Audit-Eintrag mit Vorher/Nachher je Feld (``changes`` aus :func:`diff`)."""
    aid = log(actor, action, entity, entity_id, detail)
    if changes:
        with db._lock, db.conn() as c:
            c.executemany("INSERT INTO audit_changes(audit_id, field, label, old, new) VALUES (?,?,?,?,?)",
                          [(aid, ch["field"], ch.get("label") or ch["field"], _show(ch.get("old")), _show(ch.get("new"))) for ch in changes])
    return aid


def log_deleted(actor: str, action: str, entity: str, entity_id: object, detail: str, row: dict, labels: dict, extra: Optional[dict] = None) -> int:
    """Audit-Eintrag für eine Löschung: die zuletzt gespeicherten Werte (``old``) stehen im Change-Log, ``new`` ist leer.
    ``labels``: Feld -> Beschriftung (nur diese Felder werden festgehalten); ``extra``: weitere Angaben, z. B. ``{"Ports": 24}``."""
    before = {k: row.get(k) for k in labels}
    changes = diff(before, {k: None for k in before}, labels, list(labels))
    for label, value in (extra or {}).items():
        changes.append({"field": "extra:" + label, "label": label, "old": value, "new": None})
    return log_changes(actor, action, entity, entity_id, detail, changes)


def with_changes(entries: list[dict]) -> list[dict]:
    """Hängt an Audit-Einträge ihre Feldänderungen an (``changes``)."""
    if not entries:
        return entries
    ids = [e["id"] for e in entries]
    by: dict = {}
    for i in range(0, len(ids), 500):
        part = ids[i:i + 500]
        for r in db.rows(f"SELECT audit_id, field, label, old, new FROM audit_changes WHERE audit_id IN ({','.join('?' * len(part))}) ORDER BY id", tuple(part)):
            by.setdefault(r["audit_id"], []).append({"field": r["field"], "label": r["label"], "old": r["old"], "new": r["new"]})
    return [{**e, "changes": by.get(e["id"], [])} for e in entries]


def object_history(entity: str, entity_id: object, limit: int = 100, offset: int = 0) -> list[dict]:
    """Änderungen an einem Objekt (neueste zuerst), nur Einträge mit Feldänderungen."""
    rows = db.rows("SELECT * FROM audit_log WHERE entity = ? AND entity_id = ? AND id IN (SELECT audit_id FROM audit_changes) ORDER BY id DESC LIMIT ? OFFSET ?",
                   (entity, str(entity_id), max(1, min(limit, 500)), max(0, offset)))
    return with_changes(rows)


def recent(limit: int = 200, actor: Optional[str] = None, entity: Optional[str] = None) -> list[dict]:
    where, args = [], []
    if actor:
        where.append("actor = ?"); args.append(actor)
    if entity:
        where.append("entity = ?"); args.append(entity)
    sql = "SELECT * FROM audit_log" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY id DESC LIMIT ?"
    return db.rows(sql, (*args, max(1, min(limit, 1000))))


def _like(v: str) -> str:
    """Sonderzeichen für LIKE ... ESCAPE '!' entschärfen."""
    return v.replace("!", "!!").replace("%", "!%").replace("_", "!_")


def day_start(day: str, end: bool = False) -> float:
    """``JJJJ-MM-TT`` (Ortszeit des Servers) -> Zeitstempel; ``end`` = Ende dieses Tages (exklusiv). ``ValueError`` bei ungültigem Datum."""
    t = time.mktime(time.strptime(day, "%Y-%m-%d"))
    return t + 86400 if end else t


def search(q: str = "", actor: str = "", action: str = "", entity: str = "", date_from: str = "", date_to: str = "",
           limit: int = 200, offset: int = 0, request_id: str = "") -> list[dict]:
    """Audit-Einträge mit Suche und Filtern (alle Bedingungen sind UND-verknüpft).

    ``q``: Freitext, jedes Wort muss in Benutzer, Aktion, Objekt oder Detail vorkommen (Groß-/Kleinschreibung egal für ASCII).
    ``actor``: exakter Benutzername. ``action``: Aktion oder Präfix (``workorder`` findet ``workorder.create`` …).
    ``entity``: Objektart. ``date_from``/``date_to``: ``JJJJ-MM-TT``, beide Tage eingeschlossen."""
    where, args = [], []
    for word in q.split():
        where.append("(actor LIKE ? ESCAPE '!' OR action LIKE ? ESCAPE '!' OR entity LIKE ? ESCAPE '!' OR entity_id LIKE ? ESCAPE '!' OR detail LIKE ? ESCAPE '!' OR request_id LIKE ? ESCAPE '!')")
        args += ["%" + _like(word) + "%"] * 6
    if request_id:
        where.append("request_id = ?"); args.append(request_id.strip())
    if actor:
        where.append("actor = ?"); args.append(actor)
    if action:
        where.append("action LIKE ? ESCAPE '!'"); args.append(_like(action.strip()) + "%")
    if entity:
        where.append("entity = ?"); args.append(entity)
    if date_from:
        where.append("ts >= ?"); args.append(day_start(date_from))
    if date_to:
        where.append("ts < ?"); args.append(day_start(date_to, end=True))
    sql = "SELECT * FROM audit_log" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY id DESC LIMIT ? OFFSET ?"
    return db.rows(sql, (*args, max(1, min(limit, 1000)), max(0, offset)))


def facets() -> dict:
    """Werte für die Auswahllisten der Filter: Benutzer, Aktionen, Objektarten."""
    col = lambda c: [r[c] for r in db.rows(f"SELECT DISTINCT {c} FROM audit_log WHERE {c} != '' ORDER BY {c} LIMIT 500")]  # noqa: E731
    return {"actors": col("actor"), "actions": col("action"), "entities": col("entity")}
