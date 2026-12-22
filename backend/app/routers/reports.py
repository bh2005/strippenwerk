"""Berichtsvorlagen: gespeicherte Auswertungen (Datenart, Filter, Spalten, Format) als CSV oder PDF, persönlich oder für alle freigegeben."""
from __future__ import annotations

import json
import re
import time

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import audit, db, reports
from ..auth import Principal, current_principal

router = APIRouter(prefix="/api/reports", tags=["reports"])


class ReportIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    dataset: str
    params: dict = Field(default_factory=dict)
    columns: list[str] = Field(default_factory=list, max_length=60)
    format: str = "csv"
    shared: bool = False


class AdhocIn(BaseModel):
    dataset: str
    params: dict = Field(default_factory=dict)
    columns: list[str] = Field(default_factory=list, max_length=60)
    format: str = "csv"
    title: str = ""


def _checked(body: ReportIn | AdhocIn) -> tuple[dict, list]:
    if body.dataset not in reports.FILTERS:
        raise HTTPException(400, f"Datenart '{body.dataset}' ist ungültig (erlaubt: {', '.join(reports.FILTERS)})")
    if body.format not in ("csv", "pdf"):
        raise HTTPException(400, "Format muss csv oder pdf sein")
    valid = {c["key"] for c in reports.available_columns(body.dataset)}
    bad = [c for c in body.columns if c not in valid]
    if bad:
        raise HTTPException(400, f"Unbekannte Spalte: {bad[0]}")
    return reports.clean_params(body.dataset, body.params), list(dict.fromkeys(body.columns))


def _out(r: dict, me: Principal) -> dict:
    mine = r["owner"] == me.name
    return {"id": r["id"], "name": r["name"], "dataset": r["dataset"], "dataset_label": reports.LABELS.get(r["dataset"], r["dataset"]),
            "params": json.loads(r["params"]), "columns": json.loads(r["columns"]), "format": r["format"], "shared": bool(r["shared"]),
            "owner": r["owner"], "mine": mine, "can_edit": mine or me.is_admin}


def _visible_or_404(rid: int, me: Principal) -> dict:
    r = db.row("SELECT * FROM report_templates WHERE id = ?", (rid,))
    if not r or not (r["owner"] == me.name or r["shared"]):
        raise HTTPException(404, "Berichtsvorlage nicht gefunden")
    return r


@router.get("/datasets")
def datasets(me: Principal = Depends(current_principal)):
    return [{"key": k, "label": reports.LABELS[k], "filters": sorted(reports.FILTERS[k]), "default_columns": reports.DEFAULT_COLUMNS[k],
             "columns": reports.available_columns(k)} for k in reports.FILTERS if k != "wan" or me.can_see("wan")]


@router.get("")
def list_templates(me: Principal = Depends(current_principal)):
    rows = db.rows("SELECT * FROM report_templates WHERE owner = ? OR shared = 1 ORDER BY shared DESC, name COLLATE NOCASE", (me.name,))
    return [_out(r, me) for r in rows]


def _store(body: ReportIn, me: Principal, rid: int | None) -> dict:
    params, columns = _checked(body)
    name = body.name.strip()
    if not name:
        raise HTTPException(400, "Name darf nicht leer sein")
    if body.shared and not me.is_admin:
        raise HTTPException(403, "Für alle freigeben dürfen nur Administratoren")
    owner = me.name
    if rid:
        owner = db.row("SELECT owner FROM report_templates WHERE id = ?", (rid,))["owner"]
    if db.row("SELECT 1 AS x FROM report_templates WHERE owner = ? AND name = ? AND id != ?", (owner, name, rid or 0)):
        raise HTTPException(409, f"Vorlage „{name}“ gibt es schon")
    pj, cj = json.dumps(params, ensure_ascii=False, sort_keys=True), json.dumps(columns)
    if rid:
        db.execute("UPDATE report_templates SET name=?, dataset=?, params=?, columns=?, format=?, shared=? WHERE id=?",
                   (name, body.dataset, pj, cj, body.format, int(body.shared), rid))
    else:
        rid = db.execute("INSERT INTO report_templates(name, dataset, params, columns, format, shared, owner, created_at) VALUES (?,?,?,?,?,?,?,?)",
                         (name, body.dataset, pj, cj, body.format, int(body.shared), owner, time.time()))
    audit.log(me.name, "report.save", body.dataset, rid, f"{name}{' (für alle)' if body.shared else ''}")
    return _out(db.row("SELECT * FROM report_templates WHERE id = ?", (rid,)), me)


@router.post("", status_code=201)
def create_template(body: ReportIn, me: Principal = Depends(current_principal)):
    return _store(body, me, None)


@router.put("/{rid}")
def update_template(rid: int, body: ReportIn, me: Principal = Depends(current_principal)):
    r = _visible_or_404(rid, me)
    if not (r["owner"] == me.name or me.is_admin):
        raise HTTPException(403, "Nur der Eigentümer oder ein Administrator darf die Vorlage ändern")
    return _store(body, me, rid)


@router.delete("/{rid}")
def delete_template(rid: int, me: Principal = Depends(current_principal)):
    r = _visible_or_404(rid, me)
    if not (r["owner"] == me.name or me.is_admin):
        raise HTTPException(403, "Nur der Eigentümer oder ein Administrator darf die Vorlage löschen")
    db.execute("DELETE FROM report_templates WHERE id = ?", (rid,))
    audit.log(me.name, "report.delete", r["dataset"], rid, r["name"])
    return {"ok": True}


def _file(name: str, content: bytes, mime: str, ext: str) -> Response:
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("_") or "bericht"
    return Response(content, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{safe}-{time.strftime("%Y%m%d")}.{ext}"'})


@router.get("/{rid}/run")
def run_template(rid: int, format: str = "", me: Principal = Depends(current_principal)):
    """Führt die Vorlage mit den Rechten des Aufrufers aus (geteilte Vorlagen zeigen also nur, was er sehen darf)."""
    r = _visible_or_404(rid, me)
    content, mime, ext = reports.render(r["dataset"], json.loads(r["params"]), json.loads(r["columns"]), format or r["format"], r["name"], me)
    audit.log(me.name, "report.run", r["dataset"], rid, r["name"])
    return _file(r["name"], content, mime, ext)


@router.post("/run")
def run_adhoc(body: AdhocIn, me: Principal = Depends(current_principal)):
    """Bericht ohne gespeicherte Vorlage (z. B. aus dem Editor oder mit den Filtern einer Liste)."""
    params, columns = _checked(body)
    title = body.title.strip() or reports.LABELS[body.dataset]
    content, mime, ext = reports.render(body.dataset, params, columns, body.format, title, me)
    return _file(title, content, mime, ext)
