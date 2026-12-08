"""Kabelbündel: Name + Beschreibung gruppiert Kabel (Trunk mit 24 Kabeln, Leerrohr, Steigleitung …)."""
from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import access, audit, db
from ..access import require_writer
from ..auth import Principal, current_principal
from ..cablespec import spec_text

router = APIRouter(prefix="/api/bundles", tags=["kabelbündel"])


class BundleIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)


class BundleCablesIn(BaseModel):
    cable_ids: list[int] = Field(min_length=1, max_length=1000)


def _get(bid: int) -> dict:
    b = db.row("SELECT * FROM cable_bundles WHERE id = ?", (bid,))
    if not b:
        raise HTTPException(404, "Kabelbündel nicht gefunden")
    return b


def _summary(bid: int) -> str:
    """Aufbau des Bündels aus den Kabeln, z. B. "3x (1×300 mm²)" oder "2x (4×16 mm²), 1x (1×35 mm²)"; Kabel ohne Aufbau bleiben außen vor."""
    rows = db.rows("""SELECT core_count, cross_section_mm2, SUM(COALESCE(parallel_count, 1)) AS n FROM cables
                      WHERE bundle_id = ? AND cross_section_mm2 IS NOT NULL GROUP BY core_count, cross_section_mm2
                      ORDER BY n DESC, cross_section_mm2 DESC""", (bid,))
    return ", ".join(spec_text(r["n"], r["core_count"], r["cross_section_mm2"]) for r in rows)


def _out(b: dict, count: int) -> dict:
    return {"id": b["id"], "name": b["name"], "description": b["description"], "created_by": b["created_by"],
            "created_at": b["created_at"], "cable_count": count, "summary": _summary(b["id"])}


@router.get("")
def list_bundles(me: Principal = Depends(current_principal)):
    rows = db.rows("""SELECT b.*, (SELECT COUNT(*) FROM cables c WHERE c.bundle_id = b.id) AS n
                      FROM cable_bundles b ORDER BY b.name COLLATE NOCASE""")
    return [_out(r, r["n"]) for r in rows]


@router.get("/{bid}")
def get_bundle(bid: int, me: Principal = Depends(current_principal)):
    """Bündel mit seinen Kabeln (Kabelnummer, Typ, Länge, beide Enden)."""
    b = _get(bid)
    cables = db.rows(
        """SELECT c.id, c.cable_label, c.cable_type, c.parallel_count, c.core_count, c.cross_section_mm2, c.length_m, c.color,
                  da.hostname AS a_host, pa.name AS a_port, db_.hostname AS b_host, pb.name AS b_port
           FROM cables c JOIN ports pa ON pa.id = c.port_a_id JOIN devices da ON da.id = pa.device_id
                         JOIN ports pb ON pb.id = c.port_b_id JOIN devices db_ ON db_.id = pb.device_id
           WHERE c.bundle_id = ? ORDER BY c.cable_label COLLATE NOCASE, c.id""", (bid,))
    for c in cables:
        c["spec"] = spec_text(c["parallel_count"], c["core_count"], c["cross_section_mm2"])
    return {**_out(b, len(cables)), "cables": cables}


def _unique(name: str, bid: int = 0) -> str:
    name = name.strip()
    if not name:
        raise HTTPException(400, "Name fehlt")
    if db.row("SELECT 1 AS x FROM cable_bundles WHERE name = ? AND id <> ?", (name, bid)):
        raise HTTPException(409, f"Ein Kabelbündel „{name}“ gibt es schon")
    return name


@router.post("", status_code=201)
def create_bundle(body: BundleIn, me: Principal = Depends(require_writer)):
    name = _unique(body.name)
    bid = db.execute("INSERT INTO cable_bundles(name, description, created_by, created_at) VALUES (?,?,?,?)",
                     (name, body.description.strip(), me.name, time.time()))
    audit.log(me.name, "bundle.create", "bundle", bid, name)
    return _out(_get(bid), 0)


@router.put("/{bid}")
def update_bundle(bid: int, body: BundleIn, me: Principal = Depends(require_writer)):
    _get(bid)
    name = _unique(body.name, bid)
    db.execute("UPDATE cable_bundles SET name = ?, description = ? WHERE id = ?", (name, body.description.strip(), bid))
    audit.log(me.name, "bundle.update", "bundle", bid, name)
    n = db.row("SELECT COUNT(*) AS n FROM cables WHERE bundle_id = ?", (bid,))["n"]
    return _out(_get(bid), n)


@router.delete("/{bid}")
def delete_bundle(bid: int, me: Principal = Depends(require_writer)):
    """Löscht nur das Bündel; die Kabel bleiben bestehen (ohne Bündel)."""
    b = _get(bid)
    db.execute("UPDATE cables SET bundle_id = NULL WHERE bundle_id = ?", (bid,))
    db.execute("UPDATE workitems SET bundle_id = NULL WHERE bundle_id = ?", (bid,))
    db.execute("DELETE FROM cable_bundles WHERE id = ?", (bid,))
    audit.log(me.name, "bundle.delete", "bundle", bid, b["name"])
    return {"ok": True}


def _check_write(me: Principal, cable_ids: list[int]) -> None:
    for cid in cable_ids:
        c = db.row("SELECT port_a_id, port_b_id FROM cables WHERE id = ?", (cid,))
        if not c:
            raise HTTPException(404, f"Kabel {cid} nicht gefunden")
        if not (access.can_write_site(me, access.site_of_port(c["port_a_id"])) or access.can_write_site(me, access.site_of_port(c["port_b_id"]))):
            raise HTTPException(403, "Keine Berechtigung für diesen Standort")


@router.post("/{bid}/cables")
def add_cables(bid: int, body: BundleCablesIn, me: Principal = Depends(require_writer)):
    """Kabel dem Bündel zuordnen (ein Kabel gehört zu höchstens einem Bündel; eine frühere Zuordnung wird ersetzt)."""
    b = _get(bid)
    ids = sorted(set(body.cable_ids))
    _check_write(me, ids)
    with db.transaction() as c:
        for cid in ids:
            c.execute("UPDATE cables SET bundle_id = ? WHERE id = ?", (bid, cid))
    audit.log(me.name, "bundle.add_cables", "bundle", bid, f"{len(ids)} Kabel → „{b['name']}“")
    return {"ok": True, "added": len(ids)}


@router.post("/{bid}/cables/remove")
def remove_cables(bid: int, body: BundleCablesIn, me: Principal = Depends(require_writer)):
    """Kabel aus dem Bündel nehmen (nur solche, die auch in diesem Bündel sind)."""
    b = _get(bid)
    ids = sorted(set(body.cable_ids))
    _check_write(me, ids)
    n = 0
    with db.transaction() as c:
        for cid in ids:
            n += c.execute("UPDATE cables SET bundle_id = NULL WHERE id = ? AND bundle_id = ?", (cid, bid)).rowcount
    audit.log(me.name, "bundle.remove_cables", "bundle", bid, f"{n} Kabel aus „{b['name']}“")
    return {"ok": True, "removed": n}
