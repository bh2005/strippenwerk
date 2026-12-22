# PoE-Budget je Switch

Reicht das Netzteil des Switches für alle angeschlossenen Access Points, Telefone und Kameras? Strippenwerk rechnet das aus der dokumentierten Verkabelung nach
und zeigt dazu den **aktuellen Verbrauch aus Checkmk**.

## Einrichten

1. **Am Switch:** Gerätedetail → Feld **PoE-Budget (W)** (z. B. `740`). Bleibt es leer, übernimmt Strippenwerk das Budget aus Checkmk.
2. **Am Verbraucher** (AP, Telefon, Kamera, DECT-Basis …): Feld **PoE-Aufnahme (W)** (z. B. `25,5` für einen AP). Typische Werte stehen im Datenblatt.
3. **Ports:** Die **PoE-Klasse** (af, at, bt) steht am Port; sie fließt in den Worst-Case ein.
4. **Checkmk:** Die Anbindung unter Verwaltung → Checkmk muss eingerichtet sein; der Hostname des Switches ist derselbe wie in Checkmk. Strippenwerk liest die Services
   `POE1 consumption`, `POE2 consumption` … (Ausgabe `POE usage (9W/740W)`).

## Checkmk live (Spalte rechts)

Neben den Stammdaten zeigt die Geräteseite die Spalte **Checkmk live**: den aktuellen **Host-Status** (UP, DOWN, UNREACHABLE mit Ausgabe und letzter Prüfung), den **PoE-Verbrauch** und die **Netzteil-/Strom-Services** des Hosts (Services mit „Power Supply“, „PSU“, „Netzteil“). Sie erscheint für jedes Gerät mit LAN-Freigabe; ist Checkmk nicht erreichbar oder der Host dort unbekannt, steht ein Hinweis da.

## Was das PoE-Panel zeigt

Block **PoE-Budget** auf der Seite eines Switches (nur mit LAN-Freigabe):

| Anzeige | Bedeutung |
|---|---|
| **Aktueller Verbrauch (Checkmk)** | Je Service ein Balken mit Watt und Prozent: grün, ab 80 % gelb, ab 95 % rot. Ist Checkmk nicht erreichbar, steht der Grund da – die Planung funktioniert trotzdem. |
| **Budget** | manuell eingetragen, sonst aus Checkmk (Summe der Services) |
| **Geplant** | Summe der PoE-Aufnahme aller Endgeräte hinter den Ports – auch über Patchfelder und Dosen hinweg |
| **Frei** | Budget minus Geplant; rot, wenn negativ |
| **Worst-Case** | alle verbundenen PoE-Ports mit ihrer Klassen-Höchstleistung (af 15,4 W, at 30 W, bt 60 W) |

Das Etikett oben rechts: **Im Budget**, **Wenig Reserve** (geplant ab 80 %), **Budget überschritten** oder **Nur im Worst-Case zu knapp**
(die geplante Summe passt, aber wenn jeder Port seine Klasse voll zöge, nicht). Verbundene PoE-Ports, deren Gerät keine Aufnahme hat, werden gezählt
(„n Verbraucher ohne Angabe“) – dort nachtragen, dann stimmt die Summe.

Die Liste **Verbraucher** zeigt je Port Klasse, Endgerät und Aufnahme.

## Überblick über alle Switches

**Kapazität** (Menü Planung) enthält die Tabelle **PoE-Budget je Switch**: Budget, geplante Summe mit Prozent, aktueller Verbrauch, Rest und Warnstufe.
Mit dem Filter „nur Engpässe“ bleiben die kritischen Switches übrig. Per API: `GET /api/poe/overview?site_id=…&only_risky=true`.

Beispiel: `sw-a1` (Budget 740 W) versorgt 30 APs à 25,5 W = 765 W geplant → **Budget überschritten**, auch wenn Checkmk gerade nur 190 W misst: Die Planung zeigt, was
passiert, wenn alle Geräte ihre Last ziehen.

Änderungen an Budget und Aufnahme stehen im [Änderungsverlauf](change-log.md).
