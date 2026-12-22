"""Kontakte und Rollen (wie NetBox Contacts): Ansprechpartner einmal pflegen und mit Rolle an Standort,
Location/Rack und WAN-Leitung hängen. Lesen darf, wer das Objekt sehen darf; verknüpfen, wer dort schreiben darf."""
from __future__ import annotations

import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import access, audit, db
from ..auth import Principal, current_principal, require_master_write
from ..access import require_writer

router = APIRouter(prefix="/api", tags=["contacts"])

OBJECT_TYPES = ("site", "location", "wan")
_MAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ContactIn(BaseModel):
    name:   str = Field(min_length=1, max_length=120)
    org:    str = Field(default="", max_length=120)
    email:  str = Field(default="", max_length=160)
    phone:  str = Field(default="", max_length=60)
    mobile: str = Field(default="", max_length=60)
    note:   str = Field(default="", max_length=500)
    active: bool = True


class LinkIn(BaseModel):
    contact_id: int
    role:       str = Field(default="", max_length=80)


def _checked(body: ContactIn) -> dict:
    v = {k: (x.strip() if isinstance(x, str) else x) for k, x in body.model_dump().items()}
    if not v["name"]:
        raise HTTPException(400, "Name darf nicht leer sein")
    if v["email"] and not _MAIL.match(v["email"]):
        raise HTTPException(400, "E-Mail-Adresse ist ungültig")
    return v


def _out(r: dict) -> dict:
    return {"id": r["id"], "name": r["name"], "org": r["org"], "email": r["email"], "phone": r["phone"], "mobile": r["mobile"],
            "note": r["note"], "active": bool(r["active"]), "links": r.get("links", 0)}


def _sites_of(object_type: str, object_id: int) -> list:
    """Standorte, über die ein Objekt sichtbar bzw. beschreibbar ist; 404, wenn es das Objekt nicht gibt."""
    if object_type == "site":
        if not db.row("SELECT 1 AS x FROM sites WHERE id = ?", (object_id,)):
            raise HTTPException(404, "Objekt nicht gefunden")
        return [object_id]
    if object_type == "location":
        r = db.row("SELECT site_id FROM locations WHERE id = ?", (object_id,))
        if not r:
            raise HTTPException(404, "Objekt nicht gefunden")
        return [r["site_id"]]
    if object_type == "wan":
        r = db.row("SELECT site_a_id, site_b_id FROM wan_links WHERE id = ?", (object_id,))
        if not r:
            raise HTTPException(404, "Objekt nicht gefunden")
        return [s for s in (r["site_a_id"], r["site_b_id"]) if s]
    raise HTTPException(400, f"Objektart '{object_type}' ist ungültig (erlaubt: {', '.join(OBJECT_TYPES)})")


def _can_read(me: Principal, object_type: str, object_id: int) -> bool:
    return any(access.can_read_site(me, s) for s in _sites_of(object_type, object_id))


def _can_write(me: Principal, object_type: str, object_id: int) -> bool:
    return any(access.can_write_site(me, s) for s in _sites_of(object_type, object_id))


# ── Verzeichnis ─────────────────────────────────────────────

@router.get("/contacts")
def list_contacts(q: str = "", all: bool = False, me: Principal = Depends(require_writer)):
    sql, args = "SELECT c.*, (SELECT COUNT(*) FROM contact_links l WHERE l.contact_id = c.id) AS links FROM contacts c WHERE 1=1", []
    if not all:
        sql += " AND c.active = 1"
    if q.strip():
        sql += " AND (c.name LIKE ? OR c.org LIKE ? OR c.email LIKE ?)"
        args += [f"%{q.strip()}%"] * 3
    return [_out(r) for r in db.rows(sql + " ORDER BY c.name COLLATE NOCASE", tuple(args))]


def _dup(v: dict, own: int = 0):
    if db.row("SELECT 1 AS x FROM contacts WHERE name = ? COLLATE NOCASE AND org = ? COLLATE NOCASE AND id != ?", (v["name"], v["org"], own)):
        raise HTTPException(409, f"Kontakt „{v['name']}“ gibt es schon")


@router.post("/contacts", status_code=201)
def create_contact(body: ContactIn, me: Principal = Depends(require_writer)):
    v = _checked(body)
    _dup(v)
    cid = db.execute("INSERT INTO contacts(name, org, email, phone, mobile, note, active, created_by) VALUES (?,?,?,?,?,?,?,?)",
                     (v["name"], v["org"], v["email"], v["phone"], v["mobile"], v["note"], int(v["active"]), me.name))
    audit.log(me.name, "contact.create", "contact", cid, v["name"])
    return _out(db.row("SELECT * FROM contacts WHERE id = ?", (cid,)))


