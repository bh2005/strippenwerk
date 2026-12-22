"""Tags und eigene Felder (wie NetBox): Schlagwörter und Zusatzfelder an Geräten, Locations und Kabeln.
Tags und Felddefinitionen pflegen Administratoren; Tags vergeben und Feldwerte setzen darf, wer am Standort schreiben darf."""
from __future__ import annotations

import json
import re
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import access, audit, db
from ..auth import Principal, current_principal, require_admin
from .journal import OBJECT_TYPES as BASE_TYPES, _can_write, _site_of as _base_site_of

# Objektarten: Geräte, Locations (auch Racks) und Kabel seit 0.38.0, Standorte, WAN-Leitungen und Aufträge seit 0.43.0
OBJECT_TYPES = BASE_TYPES + ("site", "wan", "workorder")
DEFAULT_TYPES = BASE_TYPES                                  # Vorgabe für neue Felder

router = APIRouter(prefix="/api", tags=["meta"])

FIELD_TYPES = ("text", "number", "bool", "date", "select")
_KEY = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")


def _sites_of(object_type: str, object_id: int) -> list:
    """Standorte des Objekts (WAN: beide Enden); 404, wenn es das Objekt nicht gibt."""
    if object_type not in OBJECT_TYPES:
        raise HTTPException(400, f"Objektart '{object_type}' ist ungültig (erlaubt: {', '.join(OBJECT_TYPES)})")
    if object_type == "site":
        if not db.row("SELECT 1 AS x FROM sites WHERE id = ?", (object_id,)):
            raise HTTPException(404, "Objekt nicht gefunden")
        return [object_id]
    if object_type == "wan":
        r = db.row("SELECT site_a_id, site_b_id FROM wan_links WHERE id = ?", (object_id,))
        if not r:
            raise HTTPException(404, "Objekt nicht gefunden")
        return [x for x in (r["site_a_id"], r["site_b_id"]) if x]
    if object_type == "workorder":
        r = db.row("SELECT location_id FROM workorders WHERE id = ?", (object_id,))
        if not r:
            raise HTTPException(404, "Objekt nicht gefunden")
        return [access.site_of_location(r["location_id"])]
    return [_base_site_of(object_type, object_id)]


def _snapshot(c, object_type: str, object_id: int) -> dict:
    """Tags (Namen) und Feldwerte eines Objekts als flaches Dict für das Change-Log: ``tags`` und ``cf:<key>`` (mit Beschriftung in ``_label:<key>``)."""
    snap = {"tags": ", ".join(sorted(r[0] for r in c.execute(
        "SELECT t.name FROM tag_assignments a JOIN tags t ON t.id = a.tag_id WHERE a.object_type = ? AND a.object_id = ?", (object_type, object_id)))) or None}
    for r in c.execute("SELECT f.key, f.label, v.value FROM custom_fields f LEFT JOIN custom_field_values v "
                       "ON v.field_id = f.id AND v.object_type = ? AND v.object_id = ?", (object_type, object_id)):
        snap["cf:" + r[0]] = r[2]
        snap["_label:" + r[0]] = r[1]
    return snap


def _meta_diff(before: dict, after: dict) -> list:
    labels = {"tags": "Tags", **{k: after.get("_label:" + k[3:], k[3:]) for k in after if k.startswith("cf:")}}
    return audit.diff(before, after, labels, list(labels))


def _readable(me: Principal, object_type: str, object_id: int) -> bool:
    return any(access.can_read_site(me, x) for x in _sites_of(object_type, object_id))


def _writable(me: Principal, object_type: str, object_id: int) -> bool:
    return any(_can_write(me, x) for x in _sites_of(object_type, object_id))


# ── Tags ─────────────────────────────────────────────────────────────────────

class TagIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    color: str = "#00594f"
    note: str = Field(default="", max_length=300)


