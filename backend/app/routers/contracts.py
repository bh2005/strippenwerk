"""Wartungsverträge: anlegen, ändern, löschen; Geräte zuordnen; Übersicht mit Kündigungsterminen und Geräten ohne gültigen Vertrag.

Ein Vertrag gehört zu einem Standort oder ist standortübergreifend (dann nur für globale Benutzer). Lesen darf, wer den Standort sieht;
anlegen, ändern, Geräte zuordnen und die Kosten sehen nur Administratoren (global oder des Standorts). Geräte eines Sonderbereichs lassen
sich nur mit dessen Freigabe zuordnen."""
from __future__ import annotations

import time
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import access, audit, contracts, db, inspections
from ..auth import Principal, current_principal
from .inspections import AREA_NAMES

router = APIRouter(prefix="/api/contracts", tags=["contracts"])

FIELDS = ("site_id", "number", "title", "contact_id", "contractor", "scope", "response_time", "start_date", "end_date", "notice_months",
          "renew_months", "annual_cost", "document_ref", "remind_days", "active", "note")


class ContractIn(BaseModel):
    site_id: Optional[int] = None
    number: str = Field("", max_length=80)
    title: str = Field(min_length=1, max_length=200)
    contact_id: Optional[int] = None
    contractor: str = Field("", max_length=200)
    scope: str = Field("", max_length=4000)
    response_time: str = Field("", max_length=120)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    notice_months: int = Field(0, ge=0, le=60)
    renew_months: int = Field(0, ge=0, le=120)
    annual_cost: Optional[float] = Field(None, ge=0)
    document_ref: str = Field("", max_length=500)
    remind_days: int = Field(90, ge=0, le=730)
    active: bool = True
    note: str = Field("", max_length=4000)


class ObjectIn(BaseModel):
    object_type: str = "device"
    object_id: int


def _may_write(me: Principal, site_id: Optional[int]) -> bool:
    return access.can_write_site(me, site_id) if site_id else me.can_write_master


def _out(c: dict, me: Principal) -> dict:
    may = _may_write(me, c["site_id"])
    return {**c, "annual_cost": c["annual_cost"] if may else None, "can_write": may}


def _load(cid: int, me: Principal) -> dict:
    c = contracts.get(cid)
    if not c or not (access.can_read_site(me, c["site_id"]) if c["site_id"] else access.visible_sites(me) is None):
        raise HTTPException(404, "Vertrag nicht gefunden")
    return c


def _require_write(me: Principal, site_id: Optional[int]) -> None:
    if not _may_write(me, site_id):
        raise HTTPException(403, "Wartungsverträge pflegen nur Administratoren des Standorts"
                            if site_id else "Standortübergreifende Verträge pflegen nur globale Administratoren")


def _validate(body: ContractIn, me: Principal) -> dict:
    v = body.model_dump()
    if body.site_id is not None:
        if not db.row("SELECT 1 AS x FROM sites WHERE id = ?", (body.site_id,)):
            raise HTTPException(404, "Standort nicht gefunden")
        access.require_read(me, body.site_id, "Standort")
    if body.contact_id is not None and not db.row("SELECT 1 AS x FROM contacts WHERE id = ?", (body.contact_id,)):
        raise HTTPException(404, "Kontakt nicht gefunden")
    if body.start_date and body.end_date and body.end_date < body.start_date:
        raise HTTPException(400, "Das Vertragsende liegt vor dem Beginn")
    if body.renew_months and not body.end_date:
        raise HTTPException(400, "Eine automatische Verlängerung braucht ein Laufzeitende")
    for k in ("start_date", "end_date"):
        v[k] = v[k].isoformat() if v[k] else None
    for k in ("number", "title", "contractor", "scope", "response_time", "document_ref", "note"):
        v[k] = v[k].strip()
    v["active"] = int(v["active"])
    return v


@router.get("")
def list_contracts(site_id: Optional[int] = None, status: str = "", q: str = "", me: Principal = Depends(current_principal)):
    """Verträge mit Status und nächstem Termin; dazu die Geräte, die in einem Vertrag stehen, aber keinen gültigen mehr haben."""
    if status and status not in (*contracts.STATUS, "attention"):
        raise HTTPException(400, f"Status '{status}' ist ungültig")
    rows = contracts.overview(me, site_id, status, q)
    counts = {k: 0 for k in contracts.STATUS}
    for r in contracts.overview(me, site_id, "", q) if status else rows:
        counts[r["status"]] += 1
    gaps = [g for g in contracts.uncovered(me) if not site_id or g["site_id"] == site_id]
    return {"items": [_out(r, me) for r in rows], "counts": counts, "uncovered": gaps,
            "can_create": me.can_write_master or bool(me.admin_sites)}


@router.get("/for")
def for_object(object_type: str, object_id: int, me: Principal = Depends(current_principal)):
    """Verträge eines Objekts und die Verträge, denen man es zuordnen darf."""
    obj = _object(object_type, object_id, me)
    mine = [_out(c, me) for c in contracts.covering(object_type, object_id)
            if (access.can_read_site(me, c["site_id"]) if c["site_id"] else access.visible_sites(me) is None)]
    linked = {c["id"] for c in mine}
    may_area = not obj["area"] or me.can_see(obj["area"])
    choices = [{"id": c["id"], "title": c["title"], "number": c["number"], "company": c["company"], "status": c["status"]}
               for c in contracts.overview(me) if c["id"] not in linked and c["site_id"] in (None, obj["site_id"])
               and _may_write(me, c["site_id"]) and c["status"] != "inactive"] if may_area else []
    return {"contracts": mine, "choices": choices}


