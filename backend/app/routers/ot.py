"""OT / Anlagennetz (Sonderbereich): Steuerungen, Bedienpanels, I/O-Module, Antriebe und Industrie-Verkabelung (PROFINET, PROFIBUS).

Wie WAN, Telefonie und Energie nur für ausdrücklich freigeschaltete Benutzer und API-Zugänge (und globale Admins) sichtbar; der Standort-Scope gilt zusätzlich.
Die Ansichten sind lesend. Schreibzugriffe auf diese Geräte und ihre Kabel sind ohne die Freigabe gesperrt (Datenbank-Trigger, Migration 0049)."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends

from .. import access, db
from ..auth import Principal, current_principal
from .masterdata import list_cables, location_path

router = APIRouter(prefix="/api/ot", tags=["ot"], dependencies=[Depends(access.require_area("ot"))])

OT_TYPES = ("plc", "hmi", "io_module", "drive", "ot_switch")


@router.get("/equipment")
def equipment(site_id: Optional[int] = None, type: str = "", q: str = "", me: Principal = Depends(current_principal)):
    """OT-Einrichtungen mit Standort, Ort und Portbelegung."""
    types = (type,) if type in OT_TYPES else OT_TYPES
    where, args = [f"d.type IN ({','.join('?' * len(types))})"], list(types)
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
    """Industrie-Verkabelung: Kabelarten Profinet/Profibus und Kabel mit einem Ende an Steuerung, Panel, I/O-Modul oder Antrieb."""
    return list_cables(q=q, ot=True, site_id=site_id, me=me)
