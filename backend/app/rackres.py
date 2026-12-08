"""HE-Reservierungen im Rack: freigehaltene Höheneinheiten gelten beim Einbauen von Geräten als belegt.

Wie bei Port-Reservierungen kommt eine Rückfrage (409 ``rack_reserved``); mit ``use_reserved`` wird trotzdem eingebaut und die
überschneidende Reservierung freigegeben (Audit-Log). Reservierungen für genau den Auftrag, in dem geplant wird, sind kein Konflikt.
Abgelaufene (until < heute) zählen nicht mehr."""
from __future__ import annotations

import time
from typing import Optional

from fastapi import HTTPException

from . import audit, db
from .rackmount import sides


def today() -> str:
    return time.strftime("%Y-%m-%d")


def active(location_id: int) -> list[dict]:
    return db.rows("""SELECT r.*, w.number AS wo_number FROM rack_reservations r LEFT JOIN workorders w ON w.id = r.workorder_id
                      WHERE r.location_id = ? AND (r.until IS NULL OR r.until >= ?) ORDER BY r.position""", (location_id, today()))


def overlapping(location_id: int, mount_side: str, position: Optional[int], height: int, workorder_id: Optional[int] = None,
                exclude_id: int = 0) -> list[dict]:
    """Gültige Reservierungen, die sich mit HE-Bereich und Einbauseite überschneiden."""
    if not position:
        return []
    top = position + height - 1
    out = []
    for r in active(location_id):
        if r["id"] == exclude_id or (workorder_id and r["workorder_id"] == workorder_id):
            continue
        if not (sides(r["mount_side"]) & sides(mount_side)):
            continue
        if r["position"] <= top and position <= r["position"] + r["height_u"] - 1:
            out.append(r)
    return out


def describe(r: dict) -> str:
    return f"HE {r['position']}–{r['position'] + r['height_u'] - 1} reserviert für „{r['purpose']}“ ({r['reserved_by']}" + (f", bis {r['until']}" if r["until"] else "") + ")"


def check(location_id: int, orientation: str, mount_side: str, position: Optional[int], height: int, *, use_reserved: bool, by: str,
          workorder_id: Optional[int] = None, dry_run: bool = False) -> list[dict]:
    """Rückfrage bei reservierten HE; nur 19-Zoll-Einbau (horizontal) mit Position wird geprüft."""
    if orientation != "horizontal":
        return []
    hits = overlapping(location_id, mount_side, position, height, workorder_id)
    if not hits:
        return []
    if not use_reserved:
        raise HTTPException(409, detail={"code": "rack_reserved", "message": "; ".join(describe(r) for r in hits) + ". Trotzdem einbauen? Die Reservierung wird dabei freigegeben.",
                                         "reservations": [{"id": r["id"], "position": r["position"], "height_u": r["height_u"], "purpose": r["purpose"],
                                                           "reserved_by": r["reserved_by"], "until": r["until"]} for r in hits]})
    if not dry_run:
        for r in hits:
            db.execute("DELETE FROM rack_reservations WHERE id = ?", (r["id"],))
            audit.log(by, "rack_reservation.override", "location", location_id, f"{describe(r)} freigegeben")
    return hits
