"""Dateiablage: Bilder und Dokumente an Geräten, Standorten, Locations, Kabeln und Wartungsverträgen.

Lesen darf, wer das Objekt sieht. Hochladen und Beschriftungen ändern dürfen Administratoren, Planer, Freigeber und Techniker des
Standorts (wie beim Journal), bei Wartungsverträgen nur, wer den Vertrag pflegen darf. Löschen dürfen die Person, die die Datei hochgeladen
hat, und Administratoren des Standorts. Bei Geräten und Kabeln eines Sonderbereichs ist für Änderungen dessen Freigabe nötig."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .. import access, attachments, audit, contracts, db, inspections
from ..auth import Principal, current_principal
from .inspections import AREA_NAMES

router = APIRouter(prefix="/api/attachments", tags=["attachments"])


class CaptionIn(BaseModel):
    caption: str = Field("", max_length=500)


def _object(object_type: str, object_id: int, me: Principal) -> dict:
    """Standort, Bereich und Schreibrecht eines Objekts; 404, wenn es fehlt oder unsichtbar ist."""
    if object_type not in attachments.OBJECT_TYPES:
        raise HTTPException(400, f"Objektart '{object_type}' ist ungültig (erlaubt: {', '.join(attachments.OBJECT_TYPES)})")
    area = None
    if object_type == "contract":
        c = contracts.get(object_id)
        visible = c and (access.can_read_site(me, c["site_id"]) if c["site_id"] else access.visible_sites(me) is None)
        if not visible:
            raise HTTPException(404, "Objekt nicht gefunden")
        may = access.can_write_site(me, c["site_id"]) if c["site_id"] else me.can_write_master
        return {"site_id": c["site_id"], "area": None, "may_write": may, "may_admin": may}
    if object_type == "device":
        r = db.row("SELECT d.type, l.site_id FROM devices d LEFT JOIN locations l ON l.id = d.location_id WHERE d.id = ?", (object_id,))
        area = inspections.area_of_type(r["type"]) if r else None
    elif object_type == "site":
        r = db.row("SELECT id AS site_id FROM sites WHERE id = ?", (object_id,))
    elif object_type == "location":
        r = db.row("SELECT site_id FROM locations WHERE id = ?", (object_id,))
    else:
        c = db.row("SELECT port_a_id, port_b_id FROM cables WHERE id = ?", (object_id,))
        r = {"site_id": access.site_of_port(c["port_a_id"])} if c else None
        if c:
            for t in db.rows("SELECT d.type FROM ports p JOIN devices d ON d.id = p.device_id WHERE p.id IN (?, ?)", (c["port_a_id"], c["port_b_id"])):
                area = area or inspections.area_of_type(t["type"])
    if not r:
        raise HTTPException(404, "Objekt nicht gefunden")
    access.require_read(me, r["site_id"], "Objekt")
    area_ok = not area or me.can_see(area)
    site = r["site_id"]
    return {"site_id": site, "area": area,
            "may_write": area_ok and (access.can_write_site(me, site) or me.has_at(site, "planer", "freigeber", "techniker")),
            "may_admin": area_ok and access.can_write_site(me, site)}


def _deny(obj: dict) -> None:
    if obj["area"]:
        raise HTTPException(403, f"Dateien an diesem Objekt erfordern die Freigabe für den Bereich {AREA_NAMES[obj['area']]}")
    raise HTTPException(403, "Keine Berechtigung für dieses Objekt")


def _out(r: dict, me: Principal, obj: dict) -> dict:
    return {k: r[k] for k in ("id", "object_type", "object_id", "filename", "content_type", "kind", "size", "width", "height", "caption",
                              "created_by", "created_at")} | {
        "can_delete": obj["may_admin"] or (obj["may_write"] and r["created_by"] == me.name), "can_edit": obj["may_write"]}


def _load(aid: int, me: Principal) -> tuple[dict, dict]:
    r = db.row("SELECT * FROM attachments WHERE id = ?", (aid,))
    if not r:
        raise HTTPException(404, "Datei nicht gefunden")
    try:
        obj = _object(r["object_type"], r["object_id"], me)
    except HTTPException as e:
        raise HTTPException(404, "Datei nicht gefunden") from e
    return r, obj


@router.get("")
def list_attachments(object_type: str, object_id: int, me: Principal = Depends(current_principal)):
    obj = _object(object_type, object_id, me)
    rows = db.rows("SELECT * FROM attachments WHERE object_type = ? AND object_id = ? ORDER BY kind DESC, created_at DESC, id DESC",
                   (object_type, object_id))
    return {"can_upload": obj["may_write"], "max_mb": attachments.settings.max_upload_mb, "items": [_out(r, me, obj) for r in rows]}


@router.post("", status_code=201)
async def upload(object_type: str = Form(...), object_id: int = Form(...), caption: str = Form(""), files: list[UploadFile] = File(...),
                 me: Principal = Depends(current_principal)):
    """Eine oder mehrere Dateien hochladen (Feld ``files``); alle oder keine."""
    obj = _object(object_type, object_id, me)
    if not obj["may_write"]:
        _deny(obj)
    if len(files) > 20:
        raise HTTPException(400, "Höchstens 20 Dateien auf einmal")
    if len(caption) > 500:
        raise HTTPException(400, "Die Beschreibung ist zu lang (höchstens 500 Zeichen)")
    limit = attachments.max_bytes()
    payloads = []
    for f in files:
        data = await f.read(limit + 1)
        if len(data) > limit:
            raise HTTPException(413, f"„{attachments.clean_name(f.filename or '')}“ ist größer als {attachments.settings.max_upload_mb} MB")
        attachments.sniff(data, attachments.clean_name(f.filename or "")) if data else None
        payloads.append((f.filename or "", data))
    ids = []
    try:
        for name, data in payloads:
            ids.append(attachments.store(object_type, object_id, name, data, caption, me.name))
    except Exception:
        for aid in ids:                                          # alles oder nichts
            r = db.row("SELECT stored_name FROM attachments WHERE id = ?", (aid,))
            db.execute("DELETE FROM attachments WHERE id = ?", (aid,))
            if r:
                attachments.remove_files(r["stored_name"])
        raise
    rows = [db.row("SELECT * FROM attachments WHERE id = ?", (i,)) for i in ids]
    audit.log(me.name, "attachment.add", object_type, object_id, ", ".join(r["filename"] for r in rows)[:300])
    return {"items": [_out(r, me, obj) for r in rows]}


def _send(r: dict, thumb: bool, download: bool) -> FileResponse:
    p = attachments.path_of(r["stored_name"], thumb)
    if thumb:
        ctype, disp = "image/jpeg", "inline"
    else:
        ctype = r["content_type"]
        disp = "attachment" if download or not (r["kind"] == "image" or ctype == "application/pdf") else "inline"
    headers = {"X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=300"}
    if ctype != "application/pdf":
        headers["Content-Security-Policy"] = "default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'; sandbox"
    return FileResponse(p, media_type=ctype, filename=r["filename"], content_disposition_type=disp, headers=headers)


@router.get("/{aid}/file")
def get_file(aid: int, download: bool = False, me: Principal = Depends(current_principal)):
    r, _ = _load(aid, me)
    return _send(r, False, download)


@router.get("/{aid}/thumb")
def get_thumb(aid: int, me: Principal = Depends(current_principal)):
    r, _ = _load(aid, me)
    if r["kind"] != "image":
        raise HTTPException(404, "Keine Vorschau")
    return _send(r, True, False)


@router.put("/{aid}")
def set_caption(aid: int, body: CaptionIn, me: Principal = Depends(current_principal)):
    r, obj = _load(aid, me)
    if not obj["may_write"]:
        _deny(obj)
    db.execute("UPDATE attachments SET caption = ? WHERE id = ?", (body.caption.strip(), aid))
    audit.log(me.name, "attachment.caption", r["object_type"], r["object_id"], f"{r['filename']}: {body.caption.strip()[:80]}")
    return _out(db.row("SELECT * FROM attachments WHERE id = ?", (aid,)), me, obj)


@router.delete("/{aid}")
def delete_attachment(aid: int, me: Principal = Depends(current_principal)):
    r, obj = _load(aid, me)
    if not (obj["may_admin"] or (obj["may_write"] and r["created_by"] == me.name)):
        if obj["area"] and not obj["may_write"]:
            _deny(obj)
        raise HTTPException(403, "Nur die eigenen Dateien oder Administratoren des Standorts dürfen löschen")
    db.execute("DELETE FROM attachments WHERE id = ?", (aid,))
    attachments.remove_files(r["stored_name"])
    audit.log(me.name, "attachment.delete", r["object_type"], r["object_id"], f"{r['filename']} ({r['created_by']})")
    return {"ok": True}


def counts(object_type: str, ids: list[int]) -> dict[int, int]:
    """Anzahl der Dateien je Objekt (für Listen)."""
    if not ids:
        return {}
    ph = ",".join("?" * len(ids))
    return {r["object_id"]: r["n"] for r in db.rows(f"SELECT object_id, COUNT(*) AS n FROM attachments WHERE object_type = ? AND object_id IN ({ph}) "
                                                    "GROUP BY object_id", (object_type, *ids))}

