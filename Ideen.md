# Strippenwerk – Ideen und offene Punkte

Stand: 2026-12-29 (Version 0.57.0). Ursprünglich ein Abgleich von [docs/konzept.md](docs/konzept.md) mit dem Code (22.11.2026); die Punkte sind seitdem großteils umgesetzt.

## Offen

- **Dateiablage an Objekten**
  Anhänge an Geräten, Räumen/Racks, Standorten, Kabeln und Wartungsverträgen: Bilder mit Vorschau (Montageort eines Access Points, Rackfront, Typenschild; Foto direkt aus der mobilen Ansicht) und Dokumente (Vertrags-PDF, Prüfprotokoll, Datenblatt). Ablage im Datenvolume, in der Sicherung enthalten, Größe und Dateitypen begrenzt, Rechte wie am Objekt.
- **Wartung und Prüfung, weitere Schritte** (Prüffristen seit 0.56.0, Wartungsverträge seit 0.57.0)
  - *Mängelverfolgung:* Mängel aus einer Prüfung als eigene Punkte mit Frist, Verantwortlichem und „behoben am“; „Mängel offen“ endet erst, wenn alle behoben sind.
  - *Wartung als Downtime in Checkmk:* für einen geplanten Termin per Klick eine Downtime der betroffenen Hosts setzen (Checkmk-REST-Anbindung vorhanden).
  - *Lebenszyklus je Gerät:* Garantieende, End-of-Sale, End-of-Support; Support-Verträge (Switches, Firewalls, Lizenzen) als Vertragsart, Erinnerung wie bei den Verträgen.
  - *Fälligkeiten als Kalender:* abonnierbarer iCal-Feed je Benutzer mit Prüfterminen und Kündigungsfristen (Outlook, Thunderbird).
  - *Prüfpläne für viele Geräte:* über die Massenänderung, z. B. DGUV V3 für alle Geräte eines Raums oder alle Rauchmelder.
  - *Checklisten je Prüfplan:* feste Prüfpunkte, beim Eintragen abhaken, auch in der mobilen Techniker-Ansicht.
  - *Kostenübersicht:* Vertragskosten je Standort und Jahr als Berichtsvorlage.
- **Demo-Instanz** (z. B. Render)
  Schalter für einen Demo-Modus: feste Demo-Konten, regelmäßiges Zurücksetzen mit `tools/demo_data.py`, alles nach außen abgeschaltet (Mail, Checkmk, OpenPlan, externe Sicherungen, ACME).
- **Telefonie, weitere Schritte**
  kritische Sonderanschlüsse (Aufzugnotruf, BMA, EMA, Fax) mit Warnung beim Trennen, SBC-Zonen und TLS-Zertifikatsablauf, Import der Nebenstellen aus der HiPath.
- **VLAN-Soll/Ist für Trunks, Voice-VLANs und andere Hersteller**
  Checkmk liefert VLANs nur für Cisco und nur Access-VLANs (Plugin `inv_cisco_vlans`). Für Trunks/Voice bräuchte es eigene Daten
  (z. B. CISCO-VTP-MIB oder ein eigenes Inventar-Plugin).
- **Webhooks nach außen** (Konzept, Etappe 4)
  Bisher gibt es nur den eingehenden OpenPlan-Webhook. Ereignisse wie „Auftrag bestätigt“ oder „LLDP-Abweichung“ an andere Systeme melden
  (signiert, mit Wiederholung) – nach dem Muster von OpenPlan.
- **Historie für Geräte-Orte und Patchfeld-Paare**
  Historisiert sind nur Verbindungen; Zeitreise und „Pfad am Datum“ zeigen Orte und Durchschleifungen mit dem heutigen Stand.
- **Sicherungsziel SFTP**
  Externe Ziele gibt es für Verzeichnis (NAS), S3 und WebDAV; SFTP bräuchte ein zusätzliches Paket (`paramiko`).
- **NetBox-Anbindung per API** (nach dem Datei-Upload, 0.32.0)
  Direktabruf aus der NetBox-REST-API mit Token statt Upload, regelmäßig und idempotent (wie der Checkmk-Import). Außerdem: Konsolen- und Stromports,
  Kabel mit mehreren Terminierungen je Seite, Zuordnung von Rollen/Standorten in der Oberfläche statt als JSON, Export „Current view“ mit lesbaren Spaltenüberschriften.
- **Gebäude- und Sicherheitstechnik vertiefen** (die Bereiche gibt es seit 0.36.0, Prüffristen seit 0.56.0)
  Ringleitungen/Meldergruppen (mit Ringprüfung über die Kabel) und Türen/Zutrittspunkte als eigene Objekte, jeweils auch mit Prüfplänen.
