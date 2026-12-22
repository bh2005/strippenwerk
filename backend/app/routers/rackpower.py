"""Strom und Umgebung je Rack/Location (geplante Last, Sensor-Zuordnung, Temperatur/Feuchte aus Checkmk)."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import access, audit, db, rackpower
from ..auth import Principal, current_principal

router = APIRouter(prefix="/api", tags=["rackpower"])


class CapacityIn(BaseModel):
    capacity_w: Optional[float] = Field(default=None, ge=0, le=10_000_000)


class SensorIn(BaseModel):
    cmk_host: str = Field(min_length=1, max_length=200)
    note: str = Field(default="", max_length=200)


def _loc(lid: int) -> dict:
    r = db.row("SELECT id, name, site_id FROM locations WHERE id = ?", (lid,))
    if not r:
        raise HTTPException(404, "Location nicht gefunden")
    return r


@router.get("/locations/{lid}/power")
def location_power(lid: int, me: Principal = Depends(current_principal)):
    loc = _loc(lid)
    access.require_read(me, loc["site_id"], "Location")
    res = rackpower.plan(lid)
    res["sensors"] = rackpower.sensors(lid)
    live = rackpower.env_live([s["cmk_host"] for s in res["sensors"]])
    res["env_error"] = live.pop("_error", None)
    for s in res["sensors"]:
        s["readings"] = live.get(s["cmk_host"], [])
    return res


@router.put("/locations/{lid}/power")
def set_capacity(lid: int, body: CapacityIn, me: Principal = Depends(access.require_writer)):
    loc = _loc(lid)
    access.require_write(me, loc["site_id"])
    old = db.row("SELECT power_capacity_w FROM locations WHERE id = ?", (lid,))["power_capacity_w"]
    db.execute("UPDATE locations SET power_capacity_w = ? WHERE id = ?", (body.capacity_w, lid))
    audit.log(me.name, "location.power_capacity", "location", lid, f"{loc['name']}: {old} → {body.capacity_w} W")
    return rackpower.plan(lid)


@router.post("/locations/{lid}/sensors", status_code=201)
def add_sensor(lid: int, body: SensorIn, me: Principal = Depends(access.require_writer)):
    loc = _loc(lid)
    access.require_write(me, loc["site_id"])
    host = body.cmk_host.strip()
    if db.row("SELECT 1 FROM location_sensors WHERE location_id = ? AND cmk_host = ?", (lid, host)):
        raise HTTPException(409, "Dieser Sensor-Host ist der Location schon zugeordnet")
    sid = db.execute("INSERT INTO location_sensors(location_id, cmk_host, note) VALUES (?,?,?)", (lid, host, body.note.strip()))
    audit.log(me.name, "location.sensor_add", "location", lid, f"{loc['name']}: {host}")
    return {"id": sid}


@router.delete("/location-sensors/{sid}", status_code=204)
def delete_sensor(sid: int, me: Principal = Depends(access.require_writer)):
    s = db.row("SELECT s.id, s.cmk_host, s.location_id, l.name, l.site_id FROM location_sensors s JOIN locations l ON l.id = s.location_id WHERE s.id = ?", (sid,))
    if not s:
        raise HTTPException(404, "Zuordnung nicht gefunden")
    access.require_write(me, s["site_id"])
    db.execute("DELETE FROM location_sensors WHERE id = ?", (sid,))
    audit.log(me.name, "location.sensor_remove", "location", s["location_id"], f"{s['name']}: {s['cmk_host']}")