@router.put("/contacts/{cid}")
def update_contact(cid: int, body: ContactIn, me: Principal = Depends(require_writer)):
    if not db.row("SELECT 1 AS x FROM contacts WHERE id = ?", (cid,)):
        raise HTTPException(404, "Kontakt nicht gefunden")
    v = _checked(body)
    _dup(v, cid)
    db.execute("UPDATE contacts SET name=?, org=?, email=?, phone=?, mobile=?, note=?, active=? WHERE id=?",
               (v["name"], v["org"], v["email"], v["phone"], v["mobile"], v["note"], int(v["active"]), cid))
    audit.log(me.name, "contact.update", "contact", cid, v["name"])
    return _out(db.row("SELECT c.*, (SELECT COUNT(*) FROM contact_links l WHERE l.contact_id = c.id) AS links FROM contacts c WHERE c.id = ?", (cid,)))


@router.delete("/contacts/{cid}")
def delete_contact(cid: int, me: Principal = Depends(require_master_write)):
    r = db.row("SELECT * FROM contacts WHERE id = ?", (cid,))
    if not r:
        raise HTTPException(404, "Kontakt nicht gefunden")
    db.execute("DELETE FROM contacts WHERE id = ?", (cid,))               # Verknüpfungen fallen per CASCADE mit weg
    audit.log_deleted(me.name, "contact.delete", "contact", cid, r["name"], r, {"name": "Name", "org": "Firma", "email": "E-Mail", "phone": "Telefon", "mobile": "Mobil", "note": "Notiz"})
    return {"ok": True}


@router.get("/contacts/roles")
def known_roles(me: Principal = Depends(current_principal)):
    """Bisher verwendete Rollen als Vorschlagsliste."""
    return [r["role"] for r in db.rows("SELECT DISTINCT role FROM contact_links WHERE role != '' ORDER BY role COLLATE NOCASE")]


@router.get("/contacts/{cid}/objects")
def contact_objects(cid: int, me: Principal = Depends(require_writer)):
    """Wo ein Kontakt eingetragen ist, soweit der Benutzer das Objekt sehen darf."""
    if not db.row("SELECT 1 AS x FROM contacts WHERE id = ?", (cid,)):
        raise HTTPException(404, "Kontakt nicht gefunden")
    out = []
    for l in db.rows("SELECT * FROM contact_links WHERE contact_id = ? ORDER BY object_type, object_id", (cid,)):
        if _can_read(me, l["object_type"], l["object_id"]):
            out.append({"object_type": l["object_type"], "object_id": l["object_id"], "role": l["role"], "label": _label(l["object_type"], l["object_id"])})
    return out


def _label(object_type: str, object_id: int) -> str:
    t, col = {"site": ("sites", "name"), "location": ("locations", "name"), "wan": ("wan_links", "name")}[object_type]
    r = db.row(f"SELECT {col} AS n FROM {t} WHERE id = ?", (object_id,))
    return r["n"] if r else ""


# ── Übersicht: Verantwortliche und Kontakte ────────────────

_USER_ROLE = {"admin": "Standort-Administrator", "planer": "Planer"}


def _overview_rows(me: Principal) -> list[dict]:
    """Alle Kontaktverknüpfungen (Standort, Location/Rack, WAN) und Standort-Verantwortlichen, soweit der Benutzer das Objekt sehen darf."""
    sites = {s["id"]: s for s in db.rows("SELECT id, code, name FROM sites")}
    out: list[dict] = []

    def site_text(ids: list) -> str:
        return " ↔ ".join(sites[i]["code"] for i in ids if i in sites)

    locs = {l["id"]: l for l in db.rows("SELECT id, site_id, name FROM locations")}
    wans = {w["id"]: w for w in db.rows("SELECT id, name, site_a_id, site_b_id FROM wan_links")}
    for l in db.rows("SELECT l.id AS link_id, l.object_type, l.object_id, l.role, c.id AS contact_id, c.name, c.org, c.email, c.phone, c.mobile, c.note "
                     "FROM contact_links l JOIN contacts c ON c.id = l.contact_id WHERE c.active = 1"):
        t, oid = l["object_type"], l["object_id"]
        if t == "site" and oid in sites:
            ids, label = [oid], sites[oid]["name"]
        elif t == "location" and oid in locs:
            ids, label = [locs[oid]["site_id"]], locs[oid]["name"]
        elif t == "wan" and oid in wans:
            ids, label = [x for x in (wans[oid]["site_a_id"], wans[oid]["site_b_id"]) if x], wans[oid]["name"]
        else:
            continue
        if not any(access.can_read_site(me, i) for i in ids):
            continue
        out.append({"kind": "contact", "object_type": t, "object_id": oid, "object": label, "site_id": ids[0] if ids else None, "site": site_text(ids),
                    "role": l["role"], "contact_id": l["contact_id"], "name": l["name"], "org": l["org"], "email": l["email"], "phone": l["phone"], "mobile": l["mobile"], "note": l["note"]})
    # Standort-Verantwortliche aus der Benutzerverwaltung (Standort-Administratoren und Planer)
    for r in db.rows("SELECT u.id, u.username, u.full_name, u.email, s.site_id, s.role FROM user_scopes s JOIN users u ON u.id = s.user_id "
                     "WHERE u.active = 1 AND s.role IN ('admin', 'planer')"):
        if r["site_id"] not in sites or not access.can_read_site(me, r["site_id"]):
            continue
        out.append({"kind": "user", "object_type": "site", "object_id": r["site_id"], "object": sites[r["site_id"]]["name"], "site_id": r["site_id"], "site": sites[r["site_id"]]["code"],
                    "role": _USER_ROLE[r["role"]], "contact_id": None, "name": r["full_name"] or r["username"], "org": "", "email": r["email"], "phone": "", "mobile": "", "note": ""})
    return out


