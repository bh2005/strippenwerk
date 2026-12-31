"""Wartungs- und Prüffristen: Prüfpläne an Geräten mit Intervall, Prüfprotokolle, Mängelverfolgung und die Übersicht „fällig/überfällig“.

Lesen darf, wer den Standort des Geräts sieht. Pläne anlegen, ändern und löschen dürfen Administratoren und Planer des Standorts,
Prüfungen eintragen und Mängel bearbeiten zusätzlich Freigeber und Techniker. Bei Geräten eines Sonderbereichs (Energie, OT, Gebäude-, Sicherheitstechnik,
LAN) ist für jede Änderung zusätzlich die Freigabe für diesen Bereich nötig."""
from __future__ import annotations

import time
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import access, audit, checkmk_api, db, inspections
from ..auth import Principal, current_principal

router = APIRouter(prefix="/api/inspections", tags=["inspections"])

AREA_NAMES = {"lan": "LAN", "energy": "Energie", "ot": "OT / Anlagennetz", "building": "Gebäudetechnik", "security": "Sicherheitstechnik"}


class PlanIn(BaseModel):
    object_type: str = "device"
    object_id: int
    kind: str = "inspection"
    title: str = Field(min_length=1, max_length=200)
    interval_months: int = Field(ge=1, le=120)
    standard: str = Field("", max_length=200)
    contractor: str = Field("", max_length=200)
    first_due: Optional[date] = None
    remind_days: int = Field(30, ge=0, le=365)
    active: bool = True
    note: str = Field("", max_length=4000)
    contract_id: Optional[int] = None


class PlanUpdate(BaseModel):
    kind: Optional[str] = None
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    interval_months: Optional[int] = Field(None, ge=1, le=120)
    standard: Optional[str] = Field(None, max_length=200)
    contractor: Optional[str] = Field(None, max_length=200)
    first_due: Optional[date] = None
    clear_first_due: bool = False
    remind_days: Optional[int] = Field(None, ge=0, le=365)
    active: Optional[bool] = None
    note: Optional[str] = Field(None, max_length=4000)
    contract_id: Optional[int] = None
    clear_contract: bool = False


class RecordIn(BaseModel):
    done_on: date
    done_by: str = Field("", max_length=200)
    result: str = "ok"
    defects: str = Field("", max_length=4000)
    note: str = Field("", max_length=4000)
    defects_due: Optional[date] = None
    defects_assignee: str = Field("", max_length=200)


class DefectUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=4000)
    assignee: Optional[str] = Field(None, max_length=200)
    due_on: Optional[date] = None
    clear_due: bool = False


class DefectDone(BaseModel):
    done_on: date
    done_by: str = Field("", max_length=200)
    note: str = Field("", max_length=4000)


class DowntimeIn(BaseModel):
    start: datetime
    hours: float = Field(ge=0.25, le=168)
    device_ids: list[int] = Field(min_length=1, max_length=200)
    comment: str = Field("", max_length=500)


def _object(object_type: str, object_id: int) -> dict:
    """Standort und Bereich des Objekts; 404, wenn es das Objekt nicht gibt."""
    if object_type not in inspections.OBJECT_TYPES:
        raise HTTPException(400, f"Objektart '{object_type}' ist ungültig (erlaubt: {', '.join(inspections.OBJECT_TYPES)})")
    d = db.row("SELECT d.id, d.hostname, d.type, l.site_id FROM devices d LEFT JOIN locations l ON l.id = d.location_id WHERE d.id = ?", (object_id,))
    if not d:
        raise HTTPException(404, "Objekt nicht gefunden")
    return {"site_id": d["site_id"], "area": inspections.area_of_type(d["type"]), "name": d["hostname"]}


def _may_plan(me: Principal, obj: dict) -> bool:
    return (access.can_write_site(me, obj["site_id"]) or me.has_at(obj["site_id"], "planer")) and (not obj["area"] or me.can_see(obj["area"]))


