"""Dateiablage: Speichern, Prüfen und Ausliefern von Anhängen an Objekten.

* Die Datei landet unter ``<data_dir>/files/<stored_name>`` mit zufälligem Namen; der ursprüngliche Name steht nur in der Datenbank.
* Der Typ wird am **Inhalt** erkannt, nicht an Endung oder Angabe des Browsers. Erlaubt sind Bilder (JPEG, PNG, WebP) und Dokumente
  (PDF, Text/CSV, Office-Formate als ZIP-Container). HTML, SVG und ausführbare Dateien sind nicht dabei.
* Bilder werden nach der EXIF-Lage gedreht, auf höchstens ``MAX_EDGE`` Pixel verkleinert und **ohne Metadaten** neu gespeichert
  (Handyfotos enthalten sonst z. B. die GPS-Position). Dazu entsteht eine Vorschau ``<stored_name>.thumb.jpg``.
* ``sweep()`` löscht Dateien, zu denen es keinen Eintrag mehr gibt (Objekt gelöscht, Wiederherstellung einer älteren Sicherung).
"""
from __future__ import annotations

import hashlib
import io
import os
import re
import secrets
import unicodedata
from pathlib import Path
from typing import Optional

from fastapi import HTTPException

from . import db
from .config import settings

MAX_EDGE = 4096                    # längste Kante gespeicherter Bilder
THUMB_EDGE = 400
MAX_PIXELS = 60_000_000            # Schutz vor „Dekompressionsbomben“
MAX_PER_OBJECT = 200
OBJECT_TYPES = ("device", "site", "location", "cable", "contract")

IMAGE_TYPES = {"jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp"}
OFFICE_EXT = {"docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
              "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
              "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
              "odt": "application/vnd.oasis.opendocument.text", "ods": "application/vnd.oasis.opendocument.spreadsheet"}
TEXT_EXT = {"txt": "text/plain", "csv": "text/csv", "log": "text/plain", "md": "text/plain"}
NAME_RE = re.compile(r"^[0-9a-f]{32}$")


def files_dir() -> Path:
    d = Path(settings.data_dir) / "files"
    d.mkdir(parents=True, exist_ok=True)
    return d


def max_bytes() -> int:
    return settings.max_upload_mb * 1024 * 1024


def clean_name(name: str) -> str:
    """Dateiname ohne Pfad und Steuerzeichen, höchstens 120 Zeichen (Endung bleibt erhalten)."""
    name = unicodedata.normalize("NFC", os.path.basename((name or "").replace("\\", "/"))).strip()
    name = "".join(ch for ch in name if ch.isprintable() and ch not in '<>:"/\\|?*')
    if not name or name in (".", ".."):
        name = "datei"
    if len(name) > 120:
        stem, dot, ext = name.rpartition(".")
        name = (stem[:110] + "." + ext[:8]) if dot and len(ext) <= 8 else name[:120]
    return name


def _ext(name: str) -> str:
    return name.rpartition(".")[2].lower() if "." in name else ""


def sniff(data: bytes, filename: str) -> tuple[str, str]:
    """(kind, content_type) aus dem Inhalt; 400, wenn der Typ nicht erlaubt ist."""
    if data[:3] == b"\xff\xd8\xff":
        return "image", IMAGE_TYPES["jpeg"]
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image", IMAGE_TYPES["png"]
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image", IMAGE_TYPES["webp"]
    if data[:5] == b"%PDF-":
        return "document", "application/pdf"
    ext = _ext(filename)
    if data[:4] == b"PK\x03\x04" and ext in OFFICE_EXT:
        return "document", OFFICE_EXT[ext]
    if ext in TEXT_EXT and b"\x00" not in data[:65536]:
        try:
            data[:65536].decode("utf-8")
        except UnicodeDecodeError:
            pass                                          # z. B. Windows-1252: als Text trotzdem erlaubt
        return "document", TEXT_EXT[ext] + "; charset=utf-8"
    raise HTTPException(400, "Dateityp nicht erlaubt (Bilder: JPEG, PNG, WebP; Dokumente: PDF, TXT, CSV, DOCX, XLSX, PPTX, ODT, ODS)")