def _tag_checked(body: TagIn) -> dict:
    name = body.name.strip()
    if not name:
        raise HTTPException(400, "Name darf nicht leer sein")
    if not _COLOR.match(body.color):
        raise HTTPException(400, "Farbe muss wie #00594f angegeben werden")
    return {"name": name, "color": body.color.lower(), "note": body.note.strip()}


def _tag_out(r: dict) -> dict:
    return {"id": r["id"], "name": r["name"], "color": r["color"], "note": r["note"], "count": r.get("count", 0)}


@router.get("/tags")
def list_tags(me: Principal = Depends(current_principal)):
    rows = db.rows("SELECT t.*, (SELECT COUNT(*) FROM tag_assignments a WHERE a.tag_id = t.id) AS count FROM tags t ORDER BY t.name COLLATE NOCASE")
    return [_tag_out(r) for r in rows]


@router.post("/tags", status_code=201)
def create_tag(body: TagIn, me: Principal = Depends(require_admin)):
    v = _tag_checked(body)
    if db.row("SELECT 1 AS x FROM tags WHERE name = ?", (v["name"],)):
        raise HTTPException(409, f"Tag „{v['name']}“ gibt es schon")
    tid = db.execute("INSERT INTO tags(name, color, note) VALUES (?,?,?)", (v["name"], v["color"], v["note"]))
    audit.log(me.name, "tag.create", "tag", tid, v["name"])
    return _tag_out(db.row("SELECT * FROM tags WHERE id = ?", (tid,)))


@router.put("/tags/{tid}")
def update_tag(tid: int, body: TagIn, me: Principal = Depends(require_admin)):
    if not db.row("SELECT 1 AS x FROM tags WHERE id = ?", (tid,)):
        raise HTTPException(404, "Tag nicht gefunden")
    v = _tag_checked(body)
    if db.row("SELECT 1 AS x FROM tags WHERE name = ? AND id <> ?", (v["name"], tid)):
        raise HTTPException(409, f"Tag „{v['name']}“ gibt es schon")
    db.execute("UPDATE tags SET name = ?, color = ?, note = ? WHERE id = ?", (v["name"], v["color"], v["note"], tid))
    audit.log(me.name, "tag.update", "tag", tid, v["name"])
    return _tag_out(db.row("SELECT * FROM tags WHERE id = ?", (tid,)))


@router.delete("/tags/{tid}")
def delete_tag(tid: int, me: Principal = Depends(require_admin)):
    r = db.row("SELECT * FROM tags WHERE id = ?", (tid,))
    if not r:
        raise HTTPException(404, "Tag nicht gefunden")
    db.execute("DELETE FROM tags WHERE id = ?", (tid,))             # Zuordnungen fallen per ON DELETE CASCADE weg
    audit.log_deleted(me.name, "tag.delete", "tag", tid, r["name"], r, {"name": "Name", "color": "Farbe", "note": "Notiz"})
    return {"ok": True}


def _label(object_type: str, object_id: int) -> str:
    if object_type == "device":
        r = db.row("SELECT hostname FROM devices WHERE id = ?", (object_id,))
        return r["hostname"] if r else ""
    if object_type == "location":
        r = db.row("SELECT name FROM locations WHERE id = ?", (object_id,))
        return r["name"] if r else ""
    if object_type == "site":
        r = db.row("SELECT name FROM sites WHERE id = ?", (object_id,))
        return r["name"] if r else ""
    if object_type == "wan":
        r = db.row("SELECT name FROM wan_links WHERE id = ?", (object_id,))
        return r["name"] if r else ""
    if object_type == "workorder":
        r = db.row("SELECT title FROM workorders WHERE id = ?", (object_id,))
        return r["title"] if r else ""
    return f"Kabel {object_id}"


