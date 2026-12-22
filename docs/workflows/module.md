# Module am Gerät

Steckmodule wie **SFP/SFP+**, **Linecards** oder Erweiterungskarten dokumentierst du am Gerät – mit Schacht, Modell und Seriennummer – statt sie als eigene Geräte zu führen.

## Modellkatalog

**Katalog → Reiter „Module“**: Hersteller, Modell, Art und die **Port-Vorlage** des Moduls – Gruppen gleichartiger Ports mit einem Muster, in dem `{bay}` für den Schacht und
`{n}` für den Zähler steht. Beispiel: Linecard mit 48 Ports, Muster `{bay}/{n}`, Medium RJ45; ein SFP+ mit einem Port: Muster `{bay}`.
Ein Modell, das schon in Geräten steckt, lässt sich nicht löschen, nur auf inaktiv setzen.

## Am Gerät einsetzen

Im Gerätedetail im Block **Module**:

1. Schacht eintragen (z. B. `1/1/1` oder `Slot 2`), Modell aus dem Katalog wählen, optional Seriennummer und Notiz.
2. **Einbauen:** Die Ports entstehen aus der Vorlage (`1/1/1/1` … je nach Muster), tragen den Schacht und sind sofort verkabelbar. Pro Schacht gibt es nur ein Modul; heißt ein Port
   schon so, bittet Strippenwerk um einen anderen Schacht.
3. **Ausbauen:** nur, wenn an den Ports des Moduls **keine Kabel** mehr stecken – erst trennen (oder per Patchauftrag zurückbauen).

Einbau und Ausbau stehen im Audit-Log (`module.install`, `module.remove`).

Stacks (mehrere Switches als ein logisches Gerät) werden über **Cluster** abgebildet; Beispiel: `sw-a1` und `sw-a2` als Stack `sw-a-stack`.
