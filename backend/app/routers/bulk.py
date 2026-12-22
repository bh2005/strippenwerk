"""Massenänderung (Bulk-Edit) mit Vorschau: Status, Hersteller, Location, Notiz, Tags und eigene Felder für mehrere Geräte auf einmal.

Alles oder nichts: Die Änderung wird nur ausgeführt, wenn für alle gewählten Geräte jede Prüfung besteht (Berechtigung, Standort, Rack-Regeln,
Schreibsperren der Sonderbereiche). Die Vorschau führt dieselben Schritte aus und verwirft sie am Ende wieder."""
from __future__ import annotations

import json
import sqlite3
import time
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import access, audit, db
from ..auth import Principal
from ..schemas import DEVICE_STATUS, DeviceIn
from . import masterdata
from .meta import _normalise

router = APIRouter(prefix="/api/bulk", tags=["bulk"])

LOCK_CODES = (("ENERGY_FORBIDDEN", db.ENERGY_MSG), ("OT_FORBIDDEN", db.OT_MSG), ("LAN_FORBIDDEN", db.LAN_MSG),
              ("BUILDING_FORBIDDEN", db.BUILDING_MSG), ("SECURITY_FORBIDDEN", db.SECURITY_MSG))


class _Rollback(Exception):
    """Verwirft die Transaktion der Vorschau."""


class BulkDevicesIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=500)
    status: Optional[str] = None                       # None = nicht ändern
    vendor: Optional[str] = Field(default=None, max_length=120)
    location_id: Optional[int] = None                  # nur wirksam, wenn mitgesendet; null = ohne Location
    note: Optional[str] = Field(default=None, max_length=2000)
    note_mode: str = "replace"                         # replace | append
    add_tags: list[int] = Field(default_factory=list)
    remove_tags: list[int] = Field(default_factory=list)
    fields: dict = Field(default_factory=dict)         # Feldschlüssel → Wert, null/leer = entfernen


def _short(v) -> str:
    return "" if v is None else str(v)


def _plan(body: BulkDevicesIn) -> dict:
    """Prüft die Angaben, die für alle Geräte gleich sind, und bereitet sie auf (400 bei Fehlern)."""
    plan: dict = {"cols": {}, "fields": {}}
    if body.status is not None:
        if body.status not in DEVICE_STATUS:
            raise HTTPException(400, f"Status: '{body.status}' ist ungültig (erlaubt: {', '.join(DEVICE_STATUS)})")
        plan["cols"]["status"] = body.status
    if body.vendor is not None:
        plan["cols"]["vendor"] = body.vendor.strip()
    if "location_id" in body.model_fields_set:
        if body.location_id and not db.row("SELECT 1 AS x FROM locations WHERE id = ?", (body.location_id,)):
            raise HTTPException(400, "Location nicht gefunden")
        plan["cols"]["location_id"] = body.location_id or None
    if body.note is not None:
        if body.note_mode not in ("replace", "append"):
            raise HTTPException(400, "Notiz: Modus muss replace oder append sein")
        plan["note"] = (body.note.strip(), body.note_mode)
    known = {r["id"]: r["name"] for r in db.rows("SELECT id, name FROM tags")}
    for tid in [*body.add_tags, *body.remove_tags]:
        if tid not in known:
            raise HTTPException(400, "Unbekannter Tag")
    if set(body.add_tags) & set(body.remove_tags):
        raise HTTPException(400, "Ein Tag kann nicht gleichzeitig hinzugefügt und entfernt werden")
    plan["tags"] = (sorted(set(body.add_tags)), sorted(set(body.remove_tags)), known)
    defs = {r["key"]: r for r in db.rows("SELECT * FROM custom_fields")}
    for key, value in body.fields.items():
        f = defs.get(key)
        if not f:
            raise HTTPException(400, f"Unbekanntes Feld '{key}'")
        if "device" not in json.loads(f["applies_to"]):
            raise HTTPException(400, f"Feld „{f['label']}“ gilt nicht für Geräte")
        norm = _normalise(f, value)
        if norm is None and f["required"]:
            raise HTTPException(400, f"Feld „{f['label']}“ ist ein Pflichtfeld")
        plan["fields"][key] = (f, norm)
    if not (plan["cols"] or "note" in plan or body.add_tags or body.remove_tags or plan["fields"]):
        raise HTTPException(400, "Keine Änderung gewählt")
    return plan