def _may_record(me: Principal, obj: dict) -> bool:
    return ((access.can_write_site(me, obj["site_id"]) or me.has_at(obj["site_id"], "planer", "freigeber", "techniker"))
            and (not obj["area"] or me.can_see(obj["area"])))


def _deny(me: Principal, obj: dict) -> None:
    if obj["area"] and not me.can_see(obj["area"]):
        raise HTTPException(403, f"Prüfpläne an diesem Gerät erfordern die Freigabe für den Bereich {AREA_NAMES[obj['area']]}")
    raise HTTPException(403, "Keine Berechtigung für diesen Standort")


def _check_kind(kind: str) -> None:
    if kind not in inspections.KINDS:
        raise HTTPException(400, f"Art '{kind}' ist ungültig (erlaubt: {', '.join(inspections.KINDS)})")


def _check_contract(contract_id: Optional[int], p_object_type: str, p_object_id: int) -> None:
    """Ein Prüfplan kann nur auf einen Vertrag verweisen, dem das Gerät zugeordnet ist."""
    if contract_id is None:
        return
    if not db.row("SELECT 1 AS x FROM maintenance_contracts WHERE id = ?", (contract_id,)):
        raise HTTPException(404, "Vertrag nicht gefunden")
    if not db.row("SELECT 1 AS x FROM maintenance_contract_objects WHERE contract_id = ? AND object_type = ? AND object_id = ?",
                  (contract_id, p_object_type, p_object_id)):
        raise HTTPException(400, "Das Gerät ist diesem Vertrag nicht zugeordnet")


def _load(pid: int, me: Principal) -> tuple[dict, dict]:
    p = inspections.plan(pid)
    if not p:
        raise HTTPException(404, "Prüfplan nicht gefunden")
    obj = _object(p["object_type"], p["object_id"])
    access.require_read(me, obj["site_id"], "Prüfplan")
    return p, obj


def _records(pid: int) -> list[dict]:
    return db.rows("SELECT * FROM inspection_records WHERE plan_id = ? ORDER BY done_on DESC, id DESC", (pid,))


def _detail(pid: int) -> dict:
    return {**inspections.plan(pid), "records": _records(pid), "defects": inspections.defects_of(pid)}


def _defect(did: int, me: Principal) -> tuple[dict, dict]:
    """Mangel und sein Plan; 404/403 wie beim Plan, Schreibrecht wie beim Eintragen einer Prüfung."""
    f = db.row("SELECT f.*, r.done_on AS found_on FROM inspection_defects f JOIN inspection_records r ON r.id = f.record_id WHERE f.id = ?", (did,))
    if not f:
        raise HTTPException(404, "Mangel nicht gefunden")
    p, obj = _load(f["plan_id"], me)
    if not _may_record(me, obj):
        _deny(me, obj)
    return f, p


@router.get("")
def list_plans(object_type: str, object_id: int, me: Principal = Depends(current_principal)):
    """Prüfpläne eines Objekts mit Fälligkeit und Protokollen."""
    obj = _object(object_type, object_id)
    access.require_read(me, obj["site_id"], "Objekt")
    plans = [{**p, "records": _records(p["id"]), "defects": inspections.defects_of(p["id"])} for p in inspections.plans_of(object_type, object_id)]
    cmk = checkmk_api.settings()
    return {"can_plan": _may_plan(me, obj), "can_record": _may_record(me, obj), "plans": plans,
            "downtime_available": bool(cmk["enabled"] and cmk["api_url"]) and _may_plan(me, obj)}


@router.get("/overview")
def overview(site_id: Optional[int] = None, status: str = "", kind: str = "", q: str = "", me: Principal = Depends(current_principal)):
    """Alle sichtbaren Prüfpläne; ``status`` = overdue | due | never | ok | inactive | attention (überfällig, bald fällig, nie geprüft)."""
    if status and status not in (*inspections.STATUS, "attention"):
        raise HTTPException(400, f"Status '{status}' ist ungültig")
    if kind:
        _check_kind(kind)
    rows = inspections.overview(me, site_id, status, kind, q)
    counts = {k: 0 for k in inspections.STATUS}
    for r in inspections.overview(me, site_id, "", kind, q) if status else rows:
        counts[r["status"]] += 1
    return {"items": rows, "counts": counts}


