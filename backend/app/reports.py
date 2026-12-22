"""Berichte: Daten einer Liste (Geräte, Kabel, Aufträge, WAN) mit festen Spalten als CSV oder PDF.
Die Datenbeschaffung nutzt dieselben Listenfunktionen wie die Oberfläche, es gelten also dieselben Rechte und Filter."""
from __future__ import annotations

import csv
import io
import json
import time
from typing import Any, Callable, Optional

from fastapi import HTTPException
from fpdf import FPDF
from fpdf.fonts import FontFace

from . import db
from .auth import Principal
from .workpdf import FALLBACK, GREY, _font_dir

MAX_ROWS = 20000


def _get(row: dict, path: str) -> Any:
    cur: Any = row
    for part in path.split("."):
        if cur is None:
            return ""
        cur = cur.get(part) if isinstance(cur, dict) else None
    return "" if cur is None else cur


def _yn(v: Any) -> str:
    return "" if v in ("", None) else ("ja" if v else "nein")


def _measure(v: Any) -> str:
    return {True: "ok", False: "nicht ok", None: "", "": ""}.get(v, str(v))


# Spalten: Schlüssel -> (Überschrift, Pfad im Datensatz oder Funktion)
def _cols(*items) -> dict:
    return {k: (label, getter) for k, label, getter in items}


DEVICE_COLS = _cols(
    ("hostname", "Hostname", "hostname"), ("type", "Typ", "type"), ("status", "Status", "status"), ("vendor", "Hersteller", "vendor"),
    ("model", "Modell", "model"), ("serial", "Seriennummer", "serial"), ("mgmt_ip", "Management-IP", "mgmt_ip"),
    ("location", "Ort", "location_path"), ("source", "Quelle", "source"), ("ports", "Ports", "port_count"), ("note", "Notiz", "note"))
CABLE_COLS = _cols(
    ("site_a", "Standort A", "site_a"), ("site_b", "Standort B", "site_b"), ("label", "Kabel", "cable_label"), ("bundle", "Bündel", "bundle_name"),
    ("type", "Typ", "cable_type"), ("spec", "Aufbau", "spec"), ("fibers", "Fasern/Adern", "fiber_count"), ("length", "Länge (m)", "length_m"),
    ("color", "Farbe", "color"), ("device_a", "Von Gerät", "port_a.device_hostname"), ("port_a", "Von Port", "port_a.name"),
    ("device_b", "Nach Gerät", "port_b.device_hostname"), ("port_b", "Nach Port", "port_b.name"), ("installed", "Installiert", "installed_at"),
    ("measurement", "Messung", lambda r: _measure(r.get("measurement_ok"))), ("measurement_ref", "Messprotokoll", "measurement_ref"),
    ("provisional", "Vorläufig", lambda r: _yn(r.get("provisional"))), ("note", "Notiz", "note"))
WORKORDER_COLS = _cols(
    ("number", "Nummer", "number"), ("title", "Titel", "title"), ("status", "Status", "status_label"), ("priority", "Priorität", "priority"),
    ("location", "Ort", "location.name"), ("from", "Geplant von", "planned_from"), ("to", "Geplant bis", "planned_to"),
    ("created_by", "Erstellt von", "created_by"), ("approved_by", "Freigegeben von", "approved_by"), ("progress", "Fortschritt",
     lambda r: f"{_get(r, 'progress.done')}/{_get(r, 'progress.total')}" if r.get("progress") else ""), ("note", "Notiz", "note"))
WAN_COLS = _cols(
    ("name", "Name", "name"), ("status", "Status", "status_label"), ("technology", "Technik", "technology_label"), ("site_a", "Standort A", "site_a"),
    ("site_b", "Gegenstelle", "site_b"), ("provider", "Provider", "provider"), ("circuit", "Leitungs-ID", "circuit_id"),
    ("contract", "Vertrag", "contract_number"), ("contract_end", "Vertragsende", "contract_end"), ("days_left", "Tage bis Ende", "days_left"),
    ("cost", "Kosten/Monat", "monthly_cost"), ("contact", "Kontakt", "contact"), ("note", "Notiz", "note"))

