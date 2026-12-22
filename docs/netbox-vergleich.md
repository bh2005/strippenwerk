# Strippenwerk und NetBox – was passt zu uns?

Stand 2026-12-22 (Strippenwerk 0.46.0). Erstellt am 2026-12-08 aus der NetBox-Feature-Doku (v4.7), seitdem fortgeschrieben. Strippenwerk bleibt ein Werkzeug für **Patchplanung und Soll/Ist der Verkabelung**, kein IPAM/DCIM-Ersatz.

## Schon vorhanden (gleichwertig oder besser)
- Standorte → Gebäude → Räume → Racks, Rack-Ansicht mit HE und Einbauseite, Rack-Kapazität
- Gerätemodelle (Katalog) mit Port-Vorlagen, Patchfelder, Dosen, Kabelarten, Gehäusekatalog (Racks und Schränke)
- Kabel mit Historie, Zeitreise, Vier-Augen-Prinzip, Soll/Ist gegen LLDP/CDP (NetBox hat das nicht)
- Patchaufträge mit Freigabe, Arbeitsanweisung, Mobilansicht (NetBox hat das nicht)
- WAN-Leitungen/Provider (≈ Circuits), SIP-Trunks, VLAN-Katalog, Webhooks, API-Zugänge, AD/LDAP, Audit-Log
- Kabelbündel (0.27.0) ≈ NetBox Cable Bundles; Port- und HE-Reservierungen ≈ Rack Reservations
- **Stacks / Virtual Chassis** ≈ Cluster (0.24.0): Mitglieder mit Rolle an einem Cluster
- **Export-Vorlagen** (0.44.0) ≈ NetBox Export Templates: Berichtsvorlagen mit Datenart, Filter, festen Spalten (auch Tags und Felder), CSV oder PDF, persönlich oder für alle; seit 0.47.0 mit zeitgesteuertem E-Mail-Versand (täglich/wöchentlich/monatlich)
- **Kontakte/Rollen** (0.42.0) ≈ NetBox Contacts: Verzeichnis mit Rollen an Standort, Location/Rack und WAN-Leitung (Geräte und Kabel noch nicht)
- **Module** (0.41.0) ≈ NetBox Module/Modulschächte: Steckmodule, Linecards, Netzteile in Schächten, Ports aus der Vorlage, Ausbau nur ohne Kabel (Schacht-Definitionen am Gerätemodell fehlen noch)
- **Journal** (0.28.0) ≈ NetBox Journal: Einträge an Geräten und Standorten, per API auch an Kabeln, Zähler in der Kabelliste
- **Stromversorgung** (0.29.0 bis 0.34.0, Bereich Energie) ≈ NetBox Power: kVA-Leistungsplanung, Einspeisung und Redundanz mit N-1-Prüfung, ausdrückliche Speiserichtung je Kabel, Warnung bei Überlast. Anders aufgebaut als in NetBox, ohne Power Panels, Feeds und Outlets: Die Kette Trafo → Verteiler → Sicherung ergibt sich aus den Kabeln.
- **NetBox-Import per Datei** (0.32.0): Geräte, Racks, Positionen, Patchfelder und Kabel aus dem NetBox-Export, siehe [netbox-import.md](netbox-import.md)
- **Geschützte Sonderbereiche** mit Schreibsperre (NetBox hat nur Rechte je Objekttyp): Energie, OT/Anlagennetz, Gebäudetechnik, Sicherheitstechnik, LAN (0.29.0 bis 0.37.0). Wer den Bereich nicht freigeschaltet hat, kann die Geräte und Kabel dort lesen, aber nicht ändern.
- **Tags und eigene Felder** (0.38.0) ≈ NetBox Tags und Custom Fields: Schlagwörter mit Farbe und Zusatzfelder (Text, Zahl, Ja/Nein, Datum, Auswahlliste) an Geräten, Locations, Kabeln, Standorten, WAN-Leitungen und Aufträgen (seit 0.43.0 mit Pflichtfeld und Standardwert), in der Verwaltung ohne Migration definierbar
- **Gespeicherte Filter** (0.39.0, ausgeweitet bis 0.48.0 auf Aufträge, WAN, Energie, OT, Gebäude und Sicherheit) ≈ NetBox Saved Filters: Geräte- und Kabelliste, persönlich oder von Administratoren für alle freigegeben, dazu Filter nach Tag
- **Bulk-Edit** (0.40.0, Kabel und Rückgängig seit 0.46.0) ≈ NetBox Bulk Edit: Geräte in der Liste ankreuzen und gesammelt ändern (Status, Hersteller, Location, Notiz, Tags, eigene Felder), mit Vorschau je Gerät, alles oder nichts; Sammel-Assistenten für Kabel gibt es zusätzlich
- Telefon am Arbeitsplatz und PoE an Ports (0.35.0)
- Kabelliste je Standort und Geräteliste mit CSV-Export, Checkmk-Status (Up/Down) in der Geräteliste

## Passt gut zu Strippenwerk (Kandidaten, noch offen)
| Funktion in NetBox | Nutzen bei uns | Aufwand |
|---|---|---|
| **Halbe HE** (Position 2.5) | Einbauten mit ½ HE | klein |
| **Request-UUID** zu Change-Log-Einträgen | Mehrere Änderungen einer Aktion zusammenfassen; Löschungen und Aufträge im Change-Log | klein |

## Eher nicht
IPAM (Prefixes/IPs/VRF), Virtualisierung, Config-Contexts/Jinja-Templates, Data Sources (Git/S3), Cooling-Modell, Mandanten (Tenancy), Plugin-System, GraphQL – gehört zu Checkmk bzw. NetBox selbst, nicht zu Patchplanung.

## Empfehlung Reihenfolge
Journal, Stromversorgung, Tags und Custom Fields, gespeicherte Filter sowie Bulk-Edit sind erledigt. Weiter mit:
1. Request-ID und Change-Log für Löschungen/Aufträge

Weitere offene Punkte stehen in [../Ideen.md](../Ideen.md).