def _downtime_devices(me: Principal, p: dict) -> list[dict]:
    """Das Gerät des Plans und die weiteren Geräte seines Wartungsvertrags, jeweils nur mit Schreibrecht."""
    ids = [p["object_id"]]
    if p["contract_id"]:
        ids += [r["object_id"] for r in db.rows("SELECT object_id FROM maintenance_contract_objects WHERE contract_id = ? AND object_type = 'device'",
                                                (p["contract_id"],)) if r["object_id"] != p["object_id"]]
    out = []
    for i in ids:
        obj = _object("device", i)
        if _may_plan(me, obj):
            out.append({"device_id": i, "hostname": obj["name"], "own": i == p["object_id"]})
    return out


@router.get("/{pid}/downtime")
def downtime_devices(pid: int, me: Principal = Depends(current_principal)):
    """Geräte, für die zu diesem Plan eine Downtime gesetzt werden kann."""
    p, obj = _load(pid, me)
    if not _may_plan(me, obj):
        _deny(me, obj)
    return {"devices": _downtime_devices(me, p)}


@router.post("/{pid}/downtime")
def set_downtime(pid: int, body: DowntimeIn, me: Principal = Depends(current_principal)):
    """Wartungstermin als Host-Downtime in Checkmk eintragen."""
    p, obj = _load(pid, me)
    if not _may_plan(me, obj):
        _deny(me, obj)
    if body.start.tzinfo is None:
        raise HTTPException(400, "Beginn bitte mit Zeitzone angeben")
    end = body.start + timedelta(hours=body.hours)
    if end <= datetime.now(timezone.utc):
        raise HTTPException(400, "Der Termin liegt in der Vergangenheit")
    allowed = {d["device_id"]: d["hostname"] for d in _downtime_devices(me, p)}
    if any(i not in allowed for i in body.device_ids):
        raise HTTPException(400, "Ein Gerät gehört nicht zu diesem Prüfplan")
    comment = f"{body.comment.strip() or p['title']} (Strippenwerk, {me.name})"
    result = checkmk_api.set_downtime([allowed[i] for i in dict.fromkeys(body.device_ids)], body.start.replace(microsecond=0),
                                      end.replace(microsecond=0), comment)
    if result["set"]:
        audit.log(me.name, "inspection.downtime", p["object_type"], p["object_id"],
                  f"{p['title']}: Downtime {body.start:%Y-%m-%d %H:%M} für {body.hours:g} h – {', '.join(result['set'])}")
    return result


@router.get("/defects")
def list_defects(site_id: Optional[int] = None, state: str = "open", q: str = "", me: Principal = Depends(current_principal)):
    """Alle sichtbaren Mängel; ``state`` = open | overdue | done | leer (alle)."""
    if state and state not in inspections.DEFECT_STATES:
        raise HTTPException(400, f"Status '{state}' ist ungültig")
    everything = inspections.defects(me, site_id, "", q)
    counts = {"open": sum(1 for x in everything if not x["done_on"]), "overdue": sum(1 for x in everything if x["overdue"]),
              "done": sum(1 for x in everything if x["done_on"])}
    for x in everything:
        x["can_edit"] = _may_record(me, {"site_id": x["site_id"], "area": inspections.area_of_type(x["device_type"])})
    keep = {"open": lambda x: not x["done_on"], "overdue": lambda x: x["overdue"], "done": lambda x: x["done_on"], "": lambda x: True}[state]
    return {"items": [x for x in everything if keep(x)], "counts": counts}


