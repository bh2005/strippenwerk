# Gespeicherte Filter und Berichte

## Gespeicherte Filter

In Geräte-, Kabel-, Auftrags-, WAN-, Energie-, OT-, Gebäude- und Sicherheitsansicht: Filter einstellen → **Aktuellen Filter speichern** → Namen vergeben.
Später im Auswahlfeld **Gespeicherte Filter …** wählen und der Filter ist wieder gesetzt.

- **Persönlich** oder – für Administratoren – **für alle** freigegeben (★).
- Gleicher Name beim selben Benutzer überschreibt den vorhandenen Filter.
- Bei Energie, OT, Gebäude und Sicherheit gehören Reiter, Suche, Standort und Typ zum Filter.

## Berichtsvorlagen

Menü **Betrieb → Berichte**. Eine Vorlage speichert **Datenart** (Geräte, Kabel, Aufträge, WAN), **Filter**, **Spalten in fester Reihenfolge** und das **Format** (CSV oder PDF).

1. **+ Berichtsvorlage**, Name, Datenart wählen.
2. Optional **Filter aus gespeichertem Filter übernehmen**.
3. Spalten ankreuzen; die Reihenfolge der Auswahl ist die Spaltenreihenfolge. Tags und eigene Felder sind wählbar (`Tags`, `cf:kst`).
4. **Testlauf** erzeugt die Datei sofort, ohne zu speichern. **Speichern** legt die Vorlage ab.

Ein Klick auf **CSV** bzw. **PDF** erzeugt die Datei – **mit den Rechten des Aufrufenden**. Eine freigegebene Vorlage zeigt jedem also nur, was er sehen darf. CSV hat Semikolon und BOM
(öffnet in Excel richtig; Zellen mit Formel-Zeichen am Anfang werden entschärft); das PDF ist A4 quer mit Seitenzahlen.

## Versand per E-Mail nach Zeitplan

Im Dialog der Vorlage, Block **Versand per E-Mail**:

- **Zeitplan:** täglich, wöchentlich (Wochentag) oder monatlich (Tag 1–28), jeweils mit Uhrzeit (Serverzeit).
- **Empfänger:** bis zu 20 Adressen, eine pro Zeile; es gilt die Domain-Freigabe aus Verwaltung → E-Mail.
- Voraussetzung: der E-Mail-Versand ist dort eingerichtet.

Der Bericht entsteht mit den Rechten des **Eigentümers** der Vorlage; ist dessen Konto gesperrt, wird nicht gesendet (der Grund steht im Status). In der Liste stehen Zeitplan,
**nächster Versand** und der **letzte Status**. **Jetzt mailen** versendet sofort an die gespeicherten Empfänger.

Gut zu wissen:

- Ein neu gesetzter Zeitplan holt **keinen** verpassten Termin nach.
- Jeder Termin wird höchstens einmal versucht; bei einem Fehler steht dieser im Status (kein ständiges Wiederholen). *Jetzt mailen* wiederholt manuell.
- Anhänge sind auf 10 MB begrenzt – bei großen Berichten Filter einengen.
- Der Hintergrunddienst lässt sich mit `OPP_REPORT_BACKGROUND=0` abschalten.
