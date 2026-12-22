# Tags und eigene Felder

Mit **Tags** (farbige Schlagwörter) und **eigenen Feldern** (z. B. Kostenstelle, Wartungsvertrag) ordnest du Objekte nach eigenen Merkmalen – ohne dass das Datenmodell geändert werden muss.
Beides gibt es an Geräten, Locations/Racks, Kabeln, Standorten, WAN-Leitungen und Aufträgen.

## Einrichten (Administrator)

**Verwaltung → Tags & Felder**

- **Tag anlegen:** Name (ohne Rücksicht auf Groß-/Kleinschreibung eindeutig), Farbe, Notiz. Beispiel: `Brandschutz` in Rot.
- **Eigenes Feld anlegen:** Schlüssel (`kst`), Beschriftung (`Kostenstelle`), Typ (Text, Zahl, Ja/Nein, Datum, Auswahl) und **für welche Objektarten** es gilt.
  - **Pflichtfeld:** Der Wert darf nicht geleert werden. Beim Speichern am Objekt erscheint ein `*`, solange er fehlt.
  - **Standardwert:** wird beim Bearbeiten vorbelegt.
- **Objekte mit diesem Tag:** Die Tag-Zeile zeigt, wo er überall verwendet wird – mit Sprung zum Objekt.

## Am Objekt pflegen

Auf Geräte-, Standort-, Location-, WAN- und Auftragsseite gibt es den Block **Tags und Felder** → **Bearbeiten**. Änderungen erfordern Schreibrechte am Standort des Objekts
(bei WAN-Leitungen genügt eines der beiden Enden). Jede Änderung steht mit Vorher/Nachher im [Änderungsverlauf](change-log.md).

## Finden und auswerten

- **Suche** (`Strg+K`): findet Objekte nach Tag-Name und nach Feldwerten.
- **Listenfilter:** Geräte- und Kabelliste lassen sich nach Tag filtern; der Filter lässt sich als [gespeicherter Filter](berichte-und-filter.md) sichern.
- **Berichte und CSV:** Tags (Spalte *Tags*) und Felder (`cf:kst`) sind wählbare Spalten in [Berichtsvorlagen](berichte-und-filter.md); die CSV-Exporte von Kabelliste und WAN enthalten sie ebenfalls.
- **Massenänderung:** Tags hinzufügen/entfernen und Feldwerte setzen für viele Geräte oder Kabel gleichzeitig – siehe [Massenänderung](massenaenderung.md).

## Aus NetBox übernehmen

Enthält der NetBox-Export Tags oder Felder (Spalten `tags`, `custom_fields`), legt der Import fehlende Tags an und setzt die Werte. Felder, die es in Strippenwerk nicht gibt,
werden **nicht** angelegt – der Import meldet eine Warnung. Details: [NetBox-Import](../netbox-import.md).