@router.put("/defects/{did}")
def update_defect(did: int, body: DefectUpdate, me: Principal = Depends(current_principal)):
    f, p = _defect(did, me)
    new = {"title": f["title"] if body.title is None else body.title.strip(),
           "assignee": f["assignee"] if body.assignee is None else body.assignee.strip(),
           "due_on": None if body.clear_due else (body.due_on.isoformat() if body.due_on else f["due_on"])}
    if not new["title"]:
        raise HTTPException(400, "Bitte den Mangel beschreiben")
    changed = [k for k, v in new.items() if v != f[k]]
    if changed:
        db.execute("UPDATE inspection_defects SET title = ?, assignee = ?, due_on = ?, updated_at = ? WHERE id = ?",
                   (new["title"], new["assignee"], new["due_on"], time.time(), did))
        audit.log(me.name, "inspection.defect_update", p["object_type"], p["object_id"], f"{p['title']}: {new['title'][:80]} ({', '.join(changed)})")
    return _detail(p["id"])


@router.post("/defects/{did}/resolve")
def resolve_defect(did: int, body: DefectDone, me: Principal = Depends(current_principal)):
    f, p = _defect(did, me)
    if f["done_on"]:
        raise HTTPException(409, "Der Mangel ist schon als behoben eingetragen")
    if body.done_on > date.today():
        raise HTTPException(400, "Das Datum der Behebung liegt in der Zukunft")
    if body.done_on.isoformat() < f["found_on"]:
        raise HTTPException(400, "Die Behebung liegt vor der Prüfung, die den Mangel festgestellt hat")
    db.execute("UPDATE inspection_defects SET done_on = ?, done_by = ?, done_note = ?, updated_at = ? WHERE id = ?",
               (body.done_on.isoformat(), body.done_by.strip(), body.note.strip(), time.time(), did))
    audit.log(me.name, "inspection.defect_resolve", p["object_type"], p["object_id"], f"{p['title']}: {f['title'][:80]} behoben am {body.done_on.isoformat()}")
    return _detail(p["id"])


@router.post("/defects/{did}/reopen")
def reopen_defect(did: int, me: Principal = Depends(current_principal)):
    f, p = _defect(did, me)
    if f["done_on"]:
        db.execute("UPDATE inspection_defects SET done_on = NULL, done_by = '', done_note = '', updated_at = ? WHERE id = ?", (time.time(), did))
        audit.log(me.name, "inspection.defect_reopen", p["object_type"], p["object_id"], f"{p['title']}: {f['title'][:80]} wieder offen")
    return _detail(p["id"])