@router.get("/tags/{tid}/objects")
def tag_objects(tid: int, me: Principal = Depends(current_principal)):
    """Alle Objekte mit diesem Tag, soweit der Benutzer sie sehen darf."""
    if not db.row("SELECT 1 AS x FROM tags WHERE id = ?", (tid,)):
        raise HTTPException(404, "Tag nicht gefunden")
    out = []
    for a in db.rows("SELECT object_type, object_id FROM tag_assignments WHERE tag_id = ? ORDER BY object_type, object_id", (tid,)):
        try:
            visible = _readable(me, a["object_type"], a["object_id"])
        except HTTPException:
            continue                                               # Objekt wurde gelöscht
        if visible:
            out.append({"object_type": a["object_type"], "object_id": a["object_id"], "label": _label(a["object_type"], a["object_id"])})
    return out


# ── Eigene Felder ────────────────────────────────────────────────────────────

class FieldIn(BaseModel):
    key: str
    label: str = Field(min_length=1, max_length=60)
    field_type: str = "text"
    options: list[str] = Field(default_factory=list, max_length=50)
    applies_to: list[str] = Field(default_factory=lambda: list(DEFAULT_TYPES))
    required: bool = False
    default_value: str = Field(default="", max_length=500)
    sort: int = 0
    note: str = Field(default="", max_length=300)


def _field_checked(body: FieldIn) -> dict:
    if body.field_type not in FIELD_TYPES:
        raise HTTPException(400, f"Feldart '{body.field_type}' ist ungültig (erlaubt: {', '.join(FIELD_TYPES)})")
    if not _KEY.match(body.key):
        raise HTTPException(400, "Technischer Name: Kleinbuchstaben, Ziffern und _, beginnt mit einem Buchstaben, höchstens 40 Zeichen")
    bad = [t for t in body.applies_to if t not in OBJECT_TYPES]
    if bad or not body.applies_to:
        raise HTTPException(400, f"Objektarten ungültig (erlaubt: {', '.join(OBJECT_TYPES)})")
    options = [o.strip() for o in body.options if o.strip()]
    default = body.default_value.strip()
    if body.field_type == "select" and not options:
        raise HTTPException(400, "Eine Auswahlliste braucht mindestens eine Option")
    if body.field_type != "select":
        options = []
    if default:                                                   # Standardwert muss zur Feldart passen
        _normalise({"field_type": body.field_type, "options": json.dumps(options), "label": body.label}, default)
    return {"required": bool(body.required), "default_value": default, "key": body.key, "label": body.label.strip(), "field_type": body.field_type, "options": options,
            "applies_to": sorted(set(body.applies_to), key=OBJECT_TYPES.index), "sort": body.sort, "note": body.note.strip()}


def _field_out(r: dict) -> dict:
    return {"id": r["id"], "key": r["key"], "label": r["label"], "field_type": r["field_type"], "options": json.loads(r["options"]),
            "applies_to": json.loads(r["applies_to"]), "sort": r["sort"], "note": r["note"], "count": r.get("count", 0),
            "required": bool(r["required"]), "default_value": r["default_value"]}


@router.get("/custom-fields")
def list_fields(me: Principal = Depends(current_principal)):
    rows = db.rows("SELECT f.*, (SELECT COUNT(*) FROM custom_field_values v WHERE v.field_id = f.id) AS count FROM custom_fields f ORDER BY f.sort, f.label COLLATE NOCASE")
    return [_field_out(r) for r in rows]


@router.post("/custom-fields", status_code=201)
def create_field(body: FieldIn, me: Principal = Depends(require_admin)):
    v = _field_checked(body)
    if db.row("SELECT 1 AS x FROM custom_fields WHERE key = ?", (v["key"],)):
        raise HTTPException(409, f"Feld „{v['key']}“ gibt es schon")
    fid = db.execute("INSERT INTO custom_fields(key, label, field_type, options, applies_to, sort, note, required, default_value) VALUES (?,?,?,?,?,?,?,?,?)",
                     (v["key"], v["label"], v["field_type"], json.dumps(v["options"], ensure_ascii=False), json.dumps(v["applies_to"]), v["sort"], v["note"], int(v["required"]), v["default_value"]))
    audit.log(me.name, "customfield.create", "custom_field", fid, f"{v['key']} ({v['field_type']})")
    return _field_out(db.row("SELECT * FROM custom_fields WHERE id = ?", (fid,)))


