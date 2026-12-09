"""Energie (Sonderbereich): Einspeisungen, Transformatoren, Verteiler, USV, PDU, Sicherungen, Netzteile und Starkstromkabel.

Wie WAN und Telefonie nur für ausdrücklich freigeschaltete Benutzer und API-Zugänge (und globale Admins) sichtbar; der Standort-Scope gilt zusätzlich.
Die Ansichten sind lesend – geändert wird über die normalen Seiten (Geräte, Kabel, Patchaufträge)."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from .. import access, audit, db
from ..auth import Principal, current_principal
from .masterdata import list_cables, location_path

router = APIRouter(prefix="/api/energy", tags=["energie"], dependencies=[Depends(access.require_area("energy"))])

ENERGY_TYPES = ("transformer", "distribution", "fuse", "ups", "pdu", "power_supply")


@router.get("/equipment")
def equipment(site_id: Optional[int] = None, type: str = "", q: str = "", me: Principal = Depends(current_principal)):
    """Energie-Einrichtungen mit Standort, Ort und Portbelegung."""
    types = (type,) if type in ENERGY_TYPES else ENERGY_TYPES
    where, args = [f"d.type IN ({','.join('?' * len(types))})"], list(types)
    cl, a2 = access.device_clause(me, "d")
    if cl:
        where.append(cl); args += a2
    if site_id:
        where.append("l.site_id = ?"); args.append(site_id)
    if q:
        where.append("(d.hostname LIKE ? OR d.vendor LIKE ? OR d.model LIKE ? OR d.serial LIKE ?)"); args += [f"%{q}%"] * 4
    rows = db.rows(
        f"""SELECT d.id, d.hostname, d.type, d.vendor, d.model, d.status, d.location_id, l.site_id, s.code AS site_code, s.name AS site_name,
                   (SELECT COUNT(*) FROM ports p WHERE p.device_id = d.id) AS ports,
                   (SELECT COUNT(*) FROM ports p WHERE p.device_id = d.id
                      AND EXISTS (SELECT 1 FROM cables c WHERE c.port_a_id = p.id OR c.port_b_id = p.id)) AS ports_used,
                   (SELECT COUNT(*) FROM journal_entries j WHERE j.object_type = 'device' AND j.object_id = d.id) AS journal_count
            FROM devices d LEFT JOIN locations l ON l.id = d.location_id LEFT JOIN sites s ON s.id = l.site_id
            WHERE {' AND '.join(where)} ORDER BY s.code, d.type, d.hostname COLLATE NOCASE""", tuple(args))
    for r in rows:
        r["location"] = location_path(r["location_id"]) if r["location_id"] else ""
    return rows


@router.get("/cables")
def cables(q: Optional[str] = None, site_id: Optional[int] = None, me: Principal = Depends(current_principal)):
    """Starkstromkabel: Kabelarten der Kategorie Strom (z. B. NYY-J, N2XY) und Kabel zwischen Energie-Einrichtungen."""
    return list_cables(q=q, power=True, site_id=site_id, me=me)


class FeedIn(BaseModel):
    feed_dir: str = "auto"          # a_to_b | b_to_a | auto (aus Gerätetyp ableiten)


@router.put("/cables/{cid}/feed")
def set_feed(cid: int, body: FeedIn, me: Principal = Depends(access.require_writer)):
    """Speiserichtung eines Kabels festlegen: Seite A speist Seite B (a_to_b), umgekehrt (b_to_a) oder wieder ableiten (auto)."""
    if body.feed_dir not in ("a_to_b", "b_to_a", "auto"):
        raise HTTPException(422, "feed_dir muss a_to_b, b_to_a oder auto sein")
    c = db.row("SELECT * FROM cables WHERE id = ?", (cid,))
    if not c:
        raise HTTPException(404, "Kabel nicht gefunden")
    if not (access.can_write_site(me, access.site_of_port(c["port_a_id"])) or access.can_write_site(me, access.site_of_port(c["port_b_id"]))):
        raise HTTPException(403, "Keine Berechtigung für diesen Standort")
    db.execute("UPDATE cables SET feed_dir = ? WHERE id = ?", (None if body.feed_dir == "auto" else body.feed_dir, cid))
    audit.log(me.name, "cable.feed", "cable", cid, body.feed_dir)
    return {"id": cid, "feed_dir": None if body.feed_dir == "auto" else body.feed_dir}


_RANK = {"transformer": 0, "distribution": 1, "fuse": 2}          # Speiserichtung: Trafo → Verteiler → Sicherung


@router.get("/capacity")
def capacity(site_id: Optional[int] = None, warn: float = 10.0, me: Principal = Depends(current_principal)):
    """Leistungsplanung: Nennleistung (kVA) je Trafo/Verteiler/Sicherung, geplante Last der nachgelagerten Einrichtungen und Rest.

    Die Speiserichtung ergibt sich aus den Kabeln zwischen Energie-Einrichtungen (Trafo vor Verteiler vor Sicherung; bei gleicher Stufe
    speist die Seite A die Seite B). Last eines Geräts = sein eigener Wert „geplante Last“, sonst die Summe seiner Abgänge."""
    types = tuple(_RANK)
    where, args = [f"d.type IN ({','.join('?' * len(types))})"], list(types)
    cl, a2 = access.device_clause(me, "d")
    if cl:
        where.append(cl); args += a2
    devs = {r["id"]: r for r in db.rows(
        f"""SELECT d.id, d.hostname, d.type, d.rated_kva, d.load_kva, l.site_id, s.code AS site_code
            FROM devices d LEFT JOIN locations l ON l.id = d.location_id LEFT JOIN sites s ON s.id = l.site_id
            WHERE {' AND '.join(where)}""", tuple(args))}
    children: dict[int, list[int]] = {i: [] for i in devs}
    parents: dict[int, list[int]] = {i: [] for i in devs}
    for c in db.rows("""SELECT pa.device_id AS a, pb.device_id AS b, c.feed_dir FROM cables c
                        JOIN ports pa ON pa.id = c.port_a_id JOIN ports pb ON pb.id = c.port_b_id"""):
        a, b = c["a"], c["b"]
        if a == b or a not in devs or b not in devs:
            continue
        ra, rb = _RANK[devs[a]["type"]], _RANK[devs[b]["type"]]
        if c["feed_dir"] in ("a_to_b", "b_to_a"):            # ausdrücklich festgelegt
            src, dst = (a, b) if c["feed_dir"] == "a_to_b" else (b, a)
        elif ra == rb:
            src, dst = a, b
        else:
            src, dst = (a, b) if ra < rb else (b, a)
        if dst not in children[src]:
            children[src].append(dst)
            parents[dst].append(src)

    memo: dict[int, float] = {}

    def eff(i: int, seen=()) -> float:
        if i in memo:
            return memo[i]
        d = devs[i]
        if d["load_kva"] is not None:
            v = float(d["load_kva"])
        else:
            v = sum(share(k, seen + (i,)) for k in children[i] if k not in seen and k != i)
        memo[i] = v
        return v

    def share(k: int, seen=()) -> float:
        """Anteil eines Abgangs an der Last eines speisenden Geräts: bei mehreren Einspeisungen (Redundanz) im Normalbetrieb gleichmäßig verteilt."""
        return eff(k, seen) / max(1, len(parents[k]))

    out = []
    for i, d in devs.items():
        if site_id and d["site_id"] != site_id:
            continue
        kids = [{"id": k, "hostname": devs[k]["hostname"], "type": devs[k]["type"], "load_kva": round(share(k), 3), "feeders": len(parents[k])} for k in children[i]]
        planned = sum(k["load_kva"] for k in kids) if kids else float(d["load_kva"] or 0)
        rated = d["rated_kva"]
        free = None if rated is None else round(rated - planned, 3)
        pct = None if not rated else round(planned / rated * 100, 1)
        state = "unknown" if rated is None else "over" if free < 0 else "warn" if free < rated * warn / 100 else "ok"
        # N-1: fällt eine andere Einspeisung eines redundant versorgten Abgangs aus, übernehmen die verbleibenden dessen ganze Last
        extra = sum(eff(k) * (1 / (len(parents[k]) - 1) - 1 / len(parents[k])) for k in children[i] if len(parents[k]) > 1)
        n1 = round(planned + extra, 3) if extra else None
        n1_state = None if n1 is None or rated is None else ("fail" if n1 > rated else "ok")
        feeders = [{"id": p, "hostname": devs[p]["hostname"]} for p in parents[i]]
        supply = "source" if d["type"] == "transformer" and not feeders else "none" if not feeders else "single" if len(feeders) == 1 else "redundant"
        out.append({"supply": supply, "feeders": feeders, "n1_kva": n1, "n1_state": n1_state, "id": i, "hostname": d["hostname"], "type": d["type"], "site_id": d["site_id"], "site_code": d["site_code"],
                    "rated_kva": rated, "load_kva": d["load_kva"], "planned_kva": round(planned, 3), "free_kva": free,
                    "used_pct": pct, "state": state, "children": kids})
    out.sort(key=lambda r: (r["site_code"] or "", _RANK[r["type"]], r["hostname"].lower()))
    return out
