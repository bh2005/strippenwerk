# Wartungsverträge

Welche Firma wartet die Brandmeldeanlage, bis wann läuft der Vertrag, und bis wann muss gekündigt werden, wenn er nicht verlängert werden soll?

## Vertrag anlegen

**Betrieb → Wartungsverträge → + Vertrag**:

| Feld | Bedeutung |
|---|---|
| Bezeichnung, Vertragsnummer | z. B. *Wartung Brandmeldeanlage*, *BS-2024-0815* |
| Standort | Standort des Vertrags oder *standortübergreifend* (Rahmenvertrag; sehen und pflegen nur globale Benutzer) |
| Firma | Kontakt aus dem Kontaktverzeichnis (mit Telefon und E-Mail) oder freier Text |
| Beginn, Ende der Laufzeit | leeres Ende = unbefristet |
| Verlängerung (Monate) | automatische Verlängerung um so viele Monate, wenn nicht gekündigt wird; 0 = keine |
| Kündigungsfrist (Monate) | Frist vor dem Laufzeitende |
| Erinnern (Tage vorher) | ab wann der Termin als Handlungsbedarf gilt (Standard 90 Tage) |
| Reaktionszeit, Leistungsumfang | z. B. *4 h, 24/7*, *Inspektion vierteljährlich, Störungsdienst* |
| Kosten pro Jahr | sehen nur Administratoren |
| Ablage des Vertrags | Pfad, DMS-Nummer oder Link (ein Link ist anklickbar) |

## Kündigungstermin und Verlängerung

Beispiel: Laufzeit bis 31.12.2025, Verlängerung um 12 Monate, Kündigungsfrist 3 Monate.

- Kündigungstermin der ersten Laufzeit: **30.09.2025**.
- Ist er verstrichen, hat sich der Vertrag bis 31.12.2026 verlängert; der nächste Termin ist der **30.09.2026** usw.
- Die Liste zeigt immer den nächsten Termin, *Kündigung bis* oder bei Verträgen ohne Verlängerung das *Vertragsende*.

## Status

| Status | Bedeutung |
|---|---|
| abgelaufen | Laufzeit ohne Verlängerung ist vorbei; bleibt sichtbar, bis der Vertrag verlängert oder abgeschaltet wird |
| Kündigungstermin naht | der nächste Kündigungstermin liegt innerhalb der Erinnerungsfrist |
| läuft aus | Vertrag ohne Verlängerung endet innerhalb der Erinnerungsfrist |
| läuft | nichts zu tun (auch unbefristet) |
| beginnt erst | Beginn liegt in der Zukunft |
| abgeschaltet | Vertrag inaktiv, keine Erinnerung |

## Geräte zuordnen

- In der Liste den Vertrag anklicken → **Abgedeckte Geräte** → Gerät suchen → **Zuordnen**. Bei Verträgen eines Standorts nur Geräte dieses Standorts.
- Oder auf der Geräteseite im Block **Wartung und Prüfung** → *Einem Vertrag zuordnen …*. Dort stehen auch die Verträge des Geräts mit Status und Laufzeitende.
- Ein Prüfplan kann **unter einem Vertrag laufen** (Feld *Läuft unter Vertrag* im Prüfplan). Wählbar sind die Verträge des Geräts; hat das Gerät genau einen,
  ist er beim neuen Plan schon eingetragen. Wird das Gerät aus dem Vertrag genommen, verliert der Prüfplan den Verweis.

**Geräte ohne gültigen Vertrag** (unten auf der Seite): Geräte, die in einem Vertrag stehen, aber in keinem, der gerade läuft – etwa weil der einzige
Vertrag abgelaufen ist. Ausgemusterte Geräte zählen nicht.

## Erinnerung

Verträge mit Handlungsbedarf (abgelaufen, Kündigungstermin naht, läuft aus) stehen in der montäglichen Mail der [Prüffristen](pruefristen.md),
je Empfänger nur die eigenen Standorte; standortübergreifende Verträge nur bei globalen Administratoren.

## Rechte

| Wer | darf |
|---|---|
| alle, die den Standort sehen | Verträge, Termine und abgedeckte Geräte lesen (ohne Kosten) |
| Administratoren des Standorts | Verträge anlegen, ändern, löschen; Geräte zuordnen; Kosten sehen |
| globale Administratoren | zusätzlich standortübergreifende Verträge |

Geräte eines Sonderbereichs (Energie, OT, Gebäude-, Sicherheitstechnik, LAN) lassen sich nur mit der Freigabe für den Bereich zuordnen oder herausnehmen.
Alle Änderungen stehen im Audit-Log.

Das Vertrags-PDF und weitere Unterlagen lassen sich in der aufgeklappten Zeile unter **Bilder und Dokumente** direkt am Vertrag ablegen ([Dateiablage](dateiablage.md)).

## Später

Türen und Meldergruppen als abgedeckte Objekte.
