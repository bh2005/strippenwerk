"""Module (wie NetBox): Steckmodule (SFP), Linecards und Netzteile als eigene Objekte an einem Gerät.

Ein Modulmodell (Katalog) hat eine Port-Vorlage. Beim Einbau in einen Schacht entstehen die Ports; der Schachtname steckt im Portnamen
(``{bay}``), ein Zähler als ``{n}``. Ausgebaut werden darf ein Modul nur, wenn keiner seiner Ports verkabelt ist."""
from __future__ import annotations

import json
import sqlite3
import time
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import access, audit, db
from ..access import require_writer
from ..auth import Principal, current_principal, require_master_write
from ..schemas import PORT_MEDIA, POE_CLASSES

router = APIRouter(prefix="/api", tags=["module"])

KINDS = ("sfp", "linecard", "psu", "other")
MAX_MODULE_PORTS = 256


class ModulePortGroup(BaseModel):
    """Gleichartige Ports eines Moduls. ``pattern`` enthält ``{bay}`` (Schacht) und bei mehr als einem Port ``{n}`` (Zähler)."""
    pattern: str = Field(min_length=1, max_length=64)
    start: int = Field(default=1, ge=0)
    count: int = Field(default=1, ge=1, le=MAX_MODULE_PORTS)
    medium: str = "RJ45"
    speed_mbps: Optional[int] = Field(default=None, ge=0)
    poe: str = ""
    dual: bool = False
    back_suffix: str = Field(default="-back", max_length=16)


class ModuleModelIn(BaseModel):
    vendor: str = Field(default="", max_length=80)
    model: str = Field(min_length=1, max_length=120)
    kind: str = "sfp"
    article_no: str = Field(default="", max_length=60)
    description: str = Field(default="", max_length=500)
    ports: list[ModulePortGroup] = Field(default_factory=list, max_length=20)
    note: str = Field(default="", max_length=500)
    active: bool = True


class ModuleIn(BaseModel):
    model_id: int
    bay: str = Field(min_length=1, max_length=40)
    serial: str = Field(default="", max_length=80)
    note: str = Field(default="", max_length=300)


class ModuleUpdate(BaseModel):
    serial: str = Field(default="", max_length=80)
    note: str = Field(default="", max_length=300)


def _check_model(body: ModuleModelIn) -> None:
    if body.kind not in KINDS:
        raise HTTPException(400, f"Art '{body.kind}' ist ungültig (erlaubt: {', '.join(KINDS)})")
    total = 0
    for g in body.ports:
        if g.medium not in PORT_MEDIA:
            raise HTTPException(400, f"Medium '{g.medium}' ist ungültig")
        if g.poe not in POE_CLASSES:
            raise HTTPException(400, f"PoE '{g.poe}' ist ungültig")
        if g.count > 1 and "{n}" not in g.pattern:
            raise HTTPException(400, f"Port-Muster „{g.pattern}“: bei mehr als einem Port wird {{n}} als Zähler gebraucht")
        total += g.count * (2 if g.dual else 1)
    if total > MAX_MODULE_PORTS:
        raise HTTPException(400, f"Ein Modul darf höchstens {MAX_MODULE_PORTS} Ports haben")


def _model_out(r: dict) -> dict:
    return {"id": r["id"], "vendor": r["vendor"], "model": r["model"], "kind": r["kind"], "article_no": r["article_no"],
            "description": r["description"], "ports": json.loads(r["ports"] or "[]"), "note": r["note"], "active": bool(r["active"]),
            "port_total": sum(g.get("count", 1) * (2 if g.get("dual") else 1) for g in json.loads(r["ports"] or "[]")),
            "installed": r.get("installed", 0)}