# Filter, die die jeweilige Liste kennt (Rest wird verworfen)
FILTERS = {
    "devices": {"q": str, "type": str, "status": str, "source": str, "site_id": int, "location_id": int, "tag": int},
    "cables": {"cable_type": str, "measurement_ok": str, "q": str, "provisional": bool, "bundle_id": int, "fixed": bool, "power": bool, "ot": bool,
               "area": str, "site_id": int, "tag": int},
    "workorders": {"status": str, "q": str, "assigned": str},
    "wan": {"status": str, "site_id": int, "q": str, "expiring_days": int},
}
META_TYPE = {"devices": "device", "cables": "cable", "workorders": "workorder", "wan": "wan"}
LABELS = {"devices": "Geräte", "cables": "Kabel", "workorders": "Aufträge", "wan": "WAN-Leitungen"}
COLUMNS = {"devices": DEVICE_COLS, "cables": CABLE_COLS, "workorders": WORKORDER_COLS, "wan": WAN_COLS}
DEFAULT_COLUMNS = {
    "devices": ["hostname", "type", "status", "vendor", "model", "serial", "mgmt_ip", "location"],
    "cables": ["site_a", "site_b", "label", "type", "length", "device_a", "port_a", "device_b", "port_b"],
    "workorders": ["number", "title", "status", "priority", "location", "from", "to"],
    "wan": ["name", "status", "technology", "site_a", "site_b", "provider", "circuit", "contract_end"],
}


def clean_params(dataset: str, params: dict) -> dict:
    """Nur bekannte Filter des Datenbestands, typrichtig; unbekannte Schlüssel entfallen."""
    out = {}
    for k, kind in FILTERS[dataset].items():
        v = params.get(k)
        if v in (None, "", False):
            continue
        try:
            out[k] = (str(v) if kind is str else int(v) if kind is int else True)
        except (TypeError, ValueError):
            raise HTTPException(400, f"Filter „{k}“ hat einen ungültigen Wert")
    return out


def available_columns(dataset: str) -> list[dict]:
    """Feste Spalten plus Tags und die eigenen Felder, die für die Objektart gelten."""
    cols = [{"key": k, "label": lab} for k, (lab, _) in COLUMNS[dataset].items()]
    cols.append({"key": "tags", "label": "Tags"})
    for f in db.rows("SELECT key, label, applies_to FROM custom_fields ORDER BY sort, label COLLATE NOCASE"):
        if META_TYPE[dataset] in json.loads(f["applies_to"]):
            cols.append({"key": "cf:" + f["key"], "label": f["label"]})
    return cols


def fetch(dataset: str, params: dict, me: Principal) -> list[dict]:
    from .routers import masterdata, wan, workorders
    if dataset not in FILTERS:
        raise HTTPException(400, f"Datenart '{dataset}' ist ungültig (erlaubt: {', '.join(FILTERS)})")
    if dataset == "wan" and not me.can_see("wan"):
        raise HTTPException(403, "Kein Zugriff auf den Bereich WAN (Freigabe durch einen Administrator nötig)")
    p = clean_params(dataset, params)
    if dataset == "devices":
        rows, off = [], 0
        while True:
            r = masterdata.list_devices(q=p.get("q", ""), type=p.get("type", ""), status=p.get("status", ""), source=p.get("source", ""),
                                        site_id=p.get("site_id"), location_id=p.get("location_id"), tag=p.get("tag"), limit=1000, offset=off, me=me)
            rows += r["items"]
            off += 1000
            if off >= r["total"] or len(rows) >= MAX_ROWS:
                break
        return rows[:MAX_ROWS]
    if dataset == "cables":
        return masterdata.list_cables(cable_type=p.get("cable_type"), measurement_ok=p.get("measurement_ok"), q=p.get("q"),
                                      provisional=p.get("provisional"), bundle_id=p.get("bundle_id"), fixed=p.get("fixed"), power=p.get("power"),
                                      ot=p.get("ot"), area=p.get("area", ""), site_id=p.get("site_id"), tag=p.get("tag"), me=me)[:MAX_ROWS]
    if dataset == "workorders":
        return workorders.list_workorders(status=p.get("status"), q=p.get("q"), assigned=p.get("assigned"), me=me)[:MAX_ROWS]
    return wan.list_links(status=p.get("status", ""), site_id=p.get("site_id"), q=p.get("q", ""), expiring_days=p.get("expiring_days"), me=me)[:MAX_ROWS]


