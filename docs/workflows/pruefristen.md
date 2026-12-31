# Wartungs- und Prüffristen

Wann muss die Brandmeldeanlage wieder geprüft werden, wann ist die USV-Wartung fällig, und welche Prüfung hatte Mängel?

## Prüfplan anlegen

1. Geräteseite → Block **Wartung und Prüfung** → **+ Prüfplan**.
2. Angaben:
   - **Bezeichnung**, z. B. *Jährliche Prüfung BMA*
   - **Art**: Prüfung, Wartung oder Sachverständigenprüfung
   - **Intervall (Monate)**, z. B. 3 für die vierteljährliche Inspektion, 12 für die Jahresprüfung, 48 für die Prüfung ortsfester Anlagen
   - **Grundlage / Norm** (z. B. *DIN 14675*, *DIN VDE 0833-2*, *DGUV Vorschrift 3*, *Herstellervorgabe*) und **Firma / Prüfer**
   - **Erster Termin**: gilt, solange das Gerät noch nie geprüft wurde. Ohne ersten Termin ist der Plan sofort *noch nie geprüft*.
   - **Erinnern (Tage vorher)**: ab wann der Plan als *bald fällig* gilt (Standard 30 Tage)
3. Ein Gerät kann mehrere Pläne haben, z. B. die vierteljährliche Inspektion und die Jahresprüfung der Brandmeldezentrale.
4. **Läuft unter Vertrag**: steht das Gerät in einem [Wartungsvertrag](wartungsvertraege.md), lässt sich der Plan ihm zuordnen.

Prüfpläne gibt es an jedem Gerät, auch an USV, Klimaanlage, Unterverteilung oder Server.

## Prüfung eintragen

**Prüfung eintragen** am Plan: Datum, Prüfer/Firma, Ergebnis (*ohne Mängel*, *mit Mängeln*, *nicht bestanden*) und Notiz. Bei Mängeln oder
nicht bestandener Prüfung ist die Beschreibung der Mängel Pflicht. Die nächste Fälligkeit ist das Datum der letzten Prüfung plus Intervall
(31.01. + 1 Monat = 28./29.02.).

**Protokolle** zeigt alle Prüfungen eines Plans. Ein falsch eingetragenes Protokoll löscht, wer es eingetragen hat, oder wer Pläne pflegen darf.

## Mängel verfolgen

Bei *mit Mängeln* oder *nicht bestanden* wird **jede Zeile** der Beschreibung ein eigener Mangel. **Frist zur Behebung** und **Verantwortlich**
lassen sich gleich mitgeben und später je Mangel ändern.

- **Als behoben eintragen:** Datum (nicht vor der Prüfung, nicht in der Zukunft), wer, Notiz. **Wieder öffnen** nimmt das zurück.
- **Mängel offen** steht am Plan, bis alle Mängel behoben sind. Eine spätere Prüfung ohne Mängel schließt nichts von selbst.
- **Betrieb → Prüffristen → Mängel** zeigt alle Mängel (offen, überfällig, behoben) mit Filtern und CSV-Export.
- Wird ein Protokoll gelöscht, verschwinden seine Mängel mit.

## Status

| Status | Bedeutung |
|---|---|
| überfällig | Fälligkeit liegt vor heute |
| noch nie geprüft | keine Prüfung und kein erster Termin |
| bald fällig | fällig innerhalb der Erinnerungsfrist |
| in Ordnung | später fällig |
| abgeschaltet | Plan ist inaktiv (z. B. Gerät vorübergehend außer Betrieb), keine Erinnerung |

## Übersicht „Prüffristen“

**Betrieb → Prüffristen** zeigt alle Pläne an Geräten, die man sieht: überfällige zuerst, dann nach Termin. Reiter *Handlungsbedarf*
(überfällig, bald fällig, nie geprüft), einzelne Status oder alle; Filter nach Standort, Art und Freitext (Gerät, Bezeichnung, Norm, Firma).
**CSV exportieren** liefert die angezeigte Liste, z. B. für die Beauftragung der Wartungsfirma.

## Erinnerung per E-Mail

Montags geht eine Übersicht der Prüfungen mit Handlungsbedarf und aller offenen Mängel an

- die globalen Administratoren (alle Standorte) und
- die Bereichs-Administratoren der Standorte, jeweils nur mit ihren Standorten.

Abbestellen lässt sie sich im Profil unter *Wöchentlich fällige Wartungen und Prüfungen*. Gibt es nichts zu tun, kommt keine Mail.
Voraussetzung ist der eingerichtete E-Mail-Versand (Verwaltung → E-Mail).

## Rechte

| Wer | darf |
|---|---|
| alle, die den Standort sehen | Pläne, Fälligkeiten und Protokolle lesen |
| Administratoren und Planer des Standorts | Pläne anlegen, ändern, löschen; Prüfungen eintragen |
| Freigeber und Techniker des Standorts | Prüfungen eintragen, Mängel bearbeiten |

Bei Geräten eines Sonderbereichs (Energie, OT, Gebäude-, Sicherheitstechnik, LAN) ist für jede Änderung zusätzlich die Freigabe für diesen
Bereich nötig. Ein Planer ohne Freigabe *Sicherheitstechnik* sieht also die Prüfpläne der Brandmeldezentrale, kann sie aber nicht ändern.

Wird ein Gerät gelöscht, verschwinden seine Prüfpläne und Protokolle mit. Anlegen, Ändern, Löschen und jede eingetragene Prüfung stehen im Audit-Log.

## Später

Prüfpläne an Türen und Zutrittspunkten sowie an Meldergruppen kommen mit diesen Objekten dazu.

## Wartung als Downtime in Checkmk

**Downtime in Checkmk** am Prüfplan: Beginn, Dauer (0,25 bis 168 Stunden), Kommentar. Vorgewählt ist das Gerät; läuft der Plan unter einem Vertrag,
lassen sich dessen weitere Geräte dazunehmen. Die Downtime wirkt sofort, eine Aktivierung ist nicht nötig. Ändern oder löschen lässt sie sich in Checkmk.
Voraussetzung: [Checkmk-Anbindung](checkmk-anbindung.md), Hostname wie in Checkmk, Administrator oder Planer des Standorts.