- **OT-Bereich schärfen**
  Industrie-Switches im Schaltschrank gibt es seit 0.37.0 als eigenen Typ „Industrie-Switch (OT)“; vorhandene SCALANCE-Switches und Gateways zählen aber noch als normale Switches/Gateways und sind nicht gesperrt (bei Bedarf auf den OT-Typ umstellen, Gateways bräuchten einen eigenen Typ).
  Dazu Feldbus-Topologie (Linie/Ring), Zuordnung Steuerung ↔ Anlage/Maschine.
- **Energie erweitern**
  Leistungsplanung nur nach kVA; Einspeisung/Redundanz mit N-1-Prüfung gibt es seit 0.33.0; offen sind Auslastung je Phase und Sicherungs-Selektivität (die Warnung bei Last über Nennleistung zeigt die Geräteansicht von Trafo/Verteiler/Sicherung seit 0.32.2). Das ausdrückliche „gespeist von“ je Kabel gibt es seit 0.34.0.
- **Gespeicherte Filter ausweiten, Export-Vorlagen** (aus dem NetBox-Vergleich)
  Gespeicherte Filter gibt es für Geräte, Kabel, Aufträge und WAN-Leitungen; Berichtsvorlagen (CSV/PDF mit festen Spalten, auch Tags und Felder) seit 0.44.0. Seit 0.48.0 auch für Energie, OT, Gebäude- und Sicherheitstechnik. Offen: Standorte sowie weitere Datenarten (Ports, Racks, Kontakte).
- **Tags und Felder ausweiten**
  Tags und eigene Felder gibt es an Geräten, Locations/Racks, Kabeln, Standorten, WAN-Leitungen und Aufträgen (0.43.0), mit Pflichtfeld, Standardwert, „Objekte mit diesem Tag“, Suche, CSV-Export von Kabelliste/WAN und NetBox-Import (0.45.0). Offen: Ports als Objektart, Tags/Felder in weiteren Exporten, Pflichtfelder für schon vorhandene Objekte nachträglich erzwingen.
- **Weitere NetBox-Kandidaten** (siehe [docs/netbox-vergleich.md](docs/netbox-vergleich.md))
  Kontakte an weiteren Objekten (Gerät, Kabel, Telefonie) und Kontakt-Import, Schacht-Definitionen am Gerätemodell (Module gibt es seit 0.41.0, Stacks über Cluster), halbe HE, Change-Log auch für Kataloge, Kabel-Löschungen und Änderungen über Import/Sync.
- **Bulk-Edit ausweiten**
  Die Massenänderung mit Vorschau gibt es für Geräte (Status, Typ, Hersteller, Modell, Location, Notiz, Tags, eigene Felder) und Kabel (Kabelart, Farbe, Notiz, vorläufig, Tags, eigene Felder), jeweils mit „Rückgängig“ (0.46.0). Offen: Ports und Locations, Geräte ins Rack/auf HE verschieben, Rückgängig über die Zeitreise statt über das Änderungsprotokoll.
- **Daten gegen Datenblätter prüfen**
  Maße der Rittal-Gehäuse und Port-Vorlagen der Siemens-Geräte (SIMATIC, SCALANCE, ET 200SP) wurden aus dem Kopf angelegt; vor dem produktiven Einsatz gegen die Datenblätter abgleichen.

## Umgesetzt

