# Strippenwerk

Verwaltung und Planung von **Verkabelung und Patchungen** im Browser: vom Switchport über Patchfeld und Dose bis zum Endgerät, dazu Starkstrom,
Anlagennetz, WAN und Telefonie. Schlank gebaut (ein Container: FastAPI + SQLite, Vue 3 + Tailwind), deutsche Oberfläche mit englischer Übersetzung.

**Schwerpunkt ist der Ablauf, nicht die Bestandsliste:** Patchauftrag planen → freigeben → ausführen → bestätigen, mit lückenloser Historie.
Der **Soll/Ist-Abgleich** (LLDP/CDP aus Checkmk) prüft, ob die dokumentierte Verbindung wirklich so steckt. Eine feste Schnittstelle zu
[OpenPlan](https://github.com/bh2005/openplan) verbindet Patchaufträge mit der Projektplanung.

> **Stand:** Version 0.55.0, 503 Backend-Tests. Etappen 1–3 des [Konzepts](docs/konzept.md) sind umgesetzt, dazu große Teile von Etappe 4.
> Änderungen je Version: `backend/app/CHANGELOG.md` (auch in der Verwaltung unter „Releases“). Offene Ideen: [Ideen.md](Ideen.md).

## Funktionen

**Bestand**
- Standorte, Gebäude/Etagen/Räume, **Racks und Schränke** mit Höheneinheiten (vorne/hinten, hochkant, Hutschiene), Rack-Ansicht, HE-Reservierungen;
  Katalog gängiger Gehäuse (z. B. Rittal) mit Maßen
- Geräte mit Ports, Patchfelder mit Vorder-/Rückseite, Dosen, Cluster (z. B. HA-Paare), **Steckmodule** (SFP, Linecards) am Gerät; **Gerätekatalog** mit Port-Vorlagen, je Gerätetyp ein generisches
  Gerät, Industrie-Vorlagen (SPS, Frequenzumrichter, Netzteile, Sicherungen) mit Klemmen
- Assistenten für Gerät, Kabel, Massenverkabelung und Standort; **Autorouting** plant fehlende Patchungen zwischen zwei Ports
- **Import** aus Checkmk (Inventar inkl. LLDP/CDP-Nachbarn, per Skript), **NetBox** (Datei-Upload: Geräte, Racks, Ports, Kabel, Tags und Felder – [docs/netbox-import.md](docs/netbox-import.md)), CSV (mit Spaltenzuordnung), JSON und API – Trockenlauf, atomar, idempotent; aus dem Ergebnis direkt in die Massenänderung
- **Journal:** Notizen mit Art (Info, Erfolg, Warnung, Fehler), Autor und Zeit an Geräten, Locations und Kabeln
- VLAN-Katalog und Portprofile (Dokumentation der Port-Konfiguration, mit Historie)
- **Tags und eigene Felder** an Geräten, Locations/Racks, Kabeln, Standorten, WAN-Leitungen und Aufträgen (Pflichtfelder, Standardwerte, „Objekte mit diesem Tag“);
  in Suche, CSV-Export und NetBox-Import berücksichtigt
- **Kontakte und Rollen:** Ansprechpartner einmal pflegen und mit Rolle an Standort, Raum/Rack und WAN-Leitung hängen; die Seite **Ansprechpartner**
  zeigt Verantwortliche (Standort-Rollen) und Kontakte aller Objekte auf einen Blick, mit Filtern und CSV

**Auswerten und ändern**
- **Gespeicherte Filter** in Geräte-, Kabel-, Auftrags-, WAN-, Energie-, OT-, Gebäude- und Sicherheitsansicht (persönlich oder für alle)
- **Berichtsvorlagen** (Datenart, Filter, Spalten, CSV oder PDF), persönlich oder freigegeben; auf Wunsch **per E-Mail nach Zeitplan** (täglich, wöchentlich, monatlich)
- **Massenänderung mit Vorschau** für Geräte und Kabel (Status, Typ, Modell, Location, Notiz, Tags, Felder …), alles oder nichts, mit **Rückgängig**; auch aus dem Importergebnis
  und dem Soll/Ist-Abgleich heraus
- **Change-Log mit Vorher/Nachher:** je Feld alter und neuer Wert, „Änderungsverlauf“ an den Objektseiten; Löschungen halten die letzten Werte fest; alle Einträge einer
  Aktion tragen dieselbe **Aktion-ID**

**Kabel und Strecken**
- **Verbindungs-Historie:** jede Verbindung mit Zeitraum, wer/welcher Auftrag sie hergestellt und getrennt hat
- **Zeitreise:** Stand der Verkabelung zu einem Zeitpunkt, Vergleich zweier Zeitpunkte (neu, entfernt, umgesteckt, zwischenzeitlich)
- **Pfad-Tracer und Strecken-Editor:** ganze Strecke über Patchfelder und Dosen als Grafik, mit Kabelfarben und LLDP-Abgleich der Enden; Stationen einfügen und entfernen
- **Kabelliste:** Bündel und fest verlegte Kabel (ohne Patchkabel) mit Aufbau, Länge, Messung und Journal; Filter nach Kabelart und **Standort**,
  Gruppierung nach Standort, CSV-Export
- **Kabelbündel:** Trunks und Leerrohre gruppieren; Zuordnung in der Bündel-Ansicht oder direkt in der Massenverkabelung
- **Starkstromkabel** mit Aufbau als Zahlen, z. B. `3x (1×300 mm²)` (parallel, Adern, Querschnitt)
- **Kapazität:** freie/belegte/verplante/reservierte Ports je Kategorie und freie HE je Rack, Engpässe unter einer Schwelle; für Energie zusätzlich kVA
- **Port-Reservierungen:** Ports für Projekte freihalten; doppelt verplante Ports lösen eine Rückfrage aus
- **Aufräumen:** vorläufige Kabel, tote Patchungen, abgelaufene Reservierungen, liegengebliebene Aufträge

**Sonderbereiche** (Menü „Netze“; nur für ausdrücklich freigegebene Benutzer und API-Zugänge sowie globale Administratoren)
- **LAN:** Netzdetails von Switches, Routern und Firewalls. Anders als die übrigen Bereiche hat ihn jeder, bis er gezielt entzogen wird (z. B. Elektrikern). Dann
  bleiben Name, Standort, Rack-Position, Stromanschlüsse und frei/belegt je Port sichtbar; IP-Adressen, Ziele der Datenverbindungen, Glasfaser-Strecken zwischen Patchfeldern, VLANs, Abgleich und Historie nicht
- **WAN:** Leitungsverzeichnis mit Provider, Leitungs-ID, Bandbreite, Vertrag
- **Telefonie:** SIP-Trunks, Kanäle, Rufnummern, SBC und TK-Anlage; Einrichten, Ändern und Kündigen laufen als Positionen in Patchaufträgen
- **Energie:** Transformatoren, Verteiler, Sicherungen, USV, PDU und Starkstromkabel; **Leistungsplanung in kVA** (Nennleistung des Trafos gegen die geplante
  Last der angeschlossenen Verteiler, Restleistung je Speisepunkt)
- **OT / Anlagennetz:** Steuerungen, Bedienpanels, I/O-Module, Antriebe und Industrie-Verkabelung (PROFINET, PROFIBUS)
- **Gebäudetechnik:** Gebäudeautomation (DDC/GLT), Klima/Lüftung/Heizung, Lichtsteuerung, Sensoren und Zähler mit Verkabelung (z. B. KNX)
- **Sicherheitstechnik:** Brandmelde- und Einbruchmeldeanlagen, Zutrittssteuerung und Leser, Kameras und Videorekorder
- **Schreibsperre:** Änderungen an Geräten der Bereiche Energie, OT, Gebäude- und Sicherheitstechnik und an ihren Kabeln sind im ganzen System – Oberfläche, API, Assistenten, Aufträge, Importe –
  nur mit der jeweiligen Freigabe möglich (Datenbank-Trigger, Antwort 403). Wer nur Netzwerkports pflegt, kann so keine Trafo-Abgänge oder SPS umstecken.

**Ablauf**
- **Patchaufträge** (herstellen, trennen, umstecken, Gerät ein-/ausbauen, WAN, SIP-Trunk) mit Konfliktprüfung, automatischem Rückbau-Auftrag bei belegten Ports und Historie
- **Vier-Augen-Prinzip:** wer anlegt/einreicht, gibt nicht frei; wer ausführt, bestätigt nicht – Administratoren können mit Begründung übersteuern (Audit-Log)
- **Arbeitsanweisung als PDF** (nach Ort gruppiert, Höheneinheit, Abhak-Kästchen, Unterschriftenfeld, QR-Code), CSV, Patchliste über mehrere Aufträge, Versand per E-Mail
- **Kabeletiketten mit QR-Code** (Band 12/19/24 mm, A4-Bögen); der Code führt zur Kabelseite – auch vor der Bestätigung und nach dem Umstecken
- **Mobile Techniker-Ansicht** (`/m`): Positionen am Rack abhaken, Etikett scannen, starten und fertigmelden
- **LLDP-Prüfung ausgeführter Aufträge** nach jedem Checkmk-Import; stimmt alles, wird der Auftrag zur Bestätigung vorgeschlagen
- **OpenPlan:** Aufträge als Vorgänge im Projektplan, Status- und Fortschrittsabgleich, Webhook zurück ([docs/openplan.md](docs/openplan.md))

**Verwaltung**
- Benutzer und Rollen (Administrator, Planer, Freigeber, Techniker, Betrachter), auch je Standort; lokal und AD/LDAP; Sonderbereiche je Benutzer oder API-Zugang freischaltbar
- API-Zugänge (Tokens), Audit-Log mit Suche, Filtern und Vorher/Nachher-Werten, E-Mail (SMTP), Server-Zertifikat per ACME
- **Sicherung und Wiederherstellung** (täglich automatisch, Download, Wiederherstellen mit Prüfung)
- Hilfe-Panel (`F1`), Handbuch, Schnellsuche (`Strg+K`), Dark Mode, Sidebar mit gruppierten, einklappbaren Menüs

## Betrieb mit Docker

```bash
docker compose up -d --build                        # Oberfläche und API unter http://localhost:8084
docker compose logs strippenwerk | grep -i passwort     # Start-Passwort, wenn OPP_ADMIN_PASSWORD leer war
```

- **Daten** liegen im Volume `opp-data` (SQLite, TLS-Dateien, Dateiablage unter `/data/files`). **Sicherungen** (Verwaltung → Sicherung, täglich automatisch) liegen im selben Volume unter
  `/data/backups` – für eine Kopie außerhalb des Servers herunterladen oder abholen: `docker compose cp strippenwerk:/data/backups ./backups`.
  Die Uhrzeit der automatischen Sicherung ist die Serverzeit (im Container UTC).
- **HTTPS:** Das Zertifikat lässt sich in der Verwaltung per ACME ausstellen; `TLS_PORT=8443` (siehe `docker-compose.yml`) startet den HTTPS-Listener.
  Für die mobile Ansicht gilt: Kamera-Scan im Browser und QR-Codes auf Etiketten/PDF, die auf dem Handy aufgehen sollen, brauchen eine echte Adresse
  mit HTTPS (nicht `localhost`). Etiketten und heruntergeladene PDFs verwenden die Adresse, unter der die Oberfläche geöffnet ist;
  Links in E-Mails und das PDF im E-Mail-Anhang die „Öffentliche URL der Anwendung“ (Verwaltung → E-Mail).
- **Build hinter einem TLS-inspizierenden Proxy:** Die Proxy-CA muss beim Build für `npm`, `pip` und `apt` (Schrift für die PDFs) bekannt sein.
- **Checkmk:** `tools/checkmk_export.py` überträgt Inventar und LLDP/CDP-Nachbarn – siehe [docs/checkmk-import.md](docs/checkmk-import.md).
  Jeder Import löst den Soll/Ist-Abgleich und die LLDP-Prüfung ausgeführter Aufträge aus.
- **Demodaten:** `tools/demo_data.py --url http://localhost:8084 --password '…'` füllt eine leere Instanz über die API mit zwei Standorten,
  rund 50 Geräten aus allen Bereichen, knapp 60 Kabeln, VLANs, Tags, Kontakten, einem Patchauftrag und (falls vorhanden) Prüfplänen.
  Bricht ab, wenn es schon Standorte gibt.

### Konfiguration

Umgebungsvariablen (Präfix `OPP_`):

| Variable | Bedeutung |
|---|---|
| `OPP_DATA_DIR` | Datenverzeichnis (SQLite, TLS, Sicherungen); im Container `/data` |
| `OPP_ADMIN_USERNAME`, `OPP_ADMIN_PASSWORD` | Start-Administrator, nur beim ersten Start; leer = Zufallspasswort im Log |
| `OPP_SESSION_TTL_HOURS` | Gültigkeit einer Anmeldung (Standard 8) |
| `OPP_MIN_PASSWORD_LEN` | Mindestlänge lokaler Passwörter (Standard 8) |
| `OPP_BACKUP_BACKGROUND` | `0` schaltet die tägliche automatische Sicherung ab (Standard an) |
| `OPP_REPORT_BACKGROUND` | `0` schaltet den zeitgesteuerten E-Mail-Versand der Berichtsvorlagen ab (Standard an; setzt eingerichtetes SMTP voraus) |
| `OPP_MAX_UPLOAD_MB` | Dateiablage: höchste Größe je Datei in MB (Standard 20) |
| `OPP_CORS_ORIGINS` | nur Entwicklung: erlaubte Ursprünge (Vite-Dev-Server) |
| `TLS_PORT` | zusätzlicher HTTPS-Listener, sobald ein Zertifikat vorliegt |
| `FORCE_HTTPS` | `1` leitet HTTP auf HTTPS um, aber erst wenn der HTTPS-Listener wirklich läuft (Ausnahmen: ACME-HTTP-01, `/health`); nur ohne vorgeschalteten TLS-Proxy |
| `PUBLIC_HTTPS_PORT` | Port in der Weiterleitung (Standard `443`) |

## Entwicklung

```bash
cd backend
python -m venv .venv && . .venv/bin/activate        # Python 3.12
pip install -r requirements-dev.txt
python -m pytest -q                                   # Tests
OPP_ADMIN_PASSWORD=ChangeMe-123 uvicorn app.main:app --reload    # API und Swagger unter http://localhost:8000/api/docs

cd ../frontend && npm install && npm run dev          # Oberfläche mit Hot Reload auf http://localhost:5173 (Proxy auf :8000)
```

Datenbankänderungen sind SQL-Migrationen unter `backend/migrations/` (werden beim Start angewendet). Die CI (GitHub Actions) führt die Backend-Tests aus
und baut die Oberfläche.

## Dokumentation

- [docs/konzept.md](docs/konzept.md) – Datenmodell, Ablauf, Rollen, Etappen und Stand der Umsetzung
- [docs/workflows/](docs/workflows/README.md) – Abläufe mit Beispielen: Soll/Ist-Abgleich, Checkmk-Anbindung, Verbindungs-Historie, Releases
- [docs/checkmk-import.md](docs/checkmk-import.md) – Import aus Checkmk
- [docs/openplan.md](docs/openplan.md) – Anbindung an OpenPlan
- [docs/netbox-import.md](docs/netbox-import.md) – NetBox-Import: Dateien, Zuordnung, Tags und Felder
- [docs/netbox-vergleich.md](docs/netbox-vergleich.md) – Vergleich mit NetBox: was übernommen wurde und was bewusst nicht
- [Ideen.md](Ideen.md) – umgesetzte und offene Ideen
- In der Anwendung: Hilfe-Panel (`F1`) und Handbuch

## Lizenz

MIT – siehe [LICENSE](LICENSE).