def _meta_lookup(dataset: str, ids: list[int]) -> tuple[dict, dict]:
    """Tags je Objekt und Feldwerte je Objekt und Feldschlüssel."""
    otype = META_TYPE[dataset]
    tags: dict = {}
    for r in db.rows("SELECT a.object_id, t.name FROM tag_assignments a JOIN tags t ON t.id = a.tag_id WHERE a.object_type = ? ORDER BY t.name COLLATE NOCASE", (otype,)):
        tags.setdefault(r["object_id"], []).append(r["name"])
    vals: dict = {}
    for r in db.rows("SELECT v.object_id, f.key, f.field_type, v.value FROM custom_field_values v JOIN custom_fields f ON f.id = v.field_id WHERE v.object_type = ?", (otype,)):
        val = r["value"]
        if r["field_type"] == "bool":
            val = "ja" if val == "1" else "nein"
        vals[(r["object_id"], r["key"])] = val
    return tags, vals


def meta_columns(otype: str, ids: list) -> tuple[list[str], list[list[str]]]:
    """Zusatzspalten für CSV-Exporte: „Tags“ und je ein eigenes Feld, das für die Objektart gilt – je Objekt-ID eine Zeile, Reihenfolge wie ``ids``."""
    fields = [f for f in db.rows("SELECT key, label, applies_to FROM custom_fields ORDER BY sort, label COLLATE NOCASE") if otype in json.loads(f["applies_to"])]
    tags: dict = {}
    for r in db.rows("SELECT a.object_id, t.name FROM tag_assignments a JOIN tags t ON t.id = a.tag_id WHERE a.object_type = ? ORDER BY t.name COLLATE NOCASE", (otype,)):
        tags.setdefault(r["object_id"], []).append(r["name"])
    vals = {(r["object_id"], r["key"]): ("ja" if r["value"] == "1" else "nein") if r["field_type"] == "bool" else r["value"]
            for r in db.rows("SELECT v.object_id, f.key, f.field_type, v.value FROM custom_field_values v JOIN custom_fields f ON f.id = v.field_id WHERE v.object_type = ?", (otype,))}
    heads = ["Tags"] + [f["label"] for f in fields]
    return heads, [[", ".join(tags.get(i, []))] + [vals.get((i, f["key"]), "") for f in fields] for i in ids]


def table(dataset: str, rows: list[dict], columns: list[str]) -> tuple[list[str], list[list[str]]]:
    """Kopfzeile und Zellen als Text in der gewünschten Spaltenfolge."""
    avail = {c["key"]: c["label"] for c in available_columns(dataset)}
    columns = [c for c in columns if c in avail] or DEFAULT_COLUMNS[dataset]
    tags, vals = _meta_lookup(dataset, [r["id"] for r in rows]) if any(c == "tags" or c.startswith("cf:") for c in columns) else ({}, {})
    fixed = COLUMNS[dataset]
    out = []
    for r in rows:
        line = []
        for c in columns:
            if c == "tags":
                v = ", ".join(tags.get(r["id"], []))
            elif c.startswith("cf:"):
                v = vals.get((r["id"], c[3:]), "")
            else:
                g = fixed[c][1]
                v = g(r) if callable(g) else _get(r, g)
            line.append("" if v is None else str(v))
        out.append(line)
    return [avail[c] for c in columns], out


