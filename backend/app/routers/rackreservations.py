"""HE-Reservierungen verwalten (Planer am Standort des Racks)."""
from __future__ import annotations

import re
import time
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from .. import access, audit, db, rackmount, rackres
from ..auth import Principal, current_principal
from ..schemas import CONTAINER_KINDS
from . import masterdata, workorders

router = APIRouter(prefix="/api/rack-reservations", tags=["he-reservierungen"])
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class RackReservationIn(BaseModel):
    location_id: int
    position: int = Field(ge=1, le=100)
    height_u: int = Field(default=1, ge=1, le=50)
    mount_side: str = "both"
    purpose: str = Field(min_length=1, max_length=200)
    until: Optional[str] = None
    workorder_id: Optional[int] = None


def _loc(me: Principal, location_id: int) -> dict:
    loc = db.row("SELECT * FROM locations WHERE id = ?", (location_id,))
    if not loc:
        raise HTTPException(404, "Location nicht gefunden")
    access.require_read(me, loc["site_id"], "Rack")
    if loc["kind"] not in CONTAINER_KINDS:
        raise HTTPException(400, "Das ist kein Rack, Wandgehäuse oder Schaltschrank")
    return loc


def _may_plan(me: Principal, loc: dict) -> bool:
    return me.kind == "user" and me.has_at(loc["site_id"], "planer")


def _validate(me: Principal, body: RackReservationIn, loc: dict, exclude_id: int = 0) -> tuple:
    if body.mount_side not in rackmount.SIDE_LABEL:
        raise HTTPException(400, "Einbauseite: front, rear oder both")
    until = body.until or None
    if until and (not DATE_RE.match(until) or until < rackres.today()):
        raise HTTPException(400, "„Reserviert bis“: Datum als JJJJ-MM-TT, nicht in der Vergangenheit")
    top = body.position + body.height_u - 1
    if loc["rack_units"] and top > loc["rack_units"]:
        raise HTTPException(400, f"Passt nicht ins Rack ({loc['rack_units']} HE): HE {body.position}–{top}")
    wid = None
    if body.workorder_id:
        w = workorders._wo_or_404(body.workorder_id, me)
        wid = w["id"]
    hit = rackmount.rack_conflicts(loc, "horizontal", body.mount_side, "", body.position, body.height_u)
    if hit:
        raise HTTPException(409, f"HE {body.position}–{top} ist belegt durch {rackmount.describe(hit[0])}")
    other = rackres.overlapping(loc["id"], body.mount_side, body.position, body.height_u, exclude_id=exclude_id)
    if other:
        raise HTTPException(409, "Schon reserviert: " + rackres.describe(other[0]))
    return until, wid


def _out(r: dict) -> dict:
    return {"id": r["id"], "location_id": r["location_id"], "location": masterdata.location_path(r["location_id"]),
            "position": r["position"], "height_u": r["height_u"], "mount_side": r["mount_side"], "purpose": r["purpose"],
            "reserved_by": r["reserved_by"], "until": r["until"], "created_at": r["created_at"],
            "expired": bool(r["until"] and r["until"] < rackres.today()),
            "workorder": {"id": r["workorder_id"], "number": r.get("wo_number")} if r["workorder_id"] else None}


@router.get("")
def list_rack_reservations(location_id: Optional[int] = None, q: Optional[str] = Query(None, max_length=100), expired: Optional[bool] = None,
                           me: Principal = Depends(current_principal)):
    where, args = [], []
    if location_id:
        where.append("r.location_id = ?"); args.append(location_id)
    if q:
        where.append("(r.purpose LIKE ? OR r.reserved_by LIKE ?)"); args += [f"%{q}%"] * 2
    if expired is True:
        where.append("r.until IS NOT NULL AND r.until < ?"); args.append(rackres.today())
    elif expired is False:
        where.append("(r.until IS NULL OR r.until >= ?)"); args.append(rackres.today())
    w = ("WHERE " + " AND ".join(where)) if where else ""
    rows = db.rows(f"""SELECT r.*, w.number AS wo_number, l.site_id FROM rack_reservations r JOIN locations l ON l.id = r.location_id
                       LEFT JOIN workorders w ON w.id = r.workorder_id {w} ORDER BY r.purpose COLLATE NOCASE, r.location_id, r.position""", tuple(args))
    return [_out(r) for r in rows if access.can_read_site(me, r["site_id"])]


@router.post("", status_code=201)
def create_rack_reservation(body: RackReservationIn, me: Principal = Depends(current_principal)):
    loc = _loc(me, body.location_id)
    if not _may_plan(me, loc):
        raise HTTPException(403, "Reservieren dürfen Planer am Standort des Racks")
    until, wid = _validate(me, body, loc)
    rid = db.execute("""INSERT INTO rack_reservations(location_id, position, height_u, mount_side, purpose, reserved_by, workorder_id, until, created_at)
                        VALUES (?,?,?,?,?,?,?,?,?)""",
                     (loc["id"], body.position, body.height_u, body.mount_side, body.purpose.strip(), me.name, wid, until, time.time()))
    audit.log(me.name, "rack_reservation.create", "location", loc["id"], f"HE {body.position}–{body.position + body.height_u - 1} für „{body.purpose.strip()}“")
    return _out(db.row("SELECT r.*, w.number AS wo_number FROM rack_reservations r LEFT JOIN workorders w ON w.id = r.workorder_id WHERE r.id = ?", (rid,)))


def _get(me: Principal, rid: int) -> tuple:
    r = db.row("SELECT * FROM rack_reservations WHERE id = ?", (rid,))
    if not r:
        raise HTTPException(404, "Reservierung nicht gefunden")
    loc = _loc(me, r["location_id"])
    if not (_may_plan(me, loc) or (me.kind == "user" and r["reserved_by"].casefold() == me.name.casefold())):
        raise HTTPException(403, "Nur Planer am Standort oder wer reserviert hat")
    return r, loc


@router.put("/{rid}")
def update_rack_reservation(rid: int, body: RackReservationIn, me: Principal = Depends(current_principal)):
    r, loc = _get(me, rid)
    if body.location_id != r["location_id"]:
        raise HTTPException(400, "Das Rack einer Reservierung lässt sich nicht ändern – bitte neu anlegen")
    until, wid = _validate(me, body, loc, exclude_id=rid)
    db.execute("UPDATE rack_reservations SET position=?, height_u=?, mount_side=?, purpose=?, workorder_id=?, until=? WHERE id=?",
               (body.position, body.height_u, body.mount_side, body.purpose.strip(), wid, until, rid))
    audit.log(me.name, "rack_reservation.update", "location", loc["id"], f"„{body.purpose.strip()}“")
    return _out(db.row("SELECT r.*, w.number AS wo_number FROM rack_reservations r LEFT JOIN workorders w ON w.id = r.workorder_id WHERE r.id = ?", (rid,)))


@router.delete("/{rid}")
def delete_rack_reservation(rid: int, me: Principal = Depends(current_principal)):
    r, loc = _get(me, rid)
    db.execute("DELETE FROM rack_reservations WHERE id = ?", (rid,))
    audit.log(me.name, "rack_reservation.delete", "location", loc["id"], f"HE {r['position']}: „{r['purpose']}“ ({r['reserved_by']})")
    return {"ok": True}
