"""Strippenwerk – FastAPI-Anwendung."""
from __future__ import annotations

import logging
import os
import uuid

import anyio
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from . import access, acme_client, audit, auth, db, backup, livechange, notifications, releases, report_schedule
from .config import settings
from .routers import changes as changes_router, poe as poe_router, rackpower as rackpower_router, live as live_router, accounts, backups, catalog, clusters, cleanup as cleanup_router, compare, documents, history, imports, labels, numbers, portreservations, rackreservations, bundles, journal, meta, saved_filters, bulk, modules, contacts, reports as reports_router, inspections as inspections_router, contracts as contracts_router, attachments as attachments_router, energy, ot, building, security, routing as routing_router, stations, vlans, masterdata, notify, openplan, overview, patchlists, releases as releases_router, search, serverconfig, siptrunks, wan, wizards, workorders
from .static import find_static_dir, register_static

logger = logging.getLogger("opp")

app = FastAPI(
    title="Strippenwerk API",
    version=releases.current_version("0.1.0"),
    description="Verwaltung und Planung von Verkabelung/Patchungen – Stammdaten, Import, Aufträge.",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)

if settings.cors_origins.strip():
    app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
                       allow_methods=["*"], allow_headers=["*"])

# HTTP -> HTTPS: nur wenn FORCE_HTTPS=1 UND der HTTPS-Listener tatsächlich läuft (Marker DATA_DIR/tls/serving). So sperrt man sich nie aus,
# solange noch kein Zertifikat existiert. Ausgenommen: ACME-HTTP-01 und der Health-Check (Docker/Monitoring).
# Nur verwenden, wenn Strippenwerk selbst TLS terminiert (nicht hinter einem Reverse-Proxy, der TLS abschließt – sonst Weiterleitungsschleife).
FORCE_HTTPS = os.environ.get("FORCE_HTTPS", "").lower() in ("1", "true", "yes")
PUBLIC_HTTPS_PORT = os.environ.get("PUBLIC_HTTPS_PORT", "443")
HTTP_EXEMPT = ("/.well-known/acme-challenge/", "/health")


def _host(h: str) -> str:
    """Host-Header ohne Port (IPv6-Literale bleiben in Klammern)."""
    if h.startswith("["):
        return h.split("]")[0] + "]"
    return h.rsplit(":", 1)[0] if ":" in h else h


@app.middleware("http")
async def https_redirect(request, call_next):
    if (FORCE_HTTPS and request.url.scheme == "http" and not request.url.path.startswith(HTTP_EXEMPT)
            and acme_client.TLS_DIR.joinpath("serving").exists()):
        host = _host(request.headers.get("host") or "")
        if host:
            port = "" if PUBLIC_HTTPS_PORT == "443" else ":" + PUBLIC_HTTPS_PORT
            query = "?" + request.url.query if request.url.query else ""
            return RedirectResponse("https://%s%s%s%s" % (host, port, request.url.path, query), status_code=308)
    return await call_next(request)


@app.middleware("http")
async def energy_guard(request, call_next):
    """Schreibende Aufrufe ohne Freigabe setzen je Sonderbereich die DB-Sperre (Trigger, Migrationen 0047, 0049, 0052)."""
    guards = (("lan", db.lan_blocked_var), ("energy", db.energy_blocked_var), ("ot", db.ot_blocked_var), ("building", db.building_blocked_var), ("security", db.security_blocked_var))
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.url.path.startswith("/api/"):
        def resolve():
            try:
                p = auth._resolve_principal(request.headers.get("x-auth-token"), request.headers.get("x-api-key"), request.headers.get("authorization"))
                return [not p.can_see(area) for area, _ in guards]
            except Exception:       # nicht angemeldet o. Ä.: die Endpunkte lehnen selbst ab
                return [False] * len(guards)
        for (_, var), blocked in zip(guards, await anyio.to_thread.run_sync(resolve)):
            var.set(blocked)
    elif request.method in ("GET", "HEAD") and request.url.path.startswith("/api/"):
        def hidden():
            try:
                return not auth._resolve_principal(request.headers.get("x-auth-token"), request.headers.get("x-api-key"), request.headers.get("authorization")).can_see("lan")
            except Exception:
                return False
        db.lan_hidden_var.set(await anyio.to_thread.run_sync(hidden))
    return await call_next(request)