@router.post("", status_code=201)
def create_plan(body: PlanIn, me: Principal = Depends(current_principal)):
    _check_kind(body.kind)
    obj = _object(body.object_type, body.object_id)
    access.require_read(me, obj["site_id"], "Objekt")
    if not _may_plan(me, obj):
        _deny(me, obj)
    _check_contract(body.contract_id, body.object_type, body.object_id)
    now = time.time()
    pid = db.execute("""INSERT INTO inspection_plans(object_type, object_id, kind, title, interval_months, standard, contractor, first_due,
                        remind_days, active, note, contract_id, created_by, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                     (body.object_type, body.object_id, body.kind, body.title.strip(), body.interval_months, body.standard.strip(), body.contractor.strip(),
                      body.first_due.isoformat() if body.first_due else None, body.remind_days, int(body.active), body.note.strip(), body.contract_id, me.name, now, now))
    audit.log(me.name, "inspection.create", body.object_type, body.object_id, f"{body.title.strip()} ({body.interval_months} Monate)")
    return _detail(pid)


@router.put("/{pid}")
def update_plan(pid: int, body: PlanUpdate, me: Principal = Depends(current_principal)):
    p, obj = _load(pid, me)
    if not _may_plan(me, obj):
        _deny(me, obj)
    if body.kind is not None:
        _check_kind(body.kind)
    sets, args, changed = [], [], []
    for col in ("kind", "title", "interval_months", "standard", "contractor", "remind_days", "note"):
        v = getattr(body, col)
        if v is None:
            continue
        v = v.strip() if isinstance(v, str) else v
        if v != p[col]:
            sets.append(f"{col} = ?"); args.append(v); changed.append(col)
    if body.active is not None and int(body.active) != p["active"]:
        sets.append("active = ?"); args.append(int(body.active)); changed.append("active")
    first_due = None if body.clear_first_due else (body.first_due.isoformat() if body.first_due else p["first_due"])
    if first_due != p["first_due"]:
        sets.append("first_due = ?"); args.append(first_due); changed.append("first_due")
    contract_id = None if body.clear_contract else (body.contract_id if body.contract_id is not None else p["contract_id"])
    if contract_id != p["contract_id"]:
        _check_contract(contract_id, p["object_type"], p["object_id"])
        sets.append("contract_id = ?"); args.append(contract_id); changed.append("contract_id")
    if sets:
        db.execute(f"UPDATE inspection_plans SET {', '.join(sets)}, updated_at = ? WHERE id = ?", (*args, time.time(), pid))
        audit.log(me.name, "inspection.update", p["object_type"], p["object_id"], f"{p['title']}: {', '.join(changed)}")
    return _detail(pid)


@router.delete("/{pid}")
def delete_plan(pid: int, me: Principal = Depends(current_principal)):
    p, obj = _load(pid, me)
    if not _may_plan(me, obj):
        _deny(me, obj)
    db.execute("DELETE FROM inspection_plans WHERE id = ?", (pid,))
    audit.log(me.name, "inspection.delete", p["object_type"], p["object_id"], f"{p['title']} mit {p['record_count']} Protokollen")
    return {"ok": True}


@router.post("/{pid}/records", status_code=201)
def add_record(pid: int, body: RecordIn, me: Principal = Depends(current_principal)):
    p, obj = _load(pid, me)
    if not _may_record(me, obj):
        _deny(me, obj)
    if body.result not in inspections.RESULTS:
        raise HTTPException(400, f"Ergebnis '{body.result}' ist ungültig (erlaubt: {', '.join(inspections.RESULTS)})")
    if body.done_on > date.today():
        raise HTTPException(400, "Das Prüfdatum liegt in der Zukunft")
    if body.result != "ok" and not body.defects.strip():
        raise HTTPException(400, "Bei Mängeln oder nicht bestandener Prüfung bitte die Mängel beschreiben")
    now = time.time()
    rid = db.execute("INSERT INTO inspection_records(plan_id, done_on, done_by, result, defects, note, created_by, created_at) VALUES (?,?,?,?,?,?,?,?)",
                     (pid, body.done_on.isoformat(), body.done_by.strip(), body.result, body.defects.strip(), body.note.strip(), me.name, now))
    if body.result != "ok":
        for title in inspections.split_defects(body.defects):
            db.execute("""INSERT INTO inspection_defects(plan_id, record_id, title, assignee, due_on, created_by, created_at, updated_at)
                          VALUES (?,?,?,?,?,?,?,?)""",
                       (pid, rid, title, body.defects_assignee.strip(), body.defects_due.isoformat() if body.defects_due else None, me.name, now, now))
    audit.log(me.name, "inspection.record", p["object_type"], p["object_id"], f"{p['title']}: {body.done_on.isoformat()} {body.result}")
    return _detail(pid)


@router.delete("/records/{rid}")
def delete_record(rid: int, me: Principal = Depends(current_principal)):
    r = db.row("SELECT * FROM inspection_records WHERE id = ?", (rid,))
    if not r:
        raise HTTPException(404, "Protokoll nicht gefunden")
    p, obj = _load(r["plan_id"], me)
    if not (_may_plan(me, obj) or (r["created_by"] == me.name and _may_record(me, obj))):
        _deny(me, obj)
    db.execute("DELETE FROM inspection_records WHERE id = ?", (rid,))
    audit.log(me.name, "inspection.record_delete", p["object_type"], p["object_id"], f"{p['title']}: Protokoll vom {r['done_on']}")
    return _detail(r["plan_id"])
