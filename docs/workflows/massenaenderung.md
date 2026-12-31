# Massenänderung

Viele Geräte oder Kabel auf einmal ändern – mit **Vorschau**, **alles oder nichts** und **Rückgängig**.

## Auswählen

- **Geräteliste / Kabelliste:** Zeilen ankreuzen (oder „alle Treffer“, bis 500) → **Massenänderung …**.
- **Nach einem Import:** Im gespeicherten Ergebnis (CSV, JSON, NetBox, Checkmk) erscheint **Massenänderung für n Geräte …**. Wählbar: *nur neu angelegte*,
  *neu angelegte und geänderte* oder *alle Geräte der Datei*. Trockenläufe und zurückgerollte Importe haben keine Geräte, dort fehlt der Knopf.
- **Soll/Ist-Abgleich:** Geräte in der Liste ankreuzen (oder *Alle Geräte der Liste auswählen*) → **Massenänderung …**, z. B. um alle auffälligen Geräte mit einem Tag zu versehen.

## Was sich ändern lässt

| Objekt | Felder |
|---|---|
| Geräte | Status, Typ, Hersteller, Modell, Location, Notiz, Tags, eigene Felder |
| Kabel | Kabelart, Farbe, Notiz (ersetzen oder anhängen), vorläufig, Tags, eigene Felder |

Nur ausgefüllte Felder werden geändert. Beispiel: 12 neu importierte Geräte → Status *geplant*, Location `Serverraum 1`, Tag `Import Dezember`.

## Ablauf

1. **Vorschau:** zeigt je Objekt, was sich ändern würde, und welche Objekte nicht geändert werden können (z. B. fehlende Rechte, Schreibsperre eines Sonderbereichs,
   Rack-Platz belegt). Es wird nichts geschrieben.
2. **Anwenden:** Entsteht auch nur ein Fehler, wird **nichts** gespeichert. Sonst gilt die Änderung für alle.
3. **Rückgängig machen:** direkt im Erfolgsdialog oder später über **Letzte Massenänderungen** (Geräteliste). Rückgängig gilt 14 Tage und nur, wenn ein Objekt seither
   nicht erneut geändert wurde – sonst bleibt es unverändert und die Rücknahme bricht ab (auch hier: alles oder nichts).

Jedes Objekt bekommt einen Eintrag im [Änderungsverlauf](change-log.md); alle Einträge der Massenänderung tragen dieselbe **Aktion-ID**.

## Ports und Locations

- **Ports:** auf der Geräteseite Ports ankreuzen → **Massenänderung …** (Medium, Geschwindigkeit, PoE, Beschreibung).
- **Locations:** auf der Standortseite ankreuzen → **Massenänderung …** (Notiz, Tags, eigene Felder).

Vorschau, „alles oder nichts“ und Rückgängig gelten wie bei Geräten und Kabeln.
