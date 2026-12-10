"""SQLite-Zugriff (nur Standardbibliothek) und einfache SQL-Migrationen."""
from __future__ import annotations

import contextlib
import contextvars
import os
import sqlite3
import threading
import time
from pathlib import Path
from typing import Iterator, Optional

from . import lanview
from .config import settings

_lock = threading.RLock()

# Energie-Sperre: wird pro Anfrage von der Middleware gesetzt (True = Schreibzugriff auf Energie-Objekte verboten).
# Außerhalb einer Anfrage (Start, Migrationen, Hintergrundjobs, Tests) bleibt der Standard False -> nichts wird gesperrt.
energy_blocked_var: contextvars.ContextVar[bool] = contextvars.ContextVar("energy_blocked", default=False)
ot_blocked_var: contextvars.ContextVar[bool] = contextvars.ContextVar("ot_blocked", default=False)
building_blocked_var: contextvars.ContextVar[bool] = contextvars.ContextVar("building_blocked", default=False)
security_blocked_var: contextvars.ContextVar[bool] = contextvars.ContextVar("security_blocked", default=False)
lan_blocked_var: contextvars.ContextVar[bool] = contextvars.ContextVar("lan_blocked", default=False)    # Schreiben ohne LAN-Freigabe
lan_hidden_var: contextvars.ContextVar[bool] = contextvars.ContextVar("lan_hidden", default=False)      # Lesen ohne LAN-Freigabe
LAN_MSG = "Änderungen an Switches, Routern, Firewalls und ihren Datenverbindungen erfordern die Freigabe für den Bereich LAN"
BUILDING_MSG = "Änderungen an Einrichtungen der Gebäudetechnik erfordern die Freigabe für den Bereich Gebäudetechnik"
SECURITY_MSG = "Änderungen an Brandmelde-, Einbruchmelde-, Zutritts- und Videotechnik erfordern die Freigabe für den Bereich Sicherheitstechnik"
OT_MSG = "Änderungen an Steuerungen, Antrieben, Bedienpanels und I/O-Modulen erfordern die Freigabe für den Bereich OT / Anlagennetz"
ENERGY_MSG = "Änderungen an Energie-Einrichtungen und Starkstromkabeln erfordern die Freigabe für den Bereich Energie"
MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"


def db_path() -> str:
    return os.path.join(settings.data_dir, "opp.db")


@contextlib.contextmanager
def conn() -> Iterator[sqlite3.Connection]:
    """Verbindung mit Commit/Rollback und garantiertem Schließen; Fremdschlüssel sind aktiv."""
    os.makedirs(settings.data_dir, exist_ok=True)
    c = sqlite3.connect(db_path(), timeout=15)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    c.create_function("lan_blocked", 0, lambda: 1 if lan_blocked_var.get() else 0)
    c.create_function("energy_blocked", 0, lambda: 1 if energy_blocked_var.get() else 0)
    c.create_function("ot_blocked", 0, lambda: 1 if ot_blocked_var.get() else 0)
    c.create_function("building_blocked", 0, lambda: 1 if building_blocked_var.get() else 0)
    c.create_function("security_blocked", 0, lambda: 1 if security_blocked_var.get() else 0)
    try:
        if lan_hidden_var.get():
            lanview.apply(c)
        with c:
            yield c
    except sqlite3.IntegrityError as e:
        if "ENERGY_FORBIDDEN" in str(e):
            from fastapi import HTTPException
            raise HTTPException(403, ENERGY_MSG) from None
        if "OT_FORBIDDEN" in str(e):
            from fastapi import HTTPException
            raise HTTPException(403, OT_MSG) from None
        for code, msg in (("LAN_FORBIDDEN", LAN_MSG), ("BUILDING_FORBIDDEN", BUILDING_MSG), ("SECURITY_FORBIDDEN", SECURITY_MSG)):
            if code in str(e):
                from fastapi import HTTPException
                raise HTTPException(403, msg) from None
        raise
    finally:
        c.close()


@contextlib.contextmanager
def transaction() -> Iterator[sqlite3.Connection]:
    """Mehrere Schreibzugriffe atomar: alles oder nichts (Rollback bei Fehler), andere Zugriffe warten."""
    with _lock, conn() as c:
        yield c


def migrate() -> list[str]:
    """Wendet alle noch nicht angewendeten Migrationen (migrations/NNNN_name.sql) der Reihe nach an."""
    applied: list[str] = []
    with _lock, conn() as c:
        c.execute("CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY, applied_at REAL NOT NULL)")
        done = {r["name"] for r in c.execute("SELECT name FROM schema_migrations")}
        for f in sorted(MIGRATIONS_DIR.glob("*.sql")):
            if f.name in done:
                continue
            c.executescript(f.read_text(encoding="utf-8"))
            c.execute("INSERT INTO schema_migrations(name, applied_at) VALUES (?,?)", (f.name, time.time()))
            applied.append(f.name)
    try:
        os.chmod(db_path(), 0o600)
    except OSError:
        pass
    return applied


def rows(sql: str, args: tuple = ()) -> list[dict]:
    with _lock, conn() as c:
        return [dict(r) for r in c.execute(sql, args)]


def row(sql: str, args: tuple = ()) -> Optional[dict]:
    with _lock, conn() as c:
        r = c.execute(sql, args).fetchone()
        return dict(r) if r else None


def execute(sql: str, args: tuple = ()) -> int:
    """Führt eine Schreibanweisung aus und liefert lastrowid."""
    with _lock, conn() as c:
        return c.execute(sql, args).lastrowid


def get_setting(key: str, default: str = "") -> str:
    r = row("SELECT value FROM app_settings WHERE key=?", (key,))
    return r["value"] if r else default


def put_settings(values: dict) -> None:
    with _lock, conn() as c:
        for k, v in values.items():
            c.execute("INSERT INTO app_settings(key, value) VALUES (?,?) "
                      "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, str(v)))
