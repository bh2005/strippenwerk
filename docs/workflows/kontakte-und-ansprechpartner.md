# Kontakte und Ansprechpartner

Wer ist für einen Standort, einen Serverraum oder eine WAN-Leitung zuständig? Strippenwerk führt dafür ein **Kontaktverzeichnis** und eine **Übersichtsseite**.

## Kontakte pflegen

- **Verzeichnis:** Verwaltung → **Kontakte** (Name, Firma, E-Mail, Telefon, Mobil, Notiz). Ein Kontakt wird einmal angelegt und kann an beliebig vielen Objekten hängen.
  Inaktive Kontakte bleiben erhalten, erscheinen aber nirgends mehr; löschen darf nur, wer Stammdaten pflegen darf.
- **An ein Objekt hängen:** auf der Standort-, Location/Rack- und WAN-Seite im Block **Kontakte** → Kontakt wählen, **Rolle** eintragen
  (frei, z. B. `Ansprechpartner vor Ort`, `Störungsmeldung`, `Vertrag`; bisher verwendete Rollen werden vorgeschlagen). Dasselbe Paar Kontakt + Rolle gibt es je Objekt nur einmal.
- Rechte: Lesen darf, wer das Objekt sehen darf; verknüpfen und lösen, wer dort schreiben darf.

## Überblick: Seite „Ansprechpartner“

Menü **Infrastruktur → Ansprechpartner**. Eine Tabelle aller Zuständigen, so weit man das Objekt lesen darf:

| Spalte | Inhalt |
|---|---|
| Standort, Objekt | z. B. `LOC026` · *Raum* Serverraum 1 |
| Rolle | Rolle am Objekt; für Benutzer „Standort-Administrator“ oder „Planer“ |
| Name, Firma | ● markiert Benutzer mit Standort-Rolle (kommen aus der Benutzerverwaltung) |
| E-Mail, Telefon, Mobil | anklickbar (`mailto:`, `tel:`) |

**Filter** (kombinierbar): Freitext (alle Wörter müssen passen, auch Objektname und Notiz), Standort, Rolle, Objektart (Standort, Raum/Rack, WAN-Leitung)
und Herkunft (*Benutzer* oder *Kontaktverzeichnis*). **CSV exportieren** speichert die gefilterte Liste.

Beispiel: Wer ist für die Leitung zu `LOC026` erreichbar? Objektart *WAN-Leitung* wählen und `LOC026` suchen.

Änderungen an Kontakten stehen im Audit-Log; Löschungen mit den zuletzt gespeicherten Werten.