def to_csv(heads: list[str], rows: list[list[str]]) -> bytes:
    def cell(x: str) -> str:                                    # Formel-Injektion in Tabellenkalkulationen verhindern
        return "'" + x if x[:1] in ("=", "+", "-", "@") else x
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(heads)
    for r in rows:
        w.writerow([cell(x) for x in r])
    return ("﻿" + buf.getvalue()).encode("utf-8")


class _Pdf(FPDF):
    def __init__(self, footer_text: str):
        super().__init__(orientation="L", unit="mm", format="A4")
        self.footer_text = footer_text
        d = _font_dir()
        if d:
            import os
            self.add_font("rep", "", os.path.join(d, "DejaVuSans.ttf"))
            self.add_font("rep", "B", os.path.join(d, "DejaVuSans-Bold.ttf"))
            self.family, self.unicode = "rep", True
        else:
            self.family, self.unicode = "helvetica", False
        self.set_margins(10, 10, 10)
        self.set_auto_page_break(True, margin=14)
        self.alias_nb_pages()

    def t(self, s) -> str:
        s = "" if s is None else str(s)
        if self.unicode:
            return s
        for k, v in FALLBACK.items():
            s = s.replace(k, v)
        return s.encode("latin-1", "replace").decode("latin-1")

    def footer(self) -> None:
        self.set_y(-10)
        self.set_font(self.family, "", 7.5)
        self.set_text_color(100, 116, 139)
        self.cell(0, 4, self.t(self.footer_text), align="L")
        self.set_x(-40)
        self.cell(30, 4, f"Seite {self.page_no()}/{{nb}}", align="R")
        self.set_text_color(0, 0, 0)


def to_pdf(title: str, subtitle: str, heads: list[str], rows: list[list[str]], by: str = "") -> bytes:
    now = time.strftime("%d.%m.%Y %H:%M")
    pdf = _Pdf(f"Strippenwerk · {title} · erstellt {now}" + (f" von {by}" if by else ""))
    pdf.add_page()
    t = pdf.t
    pdf.set_font(pdf.family, "B", 16)
    pdf.multi_cell(0, 8, t(title), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(pdf.family, "", 9.5)
    pdf.set_text_color(100, 116, 139)
    pdf.multi_cell(0, 5, t(subtitle or f"{len(rows)} Einträge"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(2)
    # Spaltenbreiten nach Textlänge (mit Grenzen), auf die Seitenbreite skaliert
    weights = [min(40, max(6, len(h) + 2, *(len(r[i]) for r in rows[:300]) if rows else [0])) for i, h in enumerate(heads)]
    total = sum(weights) or 1
    widths = [pdf.epw * w / total for w in weights]
    pdf.set_font(pdf.family, "", 8)
    with pdf.table(col_widths=widths, line_height=4.2, text_align="LEFT", v_align="TOP", padding=1.1, repeat_headings=1,
                   headings_style=FontFace(emphasis="BOLD", fill_color=GREY), borders_layout="HORIZONTAL_LINES") as tb:
        h = tb.row()
        for c in heads:
            h.cell(t(c))
        for r in rows:
            row = tb.row()
            for c in r:
                row.cell(t(c))
    return bytes(pdf.output())


def render(dataset: str, params: dict, columns: list[str], fmt: str, title: str, me: Principal) -> tuple[bytes, str, str]:
    """Liefert (Inhalt, Mime-Typ, Dateiendung)."""
    if fmt not in ("csv", "pdf"):
        raise HTTPException(400, "Format muss csv oder pdf sein")
    rows = fetch(dataset, params, me)
    heads, cells = table(dataset, rows, columns)
    if fmt == "csv":
        return to_csv(heads, cells), "text/csv; charset=utf-8", "csv"
    f = clean_params(dataset, params)
    sub = f"{LABELS[dataset]}: {len(cells)} Einträge" + (" · Filter: " + ", ".join(f"{k}={v}" for k, v in f.items()) if f else "")
    return to_pdf(title, sub, heads, cells, me.name), "application/pdf", "pdf"
