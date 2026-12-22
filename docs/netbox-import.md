# NetBox-Import (Datei-Upload)

Import → Reiter **NetBox**. Es werden Dateien aus NetBox hochgeladen; eine Live-Anbindung per API gibt es bisher nicht (vorgesehen). Dieselbe Funktion steht als
`POST /api/import/netbox` (multipart, Feld `files`) zur Verfügung.

## Welche Dateien

Den Export in NetBox mit **Export → All data (CSV)** je Objektart ziehen (oder die JSON-Antwort der REST-API speichern). Die Art jeder Datei wird an den Spalten erkannt;
alle Dateien können in einem Durchgang hochgeladen werden.

| Datei | Erkennung | Wird zu |
|---|---|---|
| Geräte (Pflicht) | `name`, `device_type`, `role`, `site` … | Geräte mit Standort/Raum/Rack, Typ, Hersteller, Modell, Seriennummer, IP, Status |
| Racks | `name`, `site`, `u_height` | Rack-Locations mit HE-Zahl |
| Gerätetypen | `manufacturer`, `model`, `u_height` | Höhe in HE und Einbautiefe der Geräte (ohne diese Datei: 1 HE) |
| Interfaces | `device`, `name`, `type` | Ports mit Medium (RJ45, SFP, SFP+, SFP28, QSFP, LWL) und Geschwindigkeit; virtuelle Interfaces (virtual, lag, bridge) entfallen |
| Front-Ports / Rear-Ports | `rear_port` bzw. `positions` | Patchfeld-Ports; bei 1:1-Zuordnung Vorderseite `N` + Rückseite `N-back`, verknüpft |
| Kabel | `side_a_device`, `side_a_name`, `side_b_device`, `side_b_name` | Kabel mit Kabelart, Label, Farbe, Länge (in Meter umgerechnet); Status „planned“ → vorläufig |

## Abbildung

- **Gerätetyp:** aus Rolle und Modell per Stichwort (switch, router, firewall, patch panel, pdu, ups, plc, transformer …), sonst `other`. Eigene Zuordnung im Feld
  „Zuordnungen“: `{"Zeitgeber": "timeserver"}` (Rolle oder Modell, Groß-/Kleinschreibung egal).
- **Standort:** der NetBox-Standortname wird als Standort-Code verwendet. Gibt es schon einen Standort mit diesem Code oder Namen, wird er genommen; abweichende Namen
  mit `{"Werk Nord": "LOC001"}` zuordnen. Pfad: Standort / Location / Rack (nur Rack: Standard-Location „Allgemein“).
- **Einbauposition:** `position` und `face` (rear → Rückseite, sonst durchgehend bzw. Vorderseite, wenn der Gerätetyp nicht „full depth“ ist). Passt ein Gerät nicht
  in das Rack, wird es ohne Position übernommen und im Ergebnis gemeldet.
- **Status:** active → aktiv; planned/staged/inventory → geplant; offline/decommissioning → außer Betrieb.

## Ablauf und Regeln

- **Trockenlauf** zeigt alles, speichert nichts. **Atomar** (Standard): bei einem Fehler – auch bei einem Kabel – wird nichts gespeichert.
- **Idempotent:** Geräte werden über den Namen zugeordnet; ein zweiter Lauf legt nichts doppelt an. Vorhandene Kabel werden nie überschrieben; ist ein Port schon anders
  belegt, wird das Kabel als Fehler gemeldet. Die Kabel erscheinen mit Verbindungs-Historie.
- **Rechte:** wie jeder Import (Administrator oder API-Zugang mit Schreibrecht). Energie- und OT-Geräte setzen die jeweilige Freigabe voraus.
- **Tags und eigene Felder (seit 0.45.0):** Bei Geräten und Kabeln werden die Spalte `tags` (kommagetrennt) und Spalten `cf_<name>` (in der JSON-API: `tags` und `custom_fields`) übernommen. Fehlende Tags legt der Import an; ein eigenes Feld wird nur befüllt, wenn es das Feld mit diesem technischen Namen bei Strippenwerk schon gibt (Verwaltung → Tags und Felder), sonst erscheint ein Hinweis. Vorhandene Tags bleiben, Feldwerte werden überschrieben; der Trockenlauf zeigt die Zahlen.
- **Nicht übernommen:** IPAM, Virtualisierung, Mandanten, Module, Konsolen- und Stromports, Kabel mit mehreren Terminierungen je Seite.
