# Strom und Umgebung je Rack

Wie viel Strom braucht ein Rack, reicht die Absicherung, und wie warm ist es dort?

## Geplante Last

1. **Am Gerät:** Feld **Leistungsaufnahme (W)** (typischer Verbrauch am Netz, aus dem Datenblatt oder der Messung).
2. **Am Rack:** Rack-Ansicht → Panel **Strom & Umgebung** → Stift neben **Kapazität**: Watt eintragen (z. B. Absicherung oder PDU-Leistung).
3. Das Panel zeigt **Geplante Last** (Summe der Geräte im Rack, auch geplante), **Frei**, **Auslastung** und ein Etikett: *Im Rahmen*, *Wenig Reserve* (ab 80 %), *Kapazität überschritten*.
   Geräte ohne Angabe werden gezählt („n Geräte ohne Angabe“).

## Temperatur und Feuchte

Die env-Hosts in Checkmk liefern Temperatur und Feuchte je Standort. Ordne sie der passenden Location zu:

1. Panel **Strom & Umgebung** → Feld **Checkmk-Host** (z. B. `env-de-be-01`) → **Zuordnen**.
2. Strippenwerk liest die Services mit „Temperature“, „Humidity“ bzw. „Feuchte“ und zeigt sie als Werte mit Warnfarbe an
   (Temperatur ab 27 °C gelb, ab 32 °C rot; Feuchte außerhalb 20–80 % gelb).
3. Ein Sensor an einem **Raum oder Gebäude** gilt für alle Racks darin; sie zeigen ihn als „von <Raum>“. Ein Sensor direkt am **Rack** gilt nur dort.

Ist Checkmk nicht erreichbar, steht der Grund da; die Planung funktioniert trotzdem.

## Später: Messung an der PDU

Die gemessene Last aus der PDU (Watt je Phase) kommt als nächster Schritt dazu und steht dann neben der geplanten Last.

Änderungen an Leistungsaufnahme, Kapazität und Sensor-Zuordnung stehen im [Änderungsverlauf](change-log.md) bzw. im Audit-Log.