def _object(object_type: str, object_id: int, me: Principal) -> dict:
    if object_type not in contracts.OBJECT_TYPES:
        raise HTTPException(400, f"Objektart '{object_type}' ist ungültig (erlaubt: {', '.join(contracts.OBJECT_TYPES)})")
    d = db.row("SELECT d.id, d.type, d.hostname, l.site_id FROM devices d LEFT JOIN locations l ON l.id = d.location_id WHERE d.id = ?", (object_id,))
    if not d:
        raise HTTPException(404, "Objekt nicht gefunden")
    access.require_read(me, d["site_id"], "Objekt")
    return {"site_id": d["site_id"], "area": inspections.area_of_type(d["type"]), "name": d["hostname"]}


@router.get("/{cid}")
def get_contract(cid: int, me: Principal = Depends(current_principal)):
    c = _load(cid, me)
    plans = db.rows("""SELECT p.id, p.title, p.object_id, d.hostname FROM inspection_plans p JOIN devices d ON d.id = p.object_id
                       WHERE p.contract_id = ? AND p.object_type = 'device' ORDER BY d.hostname COLLATE NOCASE, p.title""", (cid,))
    objs = [o for o in contracts.objects(cid)]
    return {**_out(c, me), "objects": objs, "plans": plans}


@router.post("", status_code=201)
def create_contract(body: ContractIn, me: Principal = Depends(current_principal)):
    v = _validate(body, me)
    _require_write(me, v["site_id"])
    now = time.time()
    cid = db.execute(f"INSERT INTO maintenance_contracts({', '.join(FIELDS)}, created_by, created_at, updated_at) VALUES ({','.join('?' * (len(FIELDS) + 3))})",
                     (*[v[k] for k in FIELDS], me.name, now, now))
    audit.log(me.name, "contract.create", "contract", cid, f"{v['number']} {v['title']}".strip())
    return get_contract(cid, me)


@router.put("/{cid}")
def update_contract(cid: int, body: ContractIn, me: Principal = Depends(current_principal)):
    c = _load(cid, me)
    _require_write(me, c["site_id"])
    v = _validate(body, me)
    _require_write(me, v["site_id"])
    if v["site_id"] != c["site_id"] and v["site_id"] is not None:
        other = db.row("""SELECT COUNT(*) AS n FROM maintenance_contract_objects o JOIN devices d ON d.id = o.object_id
                          LEFT JOIN locations l ON l.id = d.location_id WHERE o.contract_id = ? AND (l.site_id IS NULL OR l.site_id <> ?)""",
                       (cid, v["site_id"]))["n"]
        if other:
            raise HTTPException(409, f"{other} zugeordnete Geräte stehen an einem anderen Standort")
    changed = [k for k in FIELDS if v[k] != c[k]]
    if changed:
        db.execute(f"UPDATE maintenance_contracts SET {', '.join(f'{k} = ?' for k in changed)}, updated_at = ? WHERE id = ?",
                   (*[v[k] for k in changed], time.time(), cid))
        audit.log(me.name, "contract.update", "contract", cid, f"{c['title']}: {', '.join(changed)}")
    return get_contract(cid, me)


@router.delete("/{cid}")
def delete_contract(cid: int, me: Principal = Depends(current_principal)):
    c = _load(cid, me)
    _require_write(me, c["site_id"])
    db.execute("DELETE FROM maintenance_contracts WHERE id = ?", (cid,))
    audit.log(me.name, "contract.delete", "contract", cid, f"{c['number']} {c['title']} ({c['object_count']} Geräte, {c['plan_count']} Prüfpläne)".strip())
    return {"ok": True}


@router.post("/{cid}/objects", status_code=201)
def add_object(cid: int, body: ObjectIn, me: Principal = Depends(current_principal)):
    c = _load(cid, me)
    _require_write(me, c["site_id"])
    obj = _object(body.object_type, body.object_id, me)
    if obj["area"] and not me.can_see(obj["area"]):
        raise HTTPException(403, f"Dieses Gerät erfordert die Freigabe für den Bereich {AREA_NAMES[obj['area']]}")
    if c["site_id"] and obj["site_id"] != c["site_id"]:
        raise HTTPException(400, "Das Gerät steht an einem anderen Standort als der Vertrag")
    if db.row("SELECT 1 AS x FROM maintenance_contract_objects WHERE contract_id = ? AND object_type = ? AND object_id = ?",
              (cid, body.object_type, body.object_id)):
        raise HTTPException(409, "Das Gerät ist dem Vertrag schon zugeordnet")
    db.execute("INSERT INTO maintenance_contract_objects(contract_id, object_type, object_id, created_by, created_at) VALUES (?,?,?,?,?)",
               (cid, body.object_type, body.object_id, me.name, time.time()))
    audit.log(me.name, "contract.add_object", body.object_type, body.object_id, f"Vertrag {c['number'] or c['title']}")
    return get_contract(cid, me)


@router.delete("/{cid}/objects/{object_type}/{object_id}")
def remove_object(cid: int, object_type: str, object_id: int, me: Principal = Depends(current_principal)):
    c = _load(cid, me)
    _require_write(me, c["site_id"])
    obj = _object(object_type, object_id, me)
    if obj["area"] and not me.can_see(obj["area"]):
        raise HTTPException(403, f"Dieses Gerät erfordert die Freigabe für den Bereich {AREA_NAMES[obj['area']]}")
    db.execute("DELETE FROM maintenance_contract_objects WHERE contract_id = ? AND object_type = ? AND object_id = ?", (cid, object_type, object_id))
    db.execute("UPDATE inspection_plans SET contract_id = NULL WHERE contract_id = ? AND object_type = ? AND object_id = ?", (cid, object_type, object_id))
    audit.log(me.name, "contract.remove_object", object_type, object_id, f"Vertrag {c['number'] or c['title']}")
    return get_contract(cid, me)