| Thema | PR |
|---|---|
| Verbindungs-Historie (`cable_history`, „Stand am“ auf der Geräteseite) | #1 |
| Vier-Augen-Prinzip (immer, Admin-Ausnahme mit Begründung) | #1 |
| Sicherung und Wiederherstellung (ZIP mit DB und TLS, täglich automatisch) | #2 |
| Kabeletiketten mit QR-Code (Band 12/19/24 mm, A4-Bögen, Scan-Ziel `/q/k/…`) | #3 |
| Arbeitsanweisung als PDF (Auftrag, Patchliste, E-Mail-Anhang) | #4 |
| Port-Reservierungen und Schutz vor doppelter Verplanung | #5 |
| Mobile Techniker-Ansicht (`/m`) | #6 |
| Pfad-Tracer als Grafik (beide Richtungen, LLDP-Abgleich der Enden) | #7 |
| Kapazitätsplanung (Ports je Kategorie, HE je Rack, Engpässe) | #8 |
| Zeitreise (Stand am, Vergleich, Pfad zu einem Zeitpunkt); Zeitzonen-Fehler bei „Stand am“ behoben | #9 |
| LLDP-Prüfung ausgeführter Aufträge, Vorschlag zur Bestätigung | #10 |
| README und Konzept auf den aktuellen Stand gebracht | #11 |
| VLAN/Portprofil als Attribut (Katalog, Profile, Port-Konfiguration mit Historie, Aufträge) | #19 |
| VLAN-Soll/Ist über Checkmk (Access-VLANs, Cisco), „Ist übernehmen“ | #20 |
| Arbeitsplatz-Assistent (Dose → Patchfeld → freier Switchport, Profil/VLAN, Auftrag) | #21 |
| E-Mail an Freigeber bei „zur Bestätigung vorgeschlagen“, persönliche Benachrichtigungen | #22 |
| Profil: weitere Benachrichtigungen, Standard-Standort, Startseite, alle anderen abmelden | #23 |
| Abwesenheit und Vertretung | #24 |
| Soll/Ist: „Verbindung übernehmen“ (vorläufiges Direktkabel), Verbindungs-Historie als Seitenleiste, Release-Tab, `index.html` ohne Cache | #25 |
| Soll/Ist: „In Bestand übernehmen“ für unbekannte Nachbargeräte | #26 |
| Checkmk-REST-Anbindung: Host prüfen, mit Ping und Standort-Tag anlegen (Aktivierung in Checkmk) | #26 |
| Strecken-Editor: ganze Strecke als Seitenleiste, Kabel bearbeiten, Zwischenstationen einfügen/entfernen | #26 |
| Dokumentation der Abläufe mit Beispielen (`docs/workflows/`) | #26 |
| Autorouting: fehlende Patchungen zwischen Quell- und Zielport automatisch planen, neues Gerät als „geplant“ anlegen | #26 |
| Strecken-Editor: Umstecken (Ziel ändern) | #26 |
| Externe Sicherungsziele (NAS-Verzeichnis, S3, WebDAV), optional verschlüsselt, Wiederherstellung vom Ziel | #26 |
| Filter für Locations bei Racks & Schränke und bei den Standorten | #26 |
| Dark Mode: Standard-Textfarbe, Audit-Log lesbar | #26 |
| Checkmk: ausstehende Änderungen anzeigen und aus Strippenwerk aktivieren (nur ohne fremde Änderungen) | #26 |
| Aufräumen: vorläufige Kabel, von LLDP nicht gesehene Verbindungen, abgelaufene Reservierungen, liegengebliebene Aufträge, geplante Geräte ohne Auftrag; wöchentlicher Bericht an die Admins | #27 |
| Abwesenheiten aus OpenPlan übernehmen, Standard-Vertretung (OpenPlan: `GET /api/absences`, Token-Freigabe „Abwesenheiten“) | #28 |
| Geräte aus OpenPlan übernehmen (Geräte-Rollouts → geplante Geräte, Rückverweis in OpenPlan) | #29 |
| „Nicht gesehen seit …“: LLDP-Verlauf je Verbindung (zuletzt gesehen, fehlt seit) in Soll/Ist und Aufräumbericht | #30 |
| Änderungen anderer bemerken (Revision, Hinweis „Neu laden“) | #31 |
| Light Mode in Graustufen | #32 |
| Untertitel „Strippenwerk – so isses.“ | #33 |
| Englisch, Etappe 1: Grundgerüst (`i18n.js`, `locales/`), Sprachwahl im Profil und auf der Anmeldeseite, Rahmen und Übersicht | #34 |
| Englisch, Etappe 2: Bestand (Standorte, Geräte, Racks, Strecken, Geräte-Assistent) | #35 |
| Englisch, Etappe 3: Patchaufträge (Liste, Detail, mobile Ansicht, Patchliste, Etiketten, Reservierungen, Kabel-Assistenten) | #36 |
| Englisch, Etappe 4: Analyse (Soll/Ist, Kapazität, Zeitreise, Aufräumen, VLANs, WAN, Katalog) | #37 |
| Englisch, Etappe 5: Verwaltung und Import (Oberfläche vollständig) | #38 |
| Handbuch und Hilfe auf Englisch; Handbuch aktualisiert | #39 |
| Englisch für Mails (Sprache des Empfängers), PDF, CSV und Etikettenformate – Strippenwerk vollständig zweisprachig | #40 |
| Tests unter Python 3.9 (CI prüft 3.9 und 3.12); Warnung bei Checkmk-Anbindung ohne HTTPS | #41 |
| Telefonie: Gerätetypen und Port-Medien (HiPath), SIP-Trunks mit SBC/TK-Anlage/WAN, Aufträge; WAN und Telefonie nur mit Freigabe | #42 |
| Telefonie: Rufnummernplan (Blöcke, Durchwahlen frei/reserviert/vergeben, Suche, CSV) | #43 |
| Telefonie: Telefon am Arbeitsplatz (PoE an Ports, Assistent mit Telefon/PC dahinter/Durchwahl, Anschlussübersicht) | 0.35.0, #8 |
| Kabelbündel, HE-Reservierungen im Rack, Kabelliste (CSV), Starkstrom-Aufbau, Gehäusekatalog (Rittal) | 0.27.0 |
| Journal an Geräten, Locations und Kabeln; generische Geräte je Typ, Sicherungen, Siemens-Vorlagen, Industrie-Klemmen | 0.28.0 |
| Energie: Sonderbereich mit Schreibsperre, kVA-Leistungsplanung, Kabellisten nach Standort | 0.29.0, 0.30.0 |
| OT / Anlagennetz als Sonderbereich mit Schreibsperre | 0.31.0 |
| NetBox-Import per Datei-Upload | 0.32.0, #3 |
| Schreibsperre sichtbar (Hinweis am Gerät, gesperrte Typen in Formular und Assistent), Überlast-Warnung bei Energie | 0.32.1, 0.32.2, #4, #5 |
| Energie: Einspeisung und Redundanz mit N-1-Prüfung, ausdrückliche Speiserichtung je Kabel | 0.33.0, 0.34.0, #6, #7 |
| Gebäudetechnik und Sicherheitstechnik als Sonderbereiche; Port-Sperre auch für PoE | 0.36.0, 0.36.1, #9 |
| LAN als geschützter Bereich, Gerätetyp „Industrie-Switch (OT)“ | 0.37.0, #10 |
| Tags und eigene Felder an Geräten, Locations und Kabeln (Verwaltung, Block am Objekt) | 0.38.0 |
| Gespeicherte Filter in Geräte- und Kabelliste (persönlich oder für alle), Filter nach Tag | 0.39.0 |
| Bulk-Edit für Geräte mit Vorschau (Status, Hersteller, Location, Notiz, Tags, eigene Felder), alles oder nichts | 0.40.0 |
| Module und Modulschächte: Modulmodelle im Katalog, Einbau erzeugt Ports, Ausbau nur ohne Kabel | 0.41.0 |
| Kontakte und Rollen an Standort, Location/Rack und WAN-Leitung (Verzeichnis, Rechte je Standort) | 0.42.0 |
| Tags und Felder auch an Standorten, WAN-Leitungen, Aufträgen; Pflichtfeld, Standardwert, Objekte je Tag | 0.43.0 |
| Berichtsvorlagen (CSV/PDF, feste Spalten) und gespeicherte Filter für Aufträge und WAN | 0.44.0 |
| Berichte per E-Mail: Zeitplan (täglich/wöchentlich/monatlich), Empfänger, „Jetzt mailen“ | 0.47.0 |
| Gespeicherte Filter für Energie, OT, Gebäude- und Sicherheitstechnik | 0.48.0 |
| PoE-Budget je Switch mit aktuellem Verbrauch aus Checkmk | 0.53.0 |
| Spalte „Checkmk live“ an der Geräteseite (Host-Status, PoE, Netzteil) | 0.54.0 |
| Geplante Last je Rack und Umgebungssensoren (Temperatur/Feuchte) je Location | 0.55.0 |
| Geräteliste: Spalte „Checkmk“ (Up/Down/nicht erreichbar) und CSV-Export aller gefilterten Treffer, auch mit Checkmk-Status | PR #28 (nach 0.55.0) |
| Wartungs- und Prüffristen: Prüfpläne an Geräten, Prüfprotokolle mit Mängeln, Seite „Prüffristen“, Wochenmail an die Standort-Administratoren | 0.56.0 |
| Wartungsverträge: Laufzeit, Kündigungstermin über Verlängerungen, abgedeckte Geräte, Prüfpläne unter Vertrag, Geräte ohne gültigen Vertrag | 0.57.0 |
| Massenänderung aus Import-Ergebnis und Soll/Ist-Abgleich | 0.52.0 |
| Request-ID je Aktion, Change-Log für Löschungen und Patchaufträge | 0.51.0 |
| Seite „Ansprechpartner“: Verantwortliche und Kontakte mit Filtern, CSV | 0.50.0 |
| Change-Log mit Vorher/Nachher (Geräte, Ports, Kabel, Standorte, Locations, WAN, Tags/Felder, Massenänderung), Änderungsverlauf an den Objekten | 0.49.0 |
| Tags und Felder in Suche, CSV-Export (Kabelliste, WAN) und NetBox-Import | 0.45.0 |
| Bulk-Edit für Kabel, Typ/Modell für Geräte, Rückgängig-Protokoll | 0.46.0 |
