"""Journal: Einträge mit Art (Info/Erfolg/Warnung/Fehler) an Geräten, Locations und Kabeln – wie bei NetBox, bleiben mit dem Objekt erhalten."""
from __future__ import annotations

import time
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import access, audit, db
from ..auth import Principal, current_principal

router = APIRouter(prefix="/api/journal", tags=["journal"])

OBJECT_TYPES = ("device", "location", "cable")
KINDS = ("info", "success", "warning", "danger")


class JournalIn(BaseModel):
    object_type: str
    object_id: int
    kind: str = "info"
    comment: str = Field(min_length=1, max_length=4000)


def _site_of(object_type: str, object_id: int) -> Optional[int]:
    """Standort des Objekts; 404, wenn es das Objekt nicht gibt."""
    if object_type == "device":
        if not db.row("SELECT 1 AS x FROM devices WHERE id = ?", (object_id,)):
            raise HTTPException(404, "Objekt nicht gefunden")
        return access.site_of_device(object_id)
    if object_type == "location":
        r = db.row("SELECT site_id FROM locations WHERE id = ?", (object_id,))
        if not r:
            raise HTTPException(404, "Objekt nicht gefunden")
        return r["site_id"]
    if object_type == "cable":
        c = db.row("SELECT port_a_id FROM cables WHERE id = ?", (object_id,))
        if not c:
            raise HTTPException(404, "Objekt nicht gefunden")
        return access.site_of_port(c["port_a_id"])
    raise HTTPException(400, f"Objektart '{object_type}' ist ungültig (erlaubt: {', '.join(OBJECT_TYPES)})")


def _can_write(me: Principal, site_id: Optional[int]) -> bool:
    return access.can_write_site(me, site_id) or me.has_at(site_id, "planer", "freigeber", "techniker")


def _out(r: dict, me: Principal, site_id: Optional[int]) -> dict:
    return {"id": r["id"], "object_type": r["object_type"], "object_id": r["object_id"], "kind": r["kind"], "comment": r["comment"],
            "created_by": r["created_by"], "created_at": r["created_at"],
            "can_delete": r["created_by"] == me.name or access.can_write_site(me, site_id)}


@router.get("")
def list_entries(object_type: str, object_id: int, me: Principal = Depends(current_principal)):
    site = _site_of(object_type, object_id)
    access.require_read(me, site, "Objekt")
    rows = db.rows("SELECT * FROM journal_entries WHERE object_type = ? AND object_id = ? ORDER BY created_at DESC, id DESC", (object_type, object_id))
    return {"can_write": _can_write(me, site), "entries": [_out(r, me, site) for r in rows]}


@router.post("", status_code=201)
def add_entry(body: JournalIn, me: Principal = Depends(current_principal)):
    if body.kind not in KINDS:
        raise HTTPException(400, f"Art '{body.kind}' ist ungültig (erlaubt: {', '.join(KINDS)})")
    site = _site_of(body.object_type, body.object_id)
    access.require_read(me, site, "Objekt")
    if not _can_write(me, site):
        raise HTTPException(403, "Keine Berechtigung für diesen Standort")
    eid = db.execute("INSERT INTO journal_entries(object_type, object_id, kind, comment, created_by, created_at) VALUES (?,?,?,?,?,?)",
                     (body.object_type, body.object_id, body.kind, body.comment.strip(), me.name, time.time()))
    audit.log(me.name, "journal.add", body.object_type, body.object_id, f"{body.kind}: {body.comment.strip()[:80]}")
    return _out(db.row("SELECT * FROM journal_entries WHERE id = ?", (eid,)), me, site)


@router.delete("/{eid}")
def delete_entry(eid: int, me: Principal = Depends(current_principal)):
    r = db.row("SELECT * FROM journal_entries WHERE id = ?", (eid,))
    if not r:
        raise HTTPException(404, "Eintrag nicht gefunden")
    try:
        site = _site_of(r["object_type"], r["object_id"])
    except HTTPException:
        site = None
    if not (r["created_by"] == me.name or access.can_write_site(me, site)):
        raise HTTPException(403, "Nur die eigenen Einträge oder Administratoren dürfen löschen")
    db.execute("DELETE FROM journal_entries WHERE id = ?", (eid,))
    audit.log(me.name, "journal.delete", r["object_type"], r["object_id"], f"Eintrag {eid} ({r['created_by']})")
    return {"ok": True}
