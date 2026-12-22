"""PoE-Budget je Switch und aktueller Verbrauch (Checkmk). Wie die übrigen Netzdetails nur mit LAN-Freigabe (beim Einbinden gesetzt)."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException

from .. import access, db, poe
from ..auth import Principal, current_principal

router = APIRouter(prefix="/api", tags=["poe"])


@router.get("/devices/{did}/poe")
def device_poe(did: int, me: Principal = Depends(current_principal)):
    """Budget, Verbraucher und Live-Verbrauch eines Switches."""
    d = db.row("SELECT d.id, l.site_id FROM devices d LEFT JOIN locations l ON l.id = d.location_id WHERE d.id = ?", (did,))
    if not d:
        raise HTTPException(404, "Gerät nicht gefunden")
    access.require_read(me, d["site_id"], "Gerät")
    return poe.plan(did)


@router.get("/devices/{did}/cmk-live")
def device_cmk_live(did: int, me: Principal = Depends(current_principal)):
    """Host-Status, PoE-Verbrauch und Netzteil-Services eines Geräts aus Checkmk (nur Anzeige, nie ein Fehler wegen Checkmk)."""
    d = db.row("SELECT d.id, d.hostname, l.site_id FROM devices d LEFT JOIN locations l ON l.id = d.location_id WHERE d.id = ?", (did,))
    if not d:
        raise HTTPException(404, "Gerät nicht gefunden")
    access.require_read(me, d["site_id"], "Gerät")
    res = poe.cmk_live(d["hostname"])
    res["poe"] = poe.live_for(d["hostname"]) if res.get("available") else {"available": False, "services": []}
    return res


@router.get("/poe/overview")
def overview(site_id: Optional[int] = None, only_risky: bool = False, me: Principal = Depends(current_principal)):
    """Alle Geräte mit PoE (Budget gesetzt, PoE-Ports oder Checkmk-PoE-Service), sortiert nach Auslastung; ``only_risky``: nur Warnung/Überlast/Risiko."""
    where, args = ["d.id > 0", "(d.poe_budget_w IS NOT NULL OR EXISTS (SELECT 1 FROM ports p WHERE p.device_id = d.id AND p.poe != ''))"], []
    if site_id:
        where.append("l.site_id = ?"); args.append(site_id)
    rows = db.rows(f"SELECT d.id, d.hostname, l.site_id, s.code AS site_code FROM devices d LEFT JOIN locations l ON l.id = d.location_id LEFT JOIN sites s ON s.id = l.site_id WHERE {' AND '.join(where)} ORDER BY d.hostname COLLATE NOCASE", tuple(args))
    out = []
    for r in rows[:500]:
        if not access.can_read_site(me, r["site_id"]):
            continue
        p = poe.plan(r["id"])
        item = {"device_id": r["id"], "hostname": r["hostname"], "site": r["site_code"] or "", **{k: p[k] for k in ("budget_w", "budget_source", "planned_w", "worst_case_w", "free_w", "status", "unknown_count", "connected_count")},
                "live_used_w": p["live"].get("used_w"), "live_pct": p["live"].get("pct")}
        item["pct"] = round(p["planned_w"] / p["budget_w"] * 100, 1) if p["budget_w"] else None
        if only_risky and item["status"] not in ("warn", "over", "risk"):
            continue
        out.append(item)
    out.sort(key=lambda x: (x["pct"] is None, -(x["pct"] or 0)))
    return out