def _evaluate(me: Principal, cur: dict, plan: dict) -> tuple[list[dict], dict, Optional[str]]:
    """Änderungen für ein Gerät: (Liste für die Anzeige, zu schreibende Daten, Fehlertext)."""
    site_now = access.site_of_location(cur["location_id"])
    if not access.can_read_site(me, site_now):
        return [], {}, "Gerät nicht gefunden"
    changes: list[dict] = []
    write: dict = {"cols": {}, "tags_add": [], "tags_del": [], "cf": []}
    try:
        access.require_write(me, site_now)
        new = dict(cur)
        for col, val in plan["cols"].items():
            if val != cur[col]:
                new[col] = val
                write["cols"][col] = val
                label = {"status": "Status", "vendor": "Hersteller", "location_id": "Location"}[col]
                old_s, new_s = _short(cur[col]), _short(val)
                if col == "location_id":
                    old_s, new_s = masterdata.location_path(cur[col]) or "–", masterdata.location_path(val) or "–"
                changes.append({"field": col, "label": label, "old": old_s, "new": new_s})
        if "note" in plan:
            text, mode = plan["note"]
            val = (cur["note"] + ("\n" if cur["note"] and text else "") + text) if mode == "append" else text
            if val != cur["note"]:
                new["note"] = val
                write["cols"]["note"] = val
                changes.append({"field": "note", "label": "Notiz", "old": cur["note"], "new": val})
        if "location_id" in write["cols"]:
            access.require_write(me, access.site_of_location(new["location_id"]))
            if cur["rack_position"]:
                return [], {}, "Das Gerät hat eine HE-Position im Rack und lässt sich nicht gesammelt verschieben (einzeln ändern oder zuerst ausbauen)"
        if write["cols"] and ("status" in write["cols"] or "location_id" in write["cols"]):
            body = DeviceIn(hostname=cur["hostname"], type=cur["type"], vendor=new["vendor"], model=cur["model"], serial=cur["serial"], mgmt_ip=cur["mgmt_ip"],
                            location_id=new["location_id"], rack_position=cur["rack_position"], height_u=cur["height_u"], status=new["status"], note=new["note"],
                            mount_side=cur["mount_side"], orientation=cur["orientation"], side_slot=cur["side_slot"],
                            rated_kva=cur["rated_kva"], load_kva=cur["load_kva"])
            masterdata._check_device(body, own_id=cur["id"], by=me.name)
        # Tags
        add, rem, known = plan["tags"]
        have = {r["tag_id"] for r in db.rows("SELECT tag_id FROM tag_assignments WHERE object_type = 'device' AND object_id = ?", (cur["id"],))}
        final = (have | set(add)) - set(rem)
        if final != have:
            write["tags_add"], write["tags_del"] = sorted(final - have), sorted(have - final)
            names = lambda ids: ", ".join(sorted((known.get(i, "?") for i in ids), key=str.lower)) or "–"
            changes.append({"field": "tags", "label": "Tags", "old": names(have), "new": names(final)})
        # eigene Felder
        if plan["fields"]:
            vals = {r["field_id"]: r["value"] for r in db.rows("SELECT field_id, value FROM custom_field_values WHERE object_type = 'device' AND object_id = ?", (cur["id"],))}
            for key, (f, norm) in plan["fields"].items():
                if norm != vals.get(f["id"]):
                    write["cf"].append((f["id"], norm))
                    changes.append({"field": "cf:" + key, "label": f["label"], "old": vals.get(f["id"]) or "–", "new": norm if norm is not None else "–"})
    except HTTPException as e:
        return [], {}, str(e.detail)
    return changes, write, None