@router.put("/custom-fields/{fid}")
def update_field(fid: int, body: FieldIn, me: Principal = Depends(require_admin)):
    old = db.row("SELECT * FROM custom_fields WHERE id = ?", (fid,))
    if not old:
        raise HTTPException(404, "Feld nicht gefunden")
    v = _field_checked(body)
    if v["key"] != old["key"] or v["field_type"] != old["field_type"]:
        raise HTTPException(400, "Technischer Name und Feldart lassen sich nachträglich nicht ändern (Feld löschen und neu anlegen)")
    db.execute("UPDATE custom_fields SET label = ?, options = ?, applies_to = ?, sort = ?, note = ?, required = ?, default_value = ? WHERE id = ?",
               (v["label"], json.dumps(v["options"], ensure_ascii=False), json.dumps(v["applies_to"]), v["sort"], v["note"], int(v["required"]), v["default_value"], fid))
    audit.log(me.name, "customfield.update", "custom_field", fid, v["key"])
    return _field_out(db.row("SELECT * FROM custom_fields WHERE id = ?", (fid,)))


@router.delete("/custom-fields/{fid}")
def delete_field(fid: int, me: Principal = Depends(require_admin)):
    r = db.row("SELECT * FROM custom_fields WHERE id = ?", (fid,))
    if not r:
        raise HTTPException(404, "Feld nicht gefunden")
    db.execute("DELETE FROM custom_fields WHERE id = ?", (fid,))     # Werte fallen per ON DELETE CASCADE weg
    audit.log_deleted(me.name, "customfield.delete", "custom_field", fid, r["key"], r, {"key": "Schlüssel", "label": "Beschriftung", "field_type": "Typ", "applies_to": "Gilt für"})
    return {"ok": True}


