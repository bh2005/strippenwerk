"""Gespeicherte Filter für Listenansichten (Geräte, Kabel): persönlich oder von Administratoren für alle freigegeben."""
from __future__ import annotations

import json
import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import audit, db
from ..auth import Principal, current_principal

router = APIRouter(prefix="/api/saved-filters", tags=["saved-filters"])

VIEWS = ("devices", "cables", "workorders", "wan", "energy", "ot", "building", "security", "sites", "racks", "contacts")
MAX_PARAMS_CHARS = 2000


class FilterIn(BaseModel):
    view: str
    name: str = Field(min_length=1, max_length=60)
    params: dict
    shared: bool = False


def _clean_params(params: dict) -> dict:
    """Nur einfache Werte (Text, Zahl, Ja/Nein); leere Werte entfallen."""
    out = {}
    for k, v in params.items():
        if not isinstance(k, str) or len(k) > 40:
            raise HTTPException(400, "Ungültiger Filtername")
        if isinstance(v, (dict, list)):
            raise HTTPException(400, f"Filter „{k}“: nur einfache Werte erlaubt")
        if v is None or v == "" or v is False:
            continue
        out[k] = v
    if len(json.dumps(out, ensure_ascii=False)) > MAX_PARAMS_CHARS:
        raise HTTPException(400, "Filter ist zu umfangreich")
    return out


def _out(r: dict, me: Principal) -> dict:
    mine = r["owner"] == me.name
    return {"id": r["id"], "view": r["view"], "name": r["name"], "params": json.loads(r["params"]), "shared": bool(r["shared"]),
            "owner": r["owner"], "mine": mine, "can_delete": mine or me.is_admin}


@router.get("")
def list_filters(view: str, me: Principal = Depends(current_principal)):
    if view not in VIEWS:
        raise HTTPException(400, f"Ansicht '{view}' ist ungültig (erlaubt: {', '.join(VIEWS)})")
    rows = db.rows("SELECT * FROM saved_filters WHERE view = ? AND (owner = ? OR shared = 1) ORDER BY shared DESC, name COLLATE NOCASE", (view, me.name))
    return [_out(r, me) for r in rows]


@router.post("", status_code=201)
def save_filter(body: FilterIn, me: Principal = Depends(current_principal)):
    """Legt einen Filter an; gleicher Name beim selben Benutzer überschreibt den vorhandenen."""
    if body.view not in VIEWS:
        raise HTTPException(400, f"Ansicht '{body.view}' ist ungültig (erlaubt: {', '.join(VIEWS)})")
    name = body.name.strip()
    if not name:
        raise HTTPException(400, "Name darf nicht leer sein")
    if body.shared and not me.is_admin:
        raise HTTPException(403, "Für alle freigeben dürfen nur Administratoren")
    params = json.dumps(_clean_params(body.params), ensure_ascii=False, sort_keys=True)
    old = db.row("SELECT id FROM saved_filters WHERE view = ? AND owner = ? AND name = ?", (body.view, me.name, name))
    if old:
        db.execute("UPDATE saved_filters SET params = ?, shared = ? WHERE id = ?", (params, int(body.shared), old["id"]))
        fid = old["id"]
    else:
        fid = db.execute("INSERT INTO saved_filters(view, name, params, owner, shared, created_at) VALUES (?,?,?,?,?,?)",
                         (body.view, name, params, me.name, int(body.shared), time.time()))
    audit.log(me.name, "filter.save", body.view, fid, f"{name}{' (für alle)' if body.shared else ''}")
    return _out(db.row("SELECT * FROM saved_filters WHERE id = ?", (fid,)), me)


@router.delete("/{fid}")
def delete_filter(fid: int, me: Principal = Depends(current_principal)):
    r = db.row("SELECT * FROM saved_filters WHERE id = ?", (fid,))
    if not r or (r["owner"] != me.name and not r["shared"] and not me.is_admin):
        raise HTTPException(404, "Filter nicht gefunden")                     # fremde persönliche Filter nicht verraten
    if r["owner"] != me.name and not me.is_admin:
        raise HTTPException(403, "Nur eigene Filter oder Administratoren dürfen löschen")
    db.execute("DELETE FROM saved_filters WHERE id = ?", (fid,))
    audit.log(me.name, "filter.delete", r["view"], fid, r["name"])
    return {"ok": True}