def _write(c: sqlite3.Connection, did: int, w: dict) -> None:
    if w["cols"]:
        sets = ", ".join(f"{k} = ?" for k in w["cols"])
        c.execute(f"UPDATE devices SET {sets}, updated_at = ? WHERE id = ?", (*w["cols"].values(), time.time(), did))
    c.executemany("DELETE FROM tag_assignments WHERE object_type = 'device' AND object_id = ? AND tag_id = ?", [(did, t) for t in w["tags_del"]])
    c.executemany("INSERT OR IGNORE INTO tag_assignments(tag_id, object_type, object_id) VALUES (?, 'device', ?)", [(t, did) for t in w["tags_add"]])
    for fid, norm in w["cf"]:
        if norm is None:
            c.execute("DELETE FROM custom_field_values WHERE field_id = ? AND object_type = 'device' AND object_id = ?", (fid, did))
        else:
            c.execute("INSERT INTO custom_field_values(field_id, object_type, object_id, value) VALUES (?, 'device', ?, ?) "
                      "ON CONFLICT(field_id, object_type, object_id) DO UPDATE SET value = excluded.value", (fid, did, norm))


def _run(body: BulkDevicesIn, me: Principal, apply: bool) -> dict:
    plan = _plan(body)
    ids = list(dict.fromkeys(body.ids))
    marks = ",".join("?" * len(ids))
    rows = {r["id"]: r for r in db.rows(f"SELECT * FROM devices WHERE id IN ({marks}) AND id > 0", tuple(ids))}
    items: list[dict] = []
    todo: list[tuple[dict, dict]] = []
    for did in ids:
        cur = rows.get(did)
        if not cur:
            items.append({"id": did, "hostname": f"#{did}", "ok": False, "error": "Gerät nicht gefunden", "changes": []})
            continue
        changes, write, err = _evaluate(me, cur, plan)
        item = {"id": did, "hostname": cur["hostname"], "ok": err is None, "error": err or "", "changes": changes}
        items.append(item)
        if err is None and changes:
            todo.append((item, write))
    try:
        with db._lock, db.conn() as c:
            c.execute("BEGIN IMMEDIATE")                  # äußere Transaktion, damit RELEASE eines Savepoints nicht schon festschreibt
            for item, w in todo:
                c.execute("SAVEPOINT bulk_one")
                try:
                    _write(c, item["id"], w)
                    c.execute("RELEASE bulk_one")
                except sqlite3.IntegrityError as e:
                    c.execute("ROLLBACK TO bulk_one")
                    c.execute("RELEASE bulk_one")
                    msg = next((m for code, m in LOCK_CODES if code in str(e)), None)
                    item["ok"], item["error"], item["changes"] = False, msg or f"Datenbankfehler: {e}", []
            if not apply or any(not i["ok"] for i in items):
                raise _Rollback()
    except _Rollback:
        applied = False
    else:
        applied = True
    items.sort(key=lambda i: i["hostname"].lower())
    result = {"total": len(items), "errors": sum(1 for i in items if not i["ok"]), "changed": sum(1 for i in items if i["ok"] and i["changes"]),
              "unchanged": sum(1 for i in items if i["ok"] and not i["changes"]), "applied": applied, "items": items}
    if applied:
        for item in items:
            if item["changes"]:
                audit.log(me.name, "device.bulk_update", "device", item["id"], ", ".join(ch["label"] for ch in item["changes"]))
        audit.log(me.name, "bulk.devices", "device", "", f"{result['changed']} Geräte geändert")
    return result


@router.post("/devices/preview")
def preview_devices(body: BulkDevicesIn, me: Principal = Depends(access.require_writer)):
    return _run(body, me, apply=False)


@router.post("/devices/apply")
def apply_devices(body: BulkDevicesIn, me: Principal = Depends(access.require_writer)):
    r = _run(body, me, apply=True)
    if not r["applied"]:
        raise HTTPException(409, f"{r['errors']} von {r['total']} Geräten lassen sich nicht ändern – es wurde nichts geändert")
    return r