@router.get("/contact-overview")
def contact_overview(q: str = "", site_id: Optional[int] = None, role: str = "", object_type: str = "", kind: str = "", me: Principal = Depends(current_principal)):
    """Schneller Überblick: wer ist für welchen Standort, Raum/Rack und welche WAN-Leitung zuständig. Filter (UND): Freitext ``q``, Standort,
    Rolle, Objektart (site|location|wan), Herkunft ``kind`` (contact = Kontakt, user = Benutzer). Sortiert nach Standort, Objekt, Rolle."""
    rows = _overview_rows(me)
    facets = {"roles": sorted({r["role"] for r in rows if r["role"]}, key=str.lower),
              "sites": sorted({(r["site_id"], r["site"]) for r in rows if r["site_id"]}, key=lambda x: x[1].lower())}
    words = [w.lower() for w in q.split()]
    def keep(r: dict) -> bool:
        if site_id and r["site_id"] != site_id: return False
        if role and r["role"] != role: return False
        if object_type and r["object_type"] != object_type: return False
        if kind and r["kind"] != kind: return False
        hay = " ".join(str(r[k]) for k in ("name", "org", "email", "phone", "mobile", "role", "object", "site", "note")).lower()
        return all(w in hay for w in words)
    rows = sorted((r for r in rows if keep(r)), key=lambda r: (r["site"].lower(), r["object_type"] != "site", r["object"].lower(), r["role"].lower(), r["name"].lower()))
    return {"total": len(rows), "rows": rows[:2000], "roles": facets["roles"], "sites": [{"id": i, "code": c} for i, c in facets["sites"]]}


# ── Verknüpfungen am Objekt ─────────────────────────────────

def _links(object_type: str, object_id: int) -> list:
    rows = db.rows("SELECT l.id, l.role, c.id AS contact_id, c.name, c.org, c.email, c.phone, c.mobile, c.active "
                   "FROM contact_links l JOIN contacts c ON c.id = l.contact_id WHERE l.object_type = ? AND l.object_id = ? "
                   "ORDER BY l.role COLLATE NOCASE, c.name COLLATE NOCASE", (object_type, object_id))
    return [{**r, "active": bool(r["active"])} for r in rows]


@router.get("/contact-links/{object_type}/{object_id}")
def get_links(object_type: str, object_id: int, me: Principal = Depends(current_principal)):
    if not _can_read(me, object_type, object_id):
        raise HTTPException(404, "Objekt nicht gefunden")
    return {"object_type": object_type, "object_id": object_id, "can_write": _can_write(me, object_type, object_id), "links": _links(object_type, object_id)}


@router.post("/contact-links/{object_type}/{object_id}", status_code=201)
def add_link(object_type: str, object_id: int, body: LinkIn, me: Principal = Depends(current_principal)):
    if not _can_read(me, object_type, object_id):
        raise HTTPException(404, "Objekt nicht gefunden")
    if not _can_write(me, object_type, object_id):
        raise HTTPException(403, "Keine Berechtigung für diesen Standort")
    c = db.row("SELECT name, active FROM contacts WHERE id = ?", (body.contact_id,))
    if not c:
        raise HTTPException(400, "Kontakt nicht gefunden")
    if not c["active"]:
        raise HTTPException(400, f"Kontakt „{c['name']}“ ist inaktiv")
    role = body.role.strip()
    if db.row("SELECT 1 AS x FROM contact_links WHERE contact_id = ? AND object_type = ? AND object_id = ? AND role = ?", (body.contact_id, object_type, object_id, role)):
        raise HTTPException(409, "Diese Verknüpfung mit dieser Rolle gibt es schon")
    lid = db.execute("INSERT INTO contact_links(contact_id, object_type, object_id, role, created_by) VALUES (?,?,?,?,?)",
                     (body.contact_id, object_type, object_id, role, me.name))
    audit.log(me.name, "contact.link", object_type, object_id, f"{c['name']} ({role or 'ohne Rolle'})")
    return next(l for l in _links(object_type, object_id) if l["id"] == lid)


@router.delete("/contact-links/{link_id}")
def remove_link(link_id: int, me: Principal = Depends(current_principal)):
    l = db.row("SELECT * FROM contact_links WHERE id = ?", (link_id,))
    if not l or not _can_read(me, l["object_type"], l["object_id"]):
        raise HTTPException(404, "Verknüpfung nicht gefunden")
    if not _can_write(me, l["object_type"], l["object_id"]):
        raise HTTPException(403, "Keine Berechtigung für diesen Standort")
    db.execute("DELETE FROM contact_links WHERE id = ?", (link_id,))
    audit.log(me.name, "contact.unlink", l["object_type"], l["object_id"], str(l["contact_id"]))
    return {"ok": True}
