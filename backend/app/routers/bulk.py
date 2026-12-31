"""Massenänderung (Bulk-Edit) mit Vorschau für Geräte (Status, Typ, Hersteller, Modell, Location, Notiz, Tags, eigene Felder), Kabel
(Kabelart, Farbe, Notiz, vorläufig, Tags, eigene Felder), Ports (Medium, Geschwindigkeit, PoE, Beschreibung) und Locations
(Notiz, Tags, eigene Felder). Jeder Lauf lässt sich rückgängig machen, solange die Objekte seither nicht erneut geändert wurden.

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
from ..schemas import DEVICE_STATUS, DEVICE_TYPES, POE_CLASSES, PORT_MEDIA, DeviceIn
from . import masterdata
from .catalog import check_cable_type
from .meta import _normalise

router = APIRouter(prefix="/api/bulk", tags=["bulk"])

LOCK_CODES = (("ENERGY_FORBIDDEN", db.ENERGY_MSG), ("OT_FORBIDDEN", db.OT_MSG), ("LAN_FORBIDDEN", db.LAN_MSG),
              ("BUILDING_FORBIDDEN", db.BUILDING_MSG), ("SECURITY_FORBIDDEN", db.SECURITY_MSG))


class _Rollback(Exception):
    """Verwirft die Transaktion der Vorschau."""


class BulkDevicesIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=500)
    status: Optional[str] = None                       # None = nicht ändern
    type: Optional[str] = None
    vendor: Optional[str] = Field(default=None, max_length=120)
    model: Optional[str] = Field(default=None, max_length=120)
    location_id: Optional[int] = None                  # nur wirksam, wenn mitgesendet; null = ohne Location
    note: Optional[str] = Field(default=None, max_length=2000)
    note_mode: str = "replace"                         # replace | append
    add_tags: list[int] = Field(default_factory=list)
    remove_tags: list[int] = Field(default_factory=list)
    fields: dict = Field(default_factory=dict)         # Feldschlüssel → Wert, null/leer = entfernen


class BulkCablesIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=500)
    cable_type: Optional[str] = None
    color: Optional[str] = Field(default=None, max_length=40)
    note: Optional[str] = Field(default=None, max_length=2000)
    note_mode: str = "replace"
    provisional: Optional[bool] = None
    add_tags: list[int] = Field(default_factory=list)
    remove_tags: list[int] = Field(default_factory=list)
    fields: dict = Field(default_factory=dict)


class BulkPortsIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=500)
    medium: Optional[str] = None
    speed_mbps: Optional[int] = Field(default=None, ge=0)     # nur wirksam, wenn mitgesendet; null = leeren
    poe: Optional[str] = None
    description: Optional[str] = Field(default=None, max_length=500)
    description_mode: str = "replace"                         # replace | append


class BulkLocationsIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=500)
    note: Optional[str] = Field(default=None, max_length=2000)
    note_mode: str = "replace"
    add_tags: list[int] = Field(default_factory=list)
    remove_tags: list[int] = Field(default_factory=list)
    fields: dict = Field(default_factory=dict)


def _short(v) -> str:
    return "" if v is None else str(v)


def _plan(body: BulkDevicesIn) -> dict:
    """Prüft die Angaben, die für alle Geräte gleich sind, und bereitet sie auf (400 bei Fehlern)."""
    plan: dict = {"cols": {}, "fields": {}}
    if body.type is not None:
        if body.type not in DEVICE_TYPES:
            raise HTTPException(400, f"Typ: '{body.type}' ist ungültig (erlaubt: {', '.join(DEVICE_TYPES)})")
        plan["cols"]["type"] = body.type
    if body.model is not None:
        plan["cols"]["model"] = body.model.strip()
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
    _meta_plan(body, plan, "device", "Geräte")
    if not (plan["cols"] or "note" in plan or body.add_tags or body.remove_tags or plan["fields"]):
        raise HTTPException(400, "Keine Änderung gewählt")
    return plan


def _meta_plan(body, plan: dict, otype: str, what: str) -> None:
    """Tags und eigene Felder prüfen (für Geräte und Kabel gleich)."""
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
        if otype not in json.loads(f["applies_to"]):
            raise HTTPException(400, f"Feld „{f['label']}“ gilt nicht für {what}")
        norm = _normalise(f, value)
        if norm is None and f["required"]:
            raise HTTPException(400, f"Feld „{f['label']}“ ist ein Pflichtfeld")
        plan["fields"][key] = (f, norm)


def _plan_cables(body: BulkCablesIn) -> dict:
    plan: dict = {"cols": {}, "fields": {}}
    if body.cable_type is not None:
        plan["cols"]["cable_type"] = check_cable_type(body.cable_type)
    if body.color is not None:
        plan["cols"]["color"] = body.color.strip()
    if body.provisional is not None:
        plan["cols"]["provisional"] = int(body.provisional)
    if body.note is not None:
        if body.note_mode not in ("replace", "append"):
            raise HTTPException(400, "Notiz: Modus muss replace oder append sein")
        plan["note"] = (body.note.strip(), body.note_mode)
    _meta_plan(body, plan, "cable", "Kabel")
    if not (plan["cols"] or "note" in plan or body.add_tags or body.remove_tags or plan["fields"]):
        raise HTTPException(400, "Keine Änderung gewählt")
    return plan


def _plan_ports(body: BulkPortsIn) -> dict:
    plan: dict = {"cols": {}, "fields": {}, "tags": ([], [], {})}
    for col, allowed, label in (("medium", PORT_MEDIA, "Medium"), ("poe", POE_CLASSES, "PoE")):
        value = getattr(body, col)
        if value is not None:
            if value not in allowed:
                raise HTTPException(400, f"{label}: '{value}' ist ungültig (erlaubt: {', '.join(allowed)})")
            plan["cols"][col] = value
    if "speed_mbps" in body.model_fields_set:
        plan["cols"]["speed_mbps"] = body.speed_mbps
    if body.description is not None:
        if body.description_mode not in ("replace", "append"):
            raise HTTPException(400, "Beschreibung: Modus muss replace oder append sein")
        plan["description"] = (body.description.strip(), body.description_mode)
    if not (plan["cols"] or "description" in plan):
        raise HTTPException(400, "Keine Änderung gewählt")
    return plan


def _plan_locations(body: BulkLocationsIn) -> dict:
    plan: dict = {"cols": {}, "fields": {}}
    if body.note is not None:
        if body.note_mode not in ("replace", "append"):
            raise HTTPException(400, "Notiz: Modus muss replace oder append sein")
        plan["note"] = (body.note.strip(), body.note_mode)
    _meta_plan(body, plan, "location", "Locations")
    if not ("note" in plan or body.add_tags or body.remove_tags or plan["fields"]):
        raise HTTPException(400, "Keine Änderung gewählt")
    return plan


def _text_change(cur: dict, col: str, label: str, plan_value: tuple, changes: list, write: dict) -> None:
    text, mode = plan_value
    val = (cur[col] + ("\n" if cur[col] and text else "") + text) if mode == "append" else text
    if val != cur[col]:
        write["cols"][col] = val
        changes.append({"field": col, "label": label, "old": cur[col], "new": val})


def _evaluate_port(me: Principal, cur: dict, plan: dict) -> tuple[list[dict], dict, Optional[str]]:
    site = access.site_of_device(cur["device_id"])
    if not access.can_read_site(me, site):
        return [], {}, "Port nicht gefunden"
    if not access.can_write_site(me, site):
        return [], {}, "Keine Berechtigung für diesen Standort"
    changes: list[dict] = []
    write: dict = {"cols": {}, "tags_add": [], "tags_del": [], "cf": []}
    labels = {"medium": "Medium", "speed_mbps": "Geschwindigkeit (Mbit/s)", "poe": "PoE"}
    for col, val in plan["cols"].items():
        if val != cur[col]:
            write["cols"][col] = val
            changes.append({"field": col, "label": labels[col], "old": _short(cur[col]), "new": _short(val)})
    if "description" in plan:
        _text_change(cur, "description", "Beschreibung", plan["description"], changes, write)
    return changes, write, None


def _evaluate_location(me: Principal, cur: dict, plan: dict) -> tuple[list[dict], dict, Optional[str]]:
    if not access.can_read_site(me, cur["site_id"]):
        return [], {}, "Location nicht gefunden"
    if not access.can_write_site(me, cur["site_id"]):
        return [], {}, "Keine Berechtigung für diesen Standort"
    changes: list[dict] = []
    write: dict = {"cols": {}, "tags_add": [], "tags_del": [], "cf": []}
    if "note" in plan:
        _text_change(cur, "note", "Notiz", plan["note"], changes, write)
    _meta_eval("location", cur["id"], plan, changes, write)
    return changes, write, None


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
                label = {"status": "Status", "vendor": "Hersteller", "location_id": "Location", "type": "Typ", "model": "Modell"}[col]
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
        if write["cols"] and ({"status", "location_id", "type"} & set(write["cols"])):
            body = DeviceIn(hostname=cur["hostname"], type=new["type"], vendor=new["vendor"], model=new["model"], serial=cur["serial"], mgmt_ip=cur["mgmt_ip"],
                            location_id=new["location_id"], rack_position=cur["rack_position"], height_u=cur["height_u"], status=new["status"], note=new["note"],
                            mount_side=cur["mount_side"], orientation=cur["orientation"], side_slot=cur["side_slot"],
                            rated_kva=cur["rated_kva"], load_kva=cur["load_kva"])
            masterdata._check_device(body, own_id=cur["id"], by=me.name)
        _meta_eval("device", cur["id"], plan, changes, write)
    except HTTPException as e:
        return [], {}, str(e.detail)
    return changes, write, None


def _meta_eval(otype: str, oid: int, plan: dict, changes: list, write: dict) -> None:
    """Tags und eigene Felder eines Objekts: Änderungen für die Anzeige und die zu schreibenden Daten (mit Vorwerten für „Rückgängig“)."""
    add, rem, known = plan["tags"]
    have = {r["tag_id"] for r in db.rows("SELECT tag_id FROM tag_assignments WHERE object_type = ? AND object_id = ?", (otype, oid))}
    final = (have | set(add)) - set(rem)
    if final != have:
        write["tags_add"], write["tags_del"] = sorted(final - have), sorted(have - final)
        names = lambda ids: ", ".join(sorted((known.get(i, "?") for i in ids), key=str.lower)) or "–"
        changes.append({"field": "tags", "label": "Tags", "old": names(have), "new": names(final)})
    if plan["fields"]:
        vals = {r["field_id"]: r["value"] for r in db.rows("SELECT field_id, value FROM custom_field_values WHERE object_type = ? AND object_id = ?", (otype, oid))}
        for key, (f, norm) in plan["fields"].items():
            if norm != vals.get(f["id"]):
                write["cf"].append((f["id"], norm, vals.get(f["id"])))                     # (Feld, neu, alt)
                changes.append({"field": "cf:" + key, "label": f["label"], "old": vals.get(f["id"]) or "–", "new": norm if norm is not None else "–"})


def _evaluate_cable(me: Principal, cur: dict, plan: dict) -> tuple[list[dict], dict, Optional[str]]:
    sa, sb = access.site_of_port(cur["port_a_id"]), access.site_of_port(cur["port_b_id"])
    if not (access.can_read_site(me, sa) or access.can_read_site(me, sb)):
        return [], {}, "Kabel nicht gefunden"
    if not (access.can_write_site(me, sa) or access.can_write_site(me, sb)):
        return [], {}, "Keine Berechtigung für diesen Standort"                       # eines der beiden Enden genügt
    changes: list[dict] = []
    write: dict = {"cols": {}, "tags_add": [], "tags_del": [], "cf": []}
    for col, val in plan["cols"].items():
        if val != cur[col]:
            write["cols"][col] = val
            label = {"cable_type": "Kabelart", "color": "Farbe", "provisional": "Vorläufig"}[col]
            show = (lambda v: "ja" if v else "nein") if col == "provisional" else _short
            changes.append({"field": col, "label": label, "old": show(cur[col]), "new": show(val)})
    if "note" in plan:
        text, mode = plan["note"]
        val = (cur["note"] + ("\n" if cur["note"] and text else "") + text) if mode == "append" else text
        if val != cur["note"]:
            write["cols"]["note"] = val
            changes.append({"field": "note", "label": "Notiz", "old": cur["note"], "new": val})
    _meta_eval("cable", cur["id"], plan, changes, write)
    return changes, write, None


KINDS = {                                                        # Objektart -> Tabelle, Anzeigename, Spalte mit der Bezeichnung
    "device": {"table": "devices", "label": "hostname", "stamp": True},
    "cable": {"table": "cables", "label": "cable_label", "stamp": False},
    "port": {"table": "ports", "label": "name", "stamp": False},
    "location": {"table": "locations", "label": "name", "stamp": False},
}
WHAT = {"device": ("Gerät", "Geräte"), "cable": ("Kabel", "Kabel"), "port": ("Port", "Ports"), "location": ("Location", "Locations")}


def _write(c: sqlite3.Connection, otype: str, oid: int, w: dict) -> None:
    k = KINDS[otype]
    if w["cols"]:
        sets = ", ".join(f"{col} = ?" for col in w["cols"])
        if k["stamp"]:
            c.execute(f"UPDATE {k['table']} SET {sets}, updated_at = ? WHERE id = ?", (*w["cols"].values(), time.time(), oid))
        else:
            c.execute(f"UPDATE {k['table']} SET {sets} WHERE id = ?", (*w["cols"].values(), oid))
    c.executemany("DELETE FROM tag_assignments WHERE object_type = ? AND object_id = ? AND tag_id = ?", [(otype, oid, t) for t in w["tags_del"]])
    c.executemany("INSERT OR IGNORE INTO tag_assignments(tag_id, object_type, object_id) VALUES (?, ?, ?)", [(t, otype, oid) for t in w["tags_add"]])
    for fid, norm, *_ in w["cf"]:
        _set_value(c, otype, oid, fid, norm)


def _set_value(c: sqlite3.Connection, otype: str, oid: int, fid: int, norm: Optional[str]) -> None:
    if norm is None:
        c.execute("DELETE FROM custom_field_values WHERE field_id = ? AND object_type = ? AND object_id = ?", (fid, otype, oid))
    else:
        c.execute("INSERT INTO custom_field_values(field_id, object_type, object_id, value) VALUES (?, ?, ?, ?) "
                  "ON CONFLICT(field_id, object_type, object_id) DO UPDATE SET value = excluded.value", (fid, otype, oid, norm))


def _lock_msg(e: Exception) -> str:
    return next((m for code, m in LOCK_CODES if code in str(e)), None) or f"Datenbankfehler: {e}"


def _snapshot(cur: dict, w: dict) -> dict:
    """Vorher/Nachher einer Änderung – Grundlage für „Rückgängig“."""
    return {"before": {k: cur[k] for k in w["cols"]}, "after": dict(w["cols"]), "tags_add": w["tags_add"], "tags_del": w["tags_del"],
            "cf": [{"field": f, "new": n, "old": o} for f, n, o in w["cf"]]}


def _run(otype: str, ids_in: list[int], plan: dict, evaluate, me: Principal, apply: bool) -> dict:
    k = KINDS[otype]
    ids = list(dict.fromkeys(ids_in))
    marks = ",".join("?" * len(ids))
    rows = {r["id"]: r for r in db.rows(f"SELECT * FROM {k['table']} WHERE id IN ({marks}) AND id > 0", tuple(ids))}
    items: list[dict] = []
    todo: list[tuple[dict, dict, dict]] = []
    for oid in ids:
        cur = rows.get(oid)
        if not cur:
            items.append({"id": oid, "hostname": f"#{oid}", "ok": False, "error": f"{WHAT[otype][0]} nicht gefunden", "changes": []})
            continue
        changes, write, err = evaluate(me, cur, plan)
        name = cur[k["label"]] or f"#{oid}"
        if otype == "port":                                        # Portnamen sind nur je Gerät eindeutig
            name = f"{db.row('SELECT hostname FROM devices WHERE id = ?', (cur['device_id'],))['hostname']}:{name}"
        item = {"id": oid, "hostname": name, "ok": err is None, "error": err or "", "changes": changes}
        items.append(item)
        if err is None and changes:
            todo.append((item, write, _snapshot(cur, write)))
    run_id = None
    try:
        with db._lock, db.conn() as c:
            c.execute("BEGIN IMMEDIATE")                  # äußere Transaktion, damit RELEASE eines Savepoints nicht schon festschreibt
            for item, w, _ in todo:
                c.execute("SAVEPOINT bulk_one")
                try:
                    _write(c, otype, item["id"], w)
                    c.execute("RELEASE bulk_one")
                except sqlite3.IntegrityError as e:
                    c.execute("ROLLBACK TO bulk_one")
                    c.execute("RELEASE bulk_one")
                    item["ok"], item["error"], item["changes"] = False, _lock_msg(e), []
            if not apply or any(not i["ok"] for i in items):
                raise _Rollback()
            run_id = c.execute("INSERT INTO bulk_runs(object_type, actor, created_at, summary, changed) VALUES (?,?,?,?,?)",
                               (otype, me.name, time.time(), ", ".join(sorted({ch["label"] for i, _, _ in todo for ch in i["changes"]})), len(todo))).lastrowid
            c.executemany("INSERT INTO bulk_run_items(run_id, object_id, label, data) VALUES (?,?,?,?)",
                          [(run_id, i["id"], i["hostname"], json.dumps(snap, ensure_ascii=False)) for i, _, snap in todo])
    except _Rollback:
        applied = False
    else:
        applied = True
    items.sort(key=lambda i: i["hostname"].lower())
    result = {"total": len(items), "errors": sum(1 for i in items if not i["ok"]), "changed": sum(1 for i in items if i["ok"] and i["changes"]),
              "unchanged": sum(1 for i in items if i["ok"] and not i["changes"]), "applied": applied, "items": items, "run_id": run_id}
    if applied:
        for item in items:
            if item["changes"]:
                audit.log_changes(me.name, f"{otype}.bulk_update", otype, item["id"], ", ".join(ch["label"] for ch in item["changes"]), item["changes"])
        audit.log(me.name, f"bulk.{otype}s", otype, run_id or "", f"{result['changed']} {WHAT[otype][1]} geändert")
    return result


def _guard(r: dict, what: str) -> dict:
    if not r["applied"]:
        raise HTTPException(409, f"{r['errors']} von {r['total']} {what} lassen sich nicht ändern – es wurde nichts geändert")
    return r


@router.post("/devices/preview")
def preview_devices(body: BulkDevicesIn, me: Principal = Depends(access.require_writer)):
    return _run("device", body.ids, _plan(body), _evaluate, me, apply=False)


@router.post("/devices/apply")
def apply_devices(body: BulkDevicesIn, me: Principal = Depends(access.require_writer)):
    return _guard(_run("device", body.ids, _plan(body), _evaluate, me, apply=True), "Geräten")


@router.post("/cables/preview")
def preview_cables(body: BulkCablesIn, me: Principal = Depends(access.require_writer)):
    return _run("cable", body.ids, _plan_cables(body), _evaluate_cable, me, apply=False)


@router.post("/cables/apply")
def apply_cables(body: BulkCablesIn, me: Principal = Depends(access.require_writer)):
    return _guard(_run("cable", body.ids, _plan_cables(body), _evaluate_cable, me, apply=True), "Kabeln")


@router.post("/ports/preview")
def preview_ports(body: BulkPortsIn, me: Principal = Depends(access.require_writer)):
    return _run("port", body.ids, _plan_ports(body), _evaluate_port, me, apply=False)


@router.post("/ports/apply")
def apply_ports(body: BulkPortsIn, me: Principal = Depends(access.require_writer)):
    return _guard(_run("port", body.ids, _plan_ports(body), _evaluate_port, me, apply=True), "Ports")


@router.post("/locations/preview")
def preview_locations(body: BulkLocationsIn, me: Principal = Depends(access.require_writer)):
    return _run("location", body.ids, _plan_locations(body), _evaluate_location, me, apply=False)


@router.post("/locations/apply")
def apply_locations(body: BulkLocationsIn, me: Principal = Depends(access.require_writer)):
    return _guard(_run("location", body.ids, _plan_locations(body), _evaluate_location, me, apply=True), "Locations")


# ── Rückgängig ─────────────────────────────────────────────

UNDO_DAYS = 14


def _run_out(r: dict, me: Principal) -> dict:
    return {"id": r["id"], "object_type": r["object_type"], "actor": r["actor"], "created_at": r["created_at"], "summary": r["summary"], "changed": r["changed"],
            "undone": r["undone_at"] is not None, "undone_by": r["undone_by"] or "",
            "can_undo": r["undone_at"] is None and (r["actor"] == me.name or me.is_admin) and time.time() - r["created_at"] < UNDO_DAYS * 86400}


@router.get("/runs")
def list_runs(me: Principal = Depends(access.require_writer)):
    """Die letzten Massenänderungen (eigene; Administratoren sehen alle)."""
    rows = db.rows("SELECT * FROM bulk_runs ORDER BY id DESC LIMIT 100")
    return [_run_out(r, me) for r in rows if r["actor"] == me.name or me.is_admin][:30]


def _undo_item(me: Principal, otype: str, oid: int, data: dict) -> tuple[list[dict], Optional[str]]:
    """Prüft, ob sich ein Objekt zurücksetzen lässt (unverändert seit dem Lauf, Berechtigung), und liefert die Anzeige."""
    k = KINDS[otype]
    cur = db.row(f"SELECT * FROM {k['table']} WHERE id = ?", (oid,))
    if not cur:
        return [], "Objekt existiert nicht mehr"
    if otype == "device":
        site_ok = access.can_write_site(me, access.site_of_location(cur["location_id"])) and \
                  all(access.can_write_site(me, access.site_of_location(v)) for c, v in data["before"].items() if c == "location_id")
    elif otype == "port":
        site_ok = access.can_write_site(me, access.site_of_device(cur["device_id"]))
    elif otype == "location":
        site_ok = access.can_write_site(me, cur["site_id"])
    else:
        site_ok = access.can_write_site(me, access.site_of_port(cur["port_a_id"])) or access.can_write_site(me, access.site_of_port(cur["port_b_id"]))
    if not site_ok:
        return [], "Keine Berechtigung für diesen Standort"
    changes = []
    for col, was in data["before"].items():
        if cur[col] != data["after"][col]:
            return [], f"„{col}“ wurde seit der Massenänderung erneut geändert"
        changes.append({"field": col, "label": col, "old": _short(cur[col]), "new": _short(was)})
    have = {r["tag_id"] for r in db.rows("SELECT tag_id FROM tag_assignments WHERE object_type = ? AND object_id = ?", (otype, oid))}
    if not set(data["tags_add"]) <= have or (set(data["tags_del"]) & have):
        return [], "Die Tags wurden seit der Massenänderung erneut geändert"
    if data["tags_add"] or data["tags_del"]:
        changes.append({"field": "tags", "label": "Tags", "old": "", "new": ""})
    for cf in data["cf"]:
        v = db.row("SELECT value FROM custom_field_values WHERE field_id = ? AND object_type = ? AND object_id = ?", (cf["field"], otype, oid))
        if (v["value"] if v else None) != cf["new"]:
            return [], "Ein eigenes Feld wurde seit der Massenänderung erneut geändert"
        changes.append({"field": f"cf:{cf['field']}", "label": "Feld", "old": _short(cf["new"]), "new": _short(cf["old"])})
    return changes, None


@router.post("/runs/{rid}/undo")
def undo_run(rid: int, dry_run: bool = False, me: Principal = Depends(access.require_writer)):
    """Setzt eine Massenänderung zurück – alles oder nichts; schlägt fehl, wenn ein Objekt seither erneut geändert wurde."""
    r = db.row("SELECT * FROM bulk_runs WHERE id = ?", (rid,))
    if not r or not (r["actor"] == me.name or me.is_admin):
        raise HTTPException(404, "Massenänderung nicht gefunden")
    if r["undone_at"] is not None:
        raise HTTPException(409, "Diese Massenänderung wurde schon zurückgesetzt")
    if time.time() - r["created_at"] >= UNDO_DAYS * 86400:
        raise HTTPException(409, f"Zurücksetzen ist nur {UNDO_DAYS} Tage lang möglich")
    otype = r["object_type"]
    items, todo = [], []
    for it in db.rows("SELECT * FROM bulk_run_items WHERE run_id = ? ORDER BY label COLLATE NOCASE", (rid,)):
        data = json.loads(it["data"])
        changes, err = _undo_item(me, otype, it["object_id"], data)
        items.append({"id": it["object_id"], "hostname": it["label"], "ok": err is None, "error": err or "", "changes": changes})
        if err is None:
            todo.append((it["object_id"], data, items[-1]))
    ok = all(i["ok"] for i in items)
    if ok and not dry_run:
        try:
            with db._lock, db.conn() as c:
                for oid, data, item in todo:
                    w = {"cols": data["before"], "tags_add": data["tags_del"], "tags_del": data["tags_add"], "cf": [(x["field"], x["old"]) for x in data["cf"]]}
                    try:
                        _write(c, otype, oid, w)
                    except sqlite3.IntegrityError as e:
                        item["ok"], item["error"] = False, _lock_msg(e)
                        raise _Rollback()
                c.execute("UPDATE bulk_runs SET undone_at = ?, undone_by = ? WHERE id = ?", (time.time(), me.name, rid))
        except _Rollback:
            ok = False
        else:
            audit.log(me.name, "bulk.undo", otype, rid, f"{len(todo)} Objekte zurückgesetzt")
    result = {"run_id": rid, "applied": ok and not dry_run, "errors": sum(1 for i in items if not i["ok"]), "total": len(items), "items": items}
    if not ok and not dry_run:
        raise HTTPException(409, f"{result['errors']} von {result['total']} Objekten lassen sich nicht zurücksetzen – es wurde nichts geändert")
    return result
