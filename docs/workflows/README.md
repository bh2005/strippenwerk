# Workflows

Beschreibungen der wichtigsten Abläufe in Strippenwerk, jeweils mit Beispielen. Die Beispiele verwenden frei erfundene Namen
(`sw-a1`, `ap-lager-01`, `LOC026`, `example.test`).

| Dokument | Worum es geht |
|---|---|
| [Soll/Ist-Abgleich](soll-ist-abgleich.md) | Verbindungen und Geräte aus LLDP/CDP übernehmen, vorläufige Kabel vervollständigen, Hosts in Checkmk anlegen |
| [Checkmk-Anbindung](checkmk-anbindung.md) | Automation-User und Rolle in Checkmk einrichten, Strippenwerk verbinden, Fehlerbilder |
| [Autorouting](autorouting.md) | Fehlende Patchungen von einem Quell- zu einem Zielport automatisch planen, neue Geräte dabei als „geplant“ anlegen |
| [Strecken-Editor](strecken-editor.md) | Die ganze Strecke ansehen und bearbeiten: Kabel, Zwischenstationen einfügen und entfernen, LLDP/CDP-Abgleich der Enden |
| [Neue Benutzer und Freischaltung](neue-benutzer.md) | Neue Konten haben zunächst keine Rechte und sehen einen Hinweis; Administratoren schalten frei |
| [Sicherung auf externe Ziele](sicherung-extern.md) | Sicherungen zusätzlich auf NAS (NFS/SMB), S3 oder WebDAV ablegen, optional verschlüsselt; Wiederherstellung von dort |
| [Verbindungs-Historie](verbindungs-historie.md) | Frühere Verbindungen eines Ports oder Geräts in der Seitenleiste |
| [Releases](releases.md) | Änderungen je Version in der Verwaltung, Changelog pflegen |
| [Tags und eigene Felder](tags-und-felder.md) | Objekte nach eigenen Merkmalen ordnen, Pflichtfelder, Suche, Berichte, NetBox-Import |
| [Kontakte und Ansprechpartner](kontakte-und-ansprechpartner.md) | Verzeichnis mit Rollen an Standort, Raum/Rack und WAN; Übersichtsseite mit Filtern |
| [Gespeicherte Filter und Berichte](berichte-und-filter.md) | Filter speichern, Berichtsvorlagen als CSV/PDF, Versand per E-Mail nach Zeitplan |
| [Massenänderung](massenaenderung.md) | Viele Geräte/Kabel mit Vorschau ändern, aus Liste, Import oder Soll/Ist; Rückgängig |
| [Änderungsverlauf und Audit-Log](change-log.md) | Vorher/Nachher je Feld, Aktion-ID, Löschungen nachvollziehen |
| [Module am Gerät](module.md) | SFP und Linecards mit Schacht und Seriennummer führen |
| [PoE-Budget je Switch](poe-budget.md) | Verbraucher gegen das Netzteil rechnen, aktueller Verbrauch aus Checkmk, Überblick auf der Kapazitätsseite |
| [Strom und Umgebung je Rack](rack-strom-umgebung.md) | Geplante Last gegen Kapazität, Temperatur und Feuchte aus den env-Hosts |
| [Wartungs- und Prüffristen](pruefristen.md) | Prüfpläne mit Intervall an Geräten, Prüfprotokolle mit Mängeln, Übersicht fällig/überfällig, Wochenmail |
| [Wartungsverträge](wartungsvertraege.md) | Verträge mit Laufzeit, Kündigungsfrist und Verlängerung, abgedeckte Geräte, Prüfpläne unter einem Vertrag |
| [Dateiablage](dateiablage.md) | Bilder (Montageort, Typenschild, Rackfront) und Dokumente an Geräten, Standorten, Räumen, Kabeln und Verträgen; Kamera am Handy; Sicherung |

Weitere Dokumente: [Konzept](../konzept.md), [Import aus Checkmk](../checkmk-import.md), [Anbindung an OpenPlan](../openplan.md).

## Grundsätze, die in allen Workflows gelten

- **Nichts passiert ohne Rückfrage.** Jede Übernahme zeigt vorher, was angelegt wird.
- **Vorläufig statt falsch.** Was aus dem Ist (LLDP/CDP) übernommen wird, ist als *vorläufig* markiert, bis jemand die Strecke vollständig dokumentiert hat.
- **Strippenwerk aktiviert nie in Checkmk.** Hosts werden als ausstehende Änderung angelegt, die Aktivierung bleibt bei den Checkmk-Administratoren.
- **Detailansichten kommen als Seitenleiste von rechts** (Esc oder Klick daneben schließt). Das gilt für die Historie, WAN-Details und den Übernehmen-Dialog.
