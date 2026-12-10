"""Gemeinsame Leseansichten eines Sonderbereichs mit eigenen Gerätetypen: Einrichtungen und zugehörige Verkabelung."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends

from .. import access, db
from ..auth import Principal, current_principal
from .masterdata import list_cables, location_path


def area_router(area: str, types: tuple[str, ...]) -> APIRouter:
    """Router /api/<area> mit /equipment und /cables; nur mit Freigabe für den Bereich, der Standort-Scope gilt zusätzlich."""
    router = APIRouter(prefix=f"/api/{area}", tags=[area], dependencies=[Depends(access.require_area(area))])

    @router.get("/equipment")
    def equipment(site_id: Optional[int] = None, type: str = "", q: str = "", me: Principal = Depends(current_principal)):
        """Einrichtungen des Bereichs mit Standort, Ort und Portbelegung."""
        wanted = (type,) if type in types else types
        where, args = [f"d.type IN ({','.join('?' * len(wanted))})"], list(wanted)
        cl, a2 = access.device_clause(me, "d")
        if cl:
            where.append(cl); args += a2
        if site_id:
            where.append("l.site_id = ?"); args.append(site_id)
        if q:
            where.append("(d.hostname LIKE ? OR d.vendor LIKE ? OR d.model LIKE ? OR d.serial LIKE ? OR d.mgmt_ip LIKE ?)"); args += [f"%{q}%"] * 5
        rows = db.rows(
            f"""SELECT d.id, d.hostname, d.type, d.vendor, d.model, d.mgmt_ip, d.status, d.location_id, l.site_id, s.code AS site_code, s.name AS site_name,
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
        """Verkabelung des Bereichs: eigene Kabelarten und Kabel mit einem Ende an einer Einrichtung des Bereichs."""
        return list_cables(q=q, area=area, site_id=site_id, me=me)

    return router
