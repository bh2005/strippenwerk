# Änderungsverlauf und Audit-Log

Strippenwerk hält fest, **wer wann was geändert** hat – bei Feldern mit **altem und neuem Wert**.

## Änderungsverlauf am Objekt

Auf Geräte-, Standort-, Location- und WAN-Seite gibt es den aufklappbaren Block **Änderungsverlauf** (**Anzeigen**). Beispiel:

```
22.12.2026 14:05 · anna
  Status        aktiv  →  geplant
  Notiz         alt    →  Welle 2 geändert
22.12.2026 12:40 · bernd · Massenänderung · 3f2a9c1b04de
  Hersteller    –      →  HPE
```

Rot durchgestrichen ist der alte, grün der neue Wert; „–“ steht für leer. Sichtbar ist der Verlauf für alle, die das Objekt lesen dürfen.

Aufgezeichnet werden Änderungen an Geräten, Ports, Kabeln, Standorten, Locations, WAN-Leitungen, **Tags und Feldern**, Patchaufträgen (Felder und Statuswechsel) sowie **Massenänderungen**.
Ältere Änderungen (vor 0.49.0) haben nur die Kurzzeile im Audit-Log.

## Audit-Log (Administratoren)

**Verwaltung → Audit-Log** zeigt alle Aktionen mit Suche und Filtern (Benutzer, Aktion/Bereich, Objektart, Zeitraum). Die Feldänderungen stehen unter dem Eintrag.

- **Aktion-ID:** Jeder API-Aufruf bekommt eine ID (auch als Antwort-Header `X-Request-ID`). Alle Einträge einer Aktion – z. B. eine Massenänderung über 40 Geräte – tragen dieselbe ID.
  Ein Klick auf die ID setzt sie als Suche und zeigt die zusammengehörigen Einträge. Per API: `GET /api/audit?request_id=3f2a9c1b04de`.
- **Löschungen:** Standorte, Locations, Geräte (mit der Zahl der mitgelöschten Ports und Kabel), Ports, WAN-Leitungen, Kontakte, Tags, Felder und Aufträge halten die **zuletzt gespeicherten Werte** fest
  (Filter *Aktion* `device.delete` usw.). So lässt sich nachvollziehen, was ein gelöschtes Gerät war.
- Entfernte Kabel stehen in der [Verbindungs-Historie](verbindungs-historie.md).

Das Audit-Log wird nie umgeschrieben; wer Konten oder Zugänge umbenennt, ändert die alten Einträge nicht.
