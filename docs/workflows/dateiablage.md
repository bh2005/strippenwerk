# Dateiablage: Bilder und Dokumente an Objekten

Wo genau hängt der Access Point, wie sieht die Rackfront aus, wo liegt das Datenblatt, wo der unterschriebene Wartungsvertrag?

## Wo es Anhänge gibt

| Objekt | Block |
|---|---|
| Gerät | Geräteseite → **Bilder und Dokumente** |
| Standort, Raum/Rack (Location) | im Bearbeiten-Dialog |
| Kabel | Kabelliste → Journal des Kabels |
| Wartungsvertrag | Wartungsverträge → Vertrag aufklappen |

## Hochladen

- **+ Dateien** (mehrere auf einmal) oder Dateien auf den Block ziehen.
- **Foto aufnehmen**: öffnet am Handy direkt die Kamera, z. B. für den Montageort eines Access Points oder das Typenschild.
- Erlaubt sind Bilder (JPEG, PNG, WebP) und Dokumente (PDF, TXT, CSV, DOCX, XLSX, PPTX, ODT, ODS), je Datei bis 20 MB
  (einstellbar mit `OPP_MAX_UPLOAD_MB`). Der Typ wird am Inhalt erkannt: eine umbenannte HTML-Datei wird auch als `.jpg` abgelehnt.
  SVG und HTML sind nicht erlaubt, weil sie Skripte enthalten können.
- Wird eine von mehreren Dateien abgelehnt, wird keine gespeichert.

## Bilder

Strippenwerk dreht Bilder nach der Lage aus der Kamera, verkleinert sie auf höchstens 4096 Pixel an der langen Kante und speichert sie
**ohne Metadaten**. Handyfotos enthalten sonst unter anderem die GPS-Position. Dazu entsteht eine Vorschau für die Kachelansicht.

Ein Klick öffnet die Großansicht mit Blättern (‹ ›), Herunterladen und einer **Beschreibung** (z. B. *Decke Flur über Tür 1.07*).
PDFs öffnen im Browser, andere Dokumente werden heruntergeladen.

## Rechte

| Wer | darf |
|---|---|
| alle, die das Objekt sehen | Dateien ansehen und herunterladen |
| Administratoren, Planer, Freigeber, Techniker des Standorts | hochladen, Beschreibungen ändern, eigene Dateien löschen |
| Administratoren des Standorts | alle Dateien löschen |
| Wartungsverträge | hochladen und löschen nur, wer den Vertrag pflegen darf |

Bei Geräten und Kabeln eines Sonderbereichs (Energie, OT, Gebäude-, Sicherheitstechnik, LAN) ist für Änderungen zusätzlich die Freigabe für
den Bereich nötig. Hochladen, Beschreibung ändern und Löschen stehen im Audit-Log.

## Speicherort und Sicherung

- Die Dateien liegen im Datenvolume unter `/data/files` mit zufälligen Namen; Name, Typ, Größe und Prüfsumme stehen in der Datenbank.
- Wird ein Objekt gelöscht, verschwinden seine Einträge sofort, die Dateien entfernt der stündliche Hintergrundlauf.
- **Sicherungen** enthalten die Dateiablage (Verwaltung → Sicherung zeigt die Zahl der Dateien). Beim Wiederherstellen ersetzt sie die
  vorhandenen Dateien. Sicherungen von vor 0.58.0 enthalten keine Dateien; dann bleiben die vorhandenen liegen, und nicht mehr verknüpfte werden
  aufgeräumt.
- Viele Fotos machen die Sicherung groß. Für externe Ziele (NAS, S3, WebDAV) den Platz im Blick behalten.
