# Strippenwerk und NetBox – was passt zu uns?

Stand 2026-12-08, neu erstellt aus der NetBox-Feature-Doku (v4.7). Strippenwerk bleibt ein Werkzeug für **Patchplanung und Soll/Ist der Verkabelung**, kein IPAM/DCIM-Ersatz.

## Schon vorhanden (gleichwertig oder besser)
- Standorte → Gebäude → Räume → Racks, Rack-Ansicht mit HE und Einbauseite, Rack-Kapazität
- Gerätemodelle (Katalog) mit Port-Vorlagen, Patchfelder, Dosen, Kabelarten
- Kabel mit Historie, Zeitreise, Vier-Augen-Prinzip, Soll/Ist gegen LLDP/CDP (NetBox hat das nicht)
- Patchaufträge mit Freigabe, Arbeitsanweisung, Mobilansicht (NetBox hat das nicht)
- WAN-Leitungen/Provider (≈ Circuits), SIP-Trunks, VLAN-Katalog, Webhooks, API-Zugänge, AD/LDAP, Audit-Log
- Kabelbündel (neu 07.12.) ≈ NetBox Cable Bundles; Port- und HE-Reservierungen ≈ Rack Reservations

## Passt gut zu Strippenwerk (Kandidaten)
| Funktion in NetBox | Nutzen bei uns | Aufwand |
|---|---|---|
| **Stromversorgung** (Power Panels → Feeds → Power Ports/Outlets, Redundanz A/B) | Rack-Strom, Last pro Feed, Redundanz prüfen; PDU-Modelle gibt es schon | mittel |
| **Journal** (Notiz am Objekt mit Art info/warn) | Chronik je Gerät/Rack/Kabel statt freier Notizfelder | klein |
| **Tags + Custom Fields** | eigene Felder (Kostenstelle, Brandschutz, Anlagennr.) ohne Migration | mittel |
| **Kontakte/Rollen** an Standort, Rack, WAN | Ansprechpartner je Objekt (Standort-Ansprechpartner existiert teils) | klein |
| **Gespeicherte Filter** + Export-Vorlagen | Standardansichten, wiederkehrende CSV/PDF-Exporte | klein |
| **Stacks / Virtual Chassis** | Switch-Stack als ein Gerät mit Mitgliedern | mittel |
| **Module/Modulschächte** | SFP/Linecards als eigene Objekte mit Portumbenennung | mittel |
| **Halbe HE** (Position 2.5) | Einbauten mit ½ HE | klein |
| **Bulk-Edit** mit Vorschau | Massenänderung aus der Liste | mittel |
| **Change-Log mit Vorher/Nachher** + Request-UUID | Audit-Log feiner; Gruppierung einer Aktion | klein–mittel |

## Eher nicht
IPAM (Prefixes/IPs/VRF), Virtualisierung, Config-Contexts/Jinja-Templates, Data Sources (Git/S3), Cooling-Modell, Mandanten (Tenancy), Plugin-System, GraphQL – gehört zu Checkmk bzw. NetBox selbst, nicht zu Patchplanung.

## Empfehlung Reihenfolge
1. Journal (klein, sofort sichtbar) 2. Tags/Custom Fields 3. Stromversorgung 4. Gespeicherte Filter/Export 5. Stacks/Module