def _normalise(field: dict, value) -> Optional[str]:
    """Prüft einen Wert gegen die Feldart; liefert den zu speichernden Text, ``None`` = Wert entfernen."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    t = field["field_type"]
    try:
        if t == "text":
            s = str(value).strip()
            if len(s) > 500:
                raise ValueError("höchstens 500 Zeichen")
            return s
        if t == "number":
            if isinstance(value, bool):
                raise ValueError("keine Zahl")
            n = float(str(value).replace(",", "."))
            if n != n or n in (float("inf"), float("-inf")):
                raise ValueError("keine Zahl")
            return str(int(n)) if n == int(n) else str(n)
        if t == "bool":
            if isinstance(value, bool):
                return "1" if value else "0"
            if str(value).lower() in ("1", "true", "ja", "yes"):
                return "1"
            if str(value).lower() in ("0", "false", "nein", "no"):
                return "0"
            raise ValueError("Ja oder Nein erwartet")
        if t == "date":
            return date.fromisoformat(str(value)).isoformat()
        if t == "select":
            if str(value) not in json.loads(field["options"]):
                raise ValueError("nicht in der Auswahlliste")
            return str(value)
    except ValueError as e:
        raise HTTPException(400, f"Feld „{field['label']}“: {e}") from None
    return None


def _typed(field: dict, raw: str):
    t = field["field_type"]
    if t == "number":
        f = float(raw)
        return int(f) if f == int(f) else f
    if t == "bool":
        return raw == "1"
    return raw


# ── Tags und Felder eines Objekts ────────────────────────────────────────────

class MetaIn(BaseModel):
    tags: Optional[list[int]] = None                  # None = Tags nicht ändern
    fields: Optional[dict] = None                     # None = Felder nicht ändern; Wert null/leer = entfernen


def _meta_out(object_type: str, object_id: int, can_write: bool) -> dict:
    tags = db.rows("SELECT t.id, t.name, t.color FROM tag_assignments a JOIN tags t ON t.id = a.tag_id "
                   "WHERE a.object_type = ? AND a.object_id = ? ORDER BY t.name COLLATE NOCASE", (object_type, object_id))
    vals = {r["field_id"]: r["value"] for r in db.rows("SELECT field_id, value FROM custom_field_values WHERE object_type = ? AND object_id = ?", (object_type, object_id))}
    fields = []
    for f in db.rows("SELECT * FROM custom_fields ORDER BY sort, label COLLATE NOCASE"):
        if object_type not in json.loads(f["applies_to"]):
            continue
        raw = vals.get(f["id"])
        fields.append({"id": f["id"], "key": f["key"], "label": f["label"], "field_type": f["field_type"],
                       "options": json.loads(f["options"]), "note": f["note"], "required": bool(f["required"]),
                       "default": _typed(f, f["default_value"]) if f["default_value"] else None, "value": None if raw is None else _typed(f, raw)})
    return {"object_type": object_type, "object_id": object_id, "can_write": can_write, "tags": tags, "fields": fields}


@router.get("/meta/{object_type}/{object_id}")
def get_meta(object_type: str, object_id: int, me: Principal = Depends(current_principal)):
    if not _readable(me, object_type, object_id):
        raise HTTPException(404, "Objekt nicht gefunden")
    return _meta_out(object_type, object_id, _writable(me, object_type, object_id))


@router.put("/meta/{object_type}/{object_id}")
def put_meta(object_type: str, object_id: int, body: MetaIn, me: Principal = Depends(current_principal)):
    if not _readable(me, object_type, object_id):
        raise HTTPException(404, "Objekt nicht gefunden")
    if not _writable(me, object_type, object_id):
        raise HTTPException(403, "Keine Berechtigung für diesen Standort")
    changes: list[str] = []
    with db._lock, db.conn() as c:
        before = _snapshot(c, object_type, object_id)
        if body.tags is not None:
            ids = sorted(set(body.tags))
            known = {r["id"] for r in c.execute("SELECT id FROM tags")}
            if any(i not in known for i in ids):
                raise HTTPException(400, "Unbekannter Tag")
            c.execute("DELETE FROM tag_assignments WHERE object_type = ? AND object_id = ?", (object_type, object_id))
            c.executemany("INSERT INTO tag_assignments(tag_id, object_type, object_id) VALUES (?,?,?)", [(i, object_type, object_id) for i in ids])
            changes.append(f"{len(ids)} Tags")
        if body.fields is not None:
            defs = {r["key"]: dict(r) for r in c.execute("SELECT * FROM custom_fields")}
            for key, value in body.fields.items():
                f = defs.get(key)
                if not f:
                    raise HTTPException(400, f"Unbekanntes Feld '{key}'")
                if object_type not in json.loads(f["applies_to"]):
                    raise HTTPException(400, f"Feld „{f['label']}“ gilt nicht für diese Objektart")
                norm = _normalise(f, value)
                if norm is None and f["required"]:
                    raise HTTPException(400, f"Feld „{f['label']}“ ist ein Pflichtfeld")
                if norm is None:
                    c.execute("DELETE FROM custom_field_values WHERE field_id = ? AND object_type = ? AND object_id = ?", (f["id"], object_type, object_id))
                else:
                    c.execute("INSERT INTO custom_field_values(field_id, object_type, object_id, value) VALUES (?,?,?,?) "
                              "ON CONFLICT(field_id, object_type, object_id) DO UPDATE SET value = excluded.value", (f["id"], object_type, object_id, norm))
            changes.append(f"{len(body.fields)} Felder")
        after = _snapshot(c, object_type, object_id)
    if changes:
        audit.log_changes(me.name, "meta.update", object_type, object_id, ", ".join(changes), _meta_diff(before, after))
    return _meta_out(object_type, object_id, True)