@router.get("/module-models")
def list_module_models(kind: str = "", all: bool = False, _: Principal = Depends(current_principal)):
    where, args = [], []
    if kind:
        where.append("m.kind = ?"); args.append(kind)
    if not all:
        where.append("m.active = 1")
    rows = db.rows("SELECT m.*, (SELECT COUNT(*) FROM device_modules d WHERE d.model_id = m.id) AS installed FROM module_models m"
                   + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY m.kind, m.vendor COLLATE NOCASE, m.model COLLATE NOCASE", tuple(args))
    return [_model_out(r) for r in rows]


def _ports_json(body: ModuleModelIn) -> str:
    return json.dumps([g.model_dump() for g in body.ports], ensure_ascii=False)


@router.post("/module-models", status_code=201)
def create_module_model(body: ModuleModelIn, me: Principal = Depends(require_master_write)):
    _check_model(body)
    now = time.time()
    try:
        mid = db.execute("INSERT INTO module_models(vendor, model, kind, article_no, description, ports, note, active, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                         (body.vendor.strip(), body.model.strip(), body.kind, body.article_no.strip(), body.description.strip(), _ports_json(body), body.note.strip(), int(body.active), now, now))
    except sqlite3.IntegrityError:
        raise HTTPException(409, f"Das Modulmodell „{body.vendor} {body.model}“ gibt es schon") from None
    audit.log(me.name, "modulemodel.create", "module_model", mid, f"{body.vendor} {body.model}")
    return _model_out(db.row("SELECT * FROM module_models WHERE id = ?", (mid,)))


@router.put("/module-models/{mid}")
def update_module_model(mid: int, body: ModuleModelIn, me: Principal = Depends(require_master_write)):
    if not db.row("SELECT 1 AS x FROM module_models WHERE id = ?", (mid,)):
        raise HTTPException(404, "Modulmodell nicht gefunden")
    _check_model(body)
    try:
        db.execute("UPDATE module_models SET vendor=?, model=?, kind=?, article_no=?, description=?, ports=?, note=?, active=?, updated_at=? WHERE id=?",
                   (body.vendor.strip(), body.model.strip(), body.kind, body.article_no.strip(), body.description.strip(), _ports_json(body), body.note.strip(), int(body.active), time.time(), mid))
    except sqlite3.IntegrityError:
        raise HTTPException(409, f"Das Modulmodell „{body.vendor} {body.model}“ gibt es schon") from None
    audit.log(me.name, "modulemodel.update", "module_model", mid, f"{body.vendor} {body.model}")
    return _model_out(db.row("SELECT * FROM module_models WHERE id = ?", (mid,)))


@router.delete("/module-models/{mid}")
def delete_module_model(mid: int, me: Principal = Depends(require_master_write)):
    r = db.row("SELECT * FROM module_models WHERE id = ?", (mid,))
    if not r:
        raise HTTPException(404, "Modulmodell nicht gefunden")
    n = db.row("SELECT COUNT(*) AS n FROM device_modules WHERE model_id = ?", (mid,))["n"]
    if n:
        raise HTTPException(409, f"Das Modulmodell ist in {n} Geräten eingebaut und lässt sich nicht löschen (stattdessen auf inaktiv setzen)")
    db.execute("DELETE FROM module_models WHERE id = ?", (mid,))
    audit.log(me.name, "modulemodel.delete", "module_model", mid, f"{r['vendor']} {r['model']}")
    return {"ok": True}


# ── Module an Geräten ────────────────────────────────────────────────────────

def _module_out(r: dict) -> dict:
    return {"id": r["id"], "device_id": r["device_id"], "model_id": r["model_id"], "bay": r["bay"], "serial": r["serial"], "note": r["note"],
            "vendor": r["vendor"], "model": r["model"], "kind": r["kind"], "port_count": r["port_count"], "cabled_ports": r["cabled_ports"],
            "created_by": r["created_by"], "created_at": r["created_at"]}


_SELECT = """SELECT d.*, m.vendor, m.model, m.kind,
                    (SELECT COUNT(*) FROM ports p WHERE p.module_id = d.id) AS port_count,
                    (SELECT COUNT(*) FROM ports p WHERE p.module_id = d.id
                        AND EXISTS (SELECT 1 FROM cables c WHERE c.port_a_id = p.id OR c.port_b_id = p.id)) AS cabled_ports
             FROM device_modules d JOIN module_models m ON m.id = d.model_id"""


@router.get("/devices/{did}/modules")
def list_modules(did: int, me: Principal = Depends(current_principal)):
    if did < 0 or not db.row("SELECT 1 AS x FROM devices WHERE id = ?", (did,)):
        raise HTTPException(404, "Gerät nicht gefunden")
    access.require_read(me, access.site_of_device(did), "Gerät")
    rows = db.rows(_SELECT + " WHERE d.device_id = ? ORDER BY d.bay COLLATE NOCASE", (did,))
    return [_module_out(r) for r in rows]


def _expand(groups: list[dict], bay: str) -> list[tuple[str, int, str, Optional[int], str, bool, str]]:
    """Portnamen eines Moduls: (name, idx, medium, speed, poe, dual-Rückseite, Peer-Name)."""
    out = []
    for g in groups:
        for i in range(g.get("start", 1), g.get("start", 1) + g.get("count", 1)):
            name = g["pattern"].replace("{bay}", bay).replace("{n}", str(i))
            out.append((name, i, g.get("medium", "RJ45"), g.get("speed_mbps"), g.get("poe", "") or "", False, ""))
            if g.get("dual"):
                out.append((name + g.get("back_suffix", "-back"), i, g.get("medium", "RJ45"), g.get("speed_mbps"), "", True, name))
    return out


@router.post("/devices/{did}/modules", status_code=201)
def install_module(did: int, body: ModuleIn, me: Principal = Depends(require_writer)):
    dev = db.row("SELECT * FROM devices WHERE id = ?", (did,))
    if did < 0 or not dev:
        raise HTTPException(404, "Gerät nicht gefunden")
    access.require_write(me, access.site_of_device(did))
    model = db.row("SELECT * FROM module_models WHERE id = ?", (body.model_id,))
    if not model:
        raise HTTPException(400, "Modulmodell nicht gefunden")
    if not model["active"]:
        raise HTTPException(400, "Das Modulmodell ist inaktiv")
    bay = body.bay.strip()
    if not bay:
        raise HTTPException(400, "Schacht darf nicht leer sein")
    specs = _expand(json.loads(model["ports"] or "[]"), bay)
    try:
        with db._lock, db.conn() as c:
            mid = c.execute("INSERT INTO device_modules(device_id, model_id, bay, serial, note, created_by, created_at) VALUES (?,?,?,?,?,?,?)",
                            (did, model["id"], bay, body.serial.strip(), body.note.strip(), me.name, time.time())).lastrowid
            ids: dict[str, int] = {}
            for name, idx, medium, speed, poe, is_back, peer in specs:
                try:
                    pid = c.execute("INSERT INTO ports(device_id, name, idx, medium, speed_mbps, poe, module_id) VALUES (?,?,?,?,?,?,?)",
                                    (did, name, idx, medium, speed, poe, mid)).lastrowid
                except sqlite3.IntegrityError:
                    raise HTTPException(409, f"Der Port „{name}“ gibt es an diesem Gerät schon – anderen Schacht wählen") from None
                ids[name] = pid
                if is_back:
                    c.execute("UPDATE ports SET peer_port_id = ? WHERE id = ?", (ids[peer], pid))
                    c.execute("UPDATE ports SET peer_port_id = ? WHERE id = ?", (pid, ids[peer]))
    except sqlite3.IntegrityError:
        raise HTTPException(409, f"Im Schacht „{bay}“ steckt schon ein Modul") from None
    audit.log(me.name, "module.install", "device", did, f"{model['vendor']} {model['model']} in {bay}: {len(specs)} Ports")
    return _module_out(db.row(_SELECT + " WHERE d.id = ?", (mid,)))


def _module_or_404(mid: int, me: Principal, write: bool) -> dict:
    m = db.row("SELECT * FROM device_modules WHERE id = ?", (mid,))
    if not m:
        raise HTTPException(404, "Modul nicht gefunden")
    site = access.site_of_device(m["device_id"])
    access.require_read(me, site, "Modul")
    if write:
        access.require_write(me, site)
    return m


@router.put("/modules/{mid}")
def update_module(mid: int, body: ModuleUpdate, me: Principal = Depends(require_writer)):
    _module_or_404(mid, me, True)
    db.execute("UPDATE device_modules SET serial = ?, note = ? WHERE id = ?", (body.serial.strip(), body.note.strip(), mid))
    audit.log(me.name, "module.update", "module", mid, body.serial.strip())
    return _module_out(db.row(_SELECT + " WHERE d.id = ?", (mid,)))


@router.delete("/modules/{mid}")
def remove_module(mid: int, me: Principal = Depends(require_writer)):
    m = _module_or_404(mid, me, True)
    cabled = db.rows("""SELECT p.name FROM ports p WHERE p.module_id = ?
                        AND EXISTS (SELECT 1 FROM cables c WHERE c.port_a_id = p.id OR c.port_b_id = p.id) ORDER BY p.name""", (mid,))
    if cabled:
        names = ", ".join(r["name"] for r in cabled[:5]) + (" …" if len(cabled) > 5 else "")
        raise HTTPException(409, f"Ausbau nicht möglich: {len(cabled)} Ports sind verkabelt ({names}). Erst die Kabel entfernen")
    with db._lock, db.conn() as c:
        c.execute("UPDATE ports SET peer_port_id = NULL WHERE peer_port_id IN (SELECT id FROM ports WHERE module_id = ?)", (mid,))
        c.execute("DELETE FROM ports WHERE module_id = ?", (mid,))
        c.execute("DELETE FROM device_modules WHERE id = ?", (mid,))
    audit.log(me.name, "module.remove", "device", m["device_id"], f"Schacht {m['bay']}")
    return {"ok": True}