def _process_image(data: bytes, content_type: str) -> tuple[bytes, bytes, int, int]:
    """(Bild ohne Metadaten, Vorschau als JPEG, Breite, Höhe)."""
    from PIL import Image, ImageOps
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    try:
        im = Image.open(io.BytesIO(data))
        im.load()
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise HTTPException(400, "Das Bild ist zu groß (Pixelzahl)") from None
    except Exception:
        raise HTTPException(400, "Das Bild lässt sich nicht lesen") from None
    im = ImageOps.exif_transpose(im)
    if max(im.size) > MAX_EDGE:
        im.thumbnail((MAX_EDGE, MAX_EDGE))
    out = io.BytesIO()
    if content_type == IMAGE_TYPES["png"]:
        im.save(out, "PNG", optimize=True)
    elif content_type == IMAGE_TYPES["webp"]:
        im.save(out, "WEBP", quality=88)
    else:
        (im if im.mode in ("RGB", "L") else im.convert("RGB")).save(out, "JPEG", quality=88, optimize=True)
    th = im.copy()
    th.thumbnail((THUMB_EDGE, THUMB_EDGE))
    if th.mode not in ("RGB", "L"):
        bg = Image.new("RGB", th.size, (255, 255, 255))
        bg.paste(th, mask=th.getchannel("A") if "A" in th.getbands() else None)
        th = bg
    tout = io.BytesIO()
    th.save(tout, "JPEG", quality=80)
    return out.getvalue(), tout.getvalue(), im.width, im.height


def store(object_type: str, object_id: int, filename: str, data: bytes, caption: str, by: str) -> int:
    """Prüft und speichert eine Datei; liefert die ID des Eintrags."""
    import time
    if not data:
        raise HTTPException(400, "Die Datei ist leer")
    if len(data) > max_bytes():
        raise HTTPException(413, f"Die Datei ist größer als {settings.max_upload_mb} MB")
    if db.row("SELECT COUNT(*) AS n FROM attachments WHERE object_type = ? AND object_id = ?", (object_type, object_id))["n"] >= MAX_PER_OBJECT:
        raise HTTPException(409, f"An diesem Objekt hängen schon {MAX_PER_OBJECT} Dateien")
    name = clean_name(filename)
    kind, ctype = sniff(data, name)
    width = height = None
    thumb = None
    if kind == "image":
        data, thumb, width, height = _process_image(data, ctype)
    stored = secrets.token_hex(16)
    path = files_dir() / stored
    path.write_bytes(data)
    os.chmod(path, 0o600)
    if thumb:
        (files_dir() / f"{stored}.thumb.jpg").write_bytes(thumb)
    try:
        return db.execute("""INSERT INTO attachments(object_type, object_id, filename, stored_name, content_type, kind, size, sha256, width, height,
                             caption, created_by, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                          (object_type, object_id, name, stored, ctype, kind, len(data), hashlib.sha256(data).hexdigest(), width, height,
                           caption.strip(), by, time.time()))
    except Exception:
        remove_files(stored)
        raise


def path_of(stored: str, thumb: bool = False) -> Path:
    if not NAME_RE.match(stored):
        raise HTTPException(404, "Datei nicht gefunden")
    p = files_dir() / (f"{stored}.thumb.jpg" if thumb else stored)
    if not p.is_file():
        raise HTTPException(404, "Datei nicht gefunden")
    return p


def remove_files(stored: str) -> None:
    if NAME_RE.match(stored):
        for p in (files_dir() / stored, files_dir() / f"{stored}.thumb.jpg"):
            p.unlink(missing_ok=True)


def sweep() -> int:
    """Dateien ohne Eintrag löschen; liefert die Zahl der entfernten Dateien."""
    known = {r["stored_name"] for r in db.rows("SELECT stored_name FROM attachments")}
    gone = 0
    for p in files_dir().iterdir():
        base = p.name[:-len(".thumb.jpg")] if p.name.endswith(".thumb.jpg") else p.name
        if p.is_file() and NAME_RE.match(base) and base not in known:
            p.unlink(missing_ok=True)
            gone += 1
    return gone


def usage() -> dict:
    r = db.row("SELECT COUNT(*) AS n, COALESCE(SUM(size), 0) AS bytes FROM attachments")
    return {"count": r["n"], "bytes": r["bytes"]}