@app.middleware("http")
async def request_id_mw(request, call_next):
    """Jeder API-Aufruf bekommt eine Request-ID: alle Audit-Einträge der Aktion tragen sie, die Antwort liefert sie als ``X-Request-ID``."""
    if not request.url.path.startswith("/api/"):
        return await call_next(request)
    rid = uuid.uuid4().hex[:12]
    audit.request_id_var.set(rid)
    response = await call_next(request)
    response.headers["X-Request-ID"] = rid
    return response


@app.middleware("http")
async def track_changes(request, call_next):
    """Erfolgreiche schreibende API-Aufrufe erhöhen die Änderungs-Revision (wer, wann) – Grundlage für „Neu laden“ in der Oberfläche."""
    response = await call_next(request)
    actor = getattr(request.state, "actor", None)
    if actor and livechange.counts(request.method, request.url.path, response.status_code):
        livechange.bump(*actor)
    return response


# Funktionen, die den Netzaufbau offenlegen (Abgleich, Strecken, Routing, VLANs, Historie, Assistenten), nur mit LAN-Freigabe
LAN_ONLY = [Depends(access.require_area("lan"))]
app.include_router(accounts.router)
app.include_router(live_router.router)
app.include_router(masterdata.router)
app.include_router(catalog.router)
app.include_router(clusters.router)
app.include_router(wizards.router, dependencies=LAN_ONLY)
app.include_router(serverconfig.router)
app.include_router(imports.router)
app.include_router(overview.router)
app.include_router(workorders.router)
app.include_router(patchlists.router)
app.include_router(notify.router)
app.include_router(openplan.router)
app.include_router(wan.router)
app.include_router(siptrunks.router)
app.include_router(numbers.router)
app.include_router(compare.router, dependencies=LAN_ONLY)
app.include_router(stations.router, dependencies=LAN_ONLY)
app.include_router(routing_router.router, dependencies=LAN_ONLY)
app.include_router(releases_router.router)
app.include_router(search.router)
app.include_router(history.router, dependencies=LAN_ONLY)
app.include_router(backups.router)
app.include_router(labels.router)
app.include_router(documents.router)
app.include_router(portreservations.router)
app.include_router(bundles.router)
app.include_router(journal.router)
app.include_router(meta.router)
app.include_router(saved_filters.router)
app.include_router(bulk.router)
app.include_router(modules.router)
app.include_router(contacts.router)
app.include_router(changes_router.router)
app.include_router(poe_router.router, dependencies=LAN_ONLY)
app.include_router(rackpower_router.router, dependencies=LAN_ONLY)
app.include_router(reports_router.router)
app.include_router(energy.router)
app.include_router(ot.router)
app.include_router(building.router)
app.include_router(security.router)
app.include_router(inspections_router.router)
app.include_router(contracts_router.router)
app.include_router(attachments_router.router)
app.include_router(rackreservations.router)
app.include_router(cleanup_router.router, dependencies=LAN_ONLY)
app.include_router(vlans.router, dependencies=LAN_ONLY)


@app.on_event("startup")
async def startup() -> None:
    generated = auth.init()
    if generated:
        logger.warning("Start-Admin '%s' angelegt mit generiertem Passwort: %s (bitte nach der Anmeldung ändern)",
                       settings.admin_username, generated)
    # Sync-Routen laufen in einem Thread-Pool; die Obergrenze verhindert, dass viele parallele Anfragen eine kleine VM überlasten.
    notifications.start_background()          # tägliche Erinnerungen (Reservierungen laufen ab)
    report_schedule.start_background()        # wiederkehrender Berichtsversand per E-Mail
    backup.start_background()                # tägliche automatische Sicherung (Einstellung in der Verwaltung)
    acme_client.start_background()           # prüft regelmäßig, ob das Server-Zertifikat erneuert werden muss
    anyio.to_thread.current_default_thread_limiter().total_tokens = 8


@app.get("/.well-known/acme-challenge/{token}", include_in_schema=False)
def acme_challenge(token: str):
    """HTTP-01-Validierung der CA (öffentlich, nur aktive Tokens)."""
    from fastapi import HTTPException
    from fastapi.responses import PlainTextResponse
    ka = acme_client.CHALLENGES.get(token)
    if not ka:
        raise HTTPException(404)
    return PlainTextResponse(ka)


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "version": app.version}


# Muss zuletzt stehen: liefert die Oberfläche (falls gebaut) für alle Pfade außerhalb der API
register_static(app, find_static_dir(settings.static_dir))
