# Änderungen

Format: `## <Version> – <Datum>`, darunter je Änderung eine Zeile `- Titel: Beschreibung`. Neueste Version zuerst. Wird in der Verwaltung unter „Releases“ angezeigt.

## 0.62.1 – 2026-12-31
- Behoben: Die Dialoge der Massenänderung sprechen bei Ports, Locations und Kabeln nicht mehr von „Geräten“; über abgedunkelten Dialogen bleibt kein heller Streifen mehr stehen.

## 0.62.0 – 2026-12-31
- Gespeicherte Filter auch für Locations (Standorte), Racks und Ansprechpartner. Massenänderung mit Vorschau und Rückgängig auch für Ports (Medium, Geschwindigkeit, PoE, Beschreibung; auf der Geräteseite) und Locations (Notiz, Tags, eigene Felder; auf der Standortseite).

## 0.61.0 – 2026-12-31
- Energie: Last je Außenleiter (L1–L3) an Trafo, Verteiler und Sicherung mit Auslastung je Phase in der Leistungsplanung, sowie Bemessungsstrom und Charakteristik je Schutzorgan mit neuem Reiter „Selektivität“ (Grobprüfung, kein Nachweis nach Herstellerangaben).

## 0.60.0 – 2026-12-31
- Downtime in Checkmk: Am Prüfplan lässt sich für einen Wartungstermin eine Host-Downtime setzen (Beginn, Dauer, Kommentar), für das Gerät und auf Wunsch für die weiteren Geräte des Wartungsvertrags. Nur Administratoren und Planer; der Automation-User braucht in Checkmk das Recht, Downtimes zu setzen.

## 0.59.0 – 2026-12-31
- Mängelverfolgung: Mängel aus einer Prüfung sind eigene Punkte mit Frist, Verantwortlichem und „behoben am“ (eine Zeile der Beschreibung je Mangel). „Mängel offen“ endet erst, wenn alle behoben sind; eine spätere Prüfung ohne Mängel schließt nichts mehr von selbst. Bearbeiten auf der Geräteseite und im neuen Reiter „Mängel“ unter „Prüffristen“ (mit CSV-Export), offene Mängel stehen in der Wochenmail. Vorhandene Protokolle mit Mängeln werden übernommen.
- Hilfe: Hilfetexte (F1) für alle bisher fehlenden Seiten und Verwaltungs-Reiter, neue Handbuch-Abschnitte zu Wartung und Verträgen, Dateiablage, Planung und Auswertung, deutsch und englisch.

## 0.58.0 – 2026-12-29
- Dateiablage: Bilder und Dokumente an Geräten, Standorten, Räumen/Racks, Kabeln und Wartungsverträgen. Hochladen per Auswahl, Drag & Drop oder „Foto aufnehmen“ (am Handy die Kamera). Erlaubt sind JPEG, PNG, WebP, PDF, TXT, CSV und Office-Formate bis 20 MB (`OPP_MAX_UPLOAD_MB`); der Typ wird am Inhalt geprüft, HTML und SVG sind gesperrt. Bilder werden nach der Kameralage gedreht, auf 4096 Pixel begrenzt und ohne Metadaten (z. B. GPS) gespeichert, mit Vorschau und Großansicht mit Beschreibung. Rechte wie beim Journal, an Verträgen nur für deren Pflege, in Sonderbereichen mit Freigabe. Die Dateien liegen im Datenvolume und sind in Sicherung und Wiederherstellung enthalten. Neue Abhängigkeit: Pillow.

## 0.57.0 – 2026-12-29
- Wartungsverträge: Neue Seite „Wartungsverträge“ (Betrieb) mit Vertragsnummer, Firma (Kontakt oder Text), Standort oder standortübergreifend, Laufzeit, automatischer Verlängerung, Kündigungsfrist, Reaktionszeit, Leistungsumfang, Kosten (nur für Administratoren sichtbar) und Ablage. Strippenwerk rechnet den nächsten Kündigungstermin über alle Verlängerungen und zeigt den Status abgelaufen, Kündigungstermin naht, läuft aus, läuft, beginnt erst oder abgeschaltet. Verträge decken Geräte ab (zuordnen in der Liste oder auf der Geräteseite); Prüfpläne können unter einem Vertrag laufen. Geräte, die nur noch in ungültigen Verträgen stehen, werden aufgelistet. Termine mit Handlungsbedarf stehen in der Wochenmail der Prüffristen. Pflegen dürfen Administratoren des Standorts, standortübergreifende Verträge globale Administratoren.

## 0.56.0 – 2026-12-29
- Wartungs- und Prüffristen: An jedem Gerät lassen sich Prüfpläne anlegen (Prüfung, Wartung, Sachverständigenprüfung) mit Intervall in Monaten, Grundlage/Norm, Firma, erstem Termin und Erinnerungsfrist. Eingetragene Prüfungen (Datum, Prüfer, Ergebnis ohne Mängel/mit Mängeln/nicht bestanden, Mängel) ergeben die nächste Fälligkeit; offene Mängel werden markiert. Die neue Seite „Prüffristen“ (Betrieb) zeigt alle sichtbaren Pläne mit Status überfällig, bald fällig, noch nie geprüft, in Ordnung oder abgeschaltet, mit Filtern und CSV-Export. Montags geht eine Übersicht der fälligen Prüfungen an die globalen Administratoren und die Bereichs-Administratoren der betroffenen Standorte (abbestellbar im Profil). Pläne pflegen Administratoren und Planer des Standorts, Prüfungen eintragen auch Freigeber und Techniker; bei Geräten eines Sonderbereichs ist zusätzlich dessen Freigabe nötig.
- Demodaten: `tools/demo_data.py` füllt eine leere Instanz über die API mit zwei Standorten, Geräten aus allen Bereichen, Verkabelung und Prüfplänen.

## 0.55.0 – 2026-12-22
- Strom und Umgebung je Rack: Geräte haben das Feld „Leistungsaufnahme (W)“, Racks und andere Locations eine Kapazität in Watt. Die Rack-Ansicht zeigt die geplante Last (Summe der Geräte) gegen die Kapazität mit Rest, Auslastung und Warnung ab 80 %. Dazu lassen sich Checkmk-Hosts mit Temperatur- und Feuchte-Sensoren (z. B. die env-Hosts) einer Location zuordnen; Racks erben die Sensoren ihres Raums und Gebäudes. Die Werte erscheinen live mit Warnfarbe (Temperatur ab 27/32 °C, Feuchte außerhalb 20–80 %). Messung an der PDU folgt.

## 0.54.0 – 2026-12-22
- Checkmk live neben den Stammdaten: Die Geräteseite zeigt rechts eine Spalte mit dem aktuellen Host-Status aus Checkmk (UP/DOWN/UNREACHABLE mit Ausgabe und letzter Prüfung), dem PoE-Verbrauch und den Netzteil-/Strom-Services des Hosts. Das PoE-Budget-Panel darunter behält die Planung (Budget, Summe, Worst-Case, Verbraucher).

## 0.53.0 – 2026-12-22
- PoE-Budget je Switch: Die Geräteseite eines Switches zeigt den aktuellen PoE-Verbrauch aus Checkmk (Services „POE n consumption“, Balken mit Watt und Prozent), die Summe der angeschlossenen Verbraucher gegen das Budget, den freien Rest und einen Worst-Case nach Port-Klassen (af 15,4 W, at 30 W, bt 60 W). Verbraucher sind die Endgeräte hinter den PoE-Ports, auch über Patchfelder und Dosen hinweg; ihre PoE-Aufnahme trägt man am Gerät ein. Das Budget kommt aus dem Feld „PoE-Budget (W)“ oder, wenn leer, aus Checkmk. Warnung ab 80 %, Überschreitung und „nur im Worst-Case zu knapp“ werden markiert; die Kapazitätsseite führt eine Tabelle der Switches.

## 0.52.0 – 2026-12-22
- Massenänderung aus Import und Soll/Ist: Nach einem gespeicherten Import (CSV, JSON, NetBox, Checkmk) öffnet „Massenänderung für n Geräte“ die vorhandene Massenänderung für die neu angelegten, die neu angelegten und geänderten oder alle Geräte der Datei – mit Vorschau und Rückgängig. Im Soll/Ist-Abgleich lassen sich Geräte ankreuzen (oder alle der Liste) und gesammelt ändern, z. B. mit einem Tag versehen. Die Importergebnisse enthalten dafür die `device_id` je Zeile (nur bei gespeichertem Import).

## 0.51.0 – 2026-12-22
- Request-ID und Change-Log für Löschungen: Jeder API-Aufruf bekommt eine Aktion-ID (Antwort-Header `X-Request-ID`); alle Audit-Einträge einer Aktion – z. B. eine Massenänderung über viele Geräte – tragen sie und lassen sich im Audit-Log mit einem Klick zusammen anzeigen. Löschungen von Standorten, Locations, Geräten (mit Zahl der Ports und Kabel), Ports, WAN-Leitungen, Kontakten, Tags, Feldern und Aufträgen halten die zuletzt gespeicherten Werte fest; Änderungen und Statuswechsel von Patchaufträgen stehen mit Vorher/Nachher im Change-Log. Kabel-Entfernungen stehen weiterhin in der Verbindungs-Historie.

## 0.50.0 – 2026-12-22
- Neue Seite „Ansprechpartner“ (Infrastruktur): Verantwortliche und Kontakte aller Standorte, Räume/Racks und WAN-Leitungen in einer Tabelle – Benutzer mit Standort-Rolle (Administrator, Planer) und die im Kontaktverzeichnis verknüpften Personen. Filter nach Freitext, Standort, Rolle, Objektart und Herkunft, Anruf- und Mail-Links, CSV-Export. Jeder sieht nur Einträge zu Standorten, die er lesen darf.

## 0.49.0 – 2026-12-22
- Change-Log mit Vorher/Nachher: Änderungen an Geräten, Ports, Kabeln, Standorten, Locations und WAN-Leitungen, an Tags und eigenen Feldern sowie Massenänderungen werden je Feld mit altem und neuem Wert aufgezeichnet. Auf Geräte-, Standort-, Location- und WAN-Seite zeigt „Änderungsverlauf“ (aufklappbar) wer wann was geändert hat; im Audit-Log (Verwaltung) stehen die Werte unter dem Eintrag. Sichtbar für alle, die das Objekt lesen dürfen. Ältere Änderungen haben nur die bisherige Kurzzeile.

## 0.48.0 – 2026-12-22
- Gespeicherte Filter für Energie, OT, Gebäudetechnik und Sicherheitstechnik: Reiter, Suche, Standort und Typ lassen sich unter einem Namen speichern (persönlich oder von Administratoren für alle freigegeben), je Bereich getrennt.

## 0.47.0 – 2026-12-22
- Berichte per E-Mail: Eine Berichtsvorlage kann täglich, wöchentlich oder monatlich zu einer festen Uhrzeit als CSV/PDF-Anhang an bis zu 20 Empfänger geschickt werden (Domain-Freigabe wie bei den übrigen Mails). Der Bericht entsteht mit den Rechten des Eigentümers; ist dessen Konto gesperrt, wird nicht gesendet. „Jetzt mailen“ verschickt sofort; Status und nächster Termin stehen in der Liste. Ein neuer Zeitplan holt keinen verpassten Termin nach, Fehler werden vermerkt und nicht ständig wiederholt, Anhänge sind auf 10 MB begrenzt.

## 0.46.0 – 2026-12-22
- Massenänderung ausgeweitet und rückgängig machbar: Geräte lassen sich zusätzlich nach Typ und Modell ändern; die Kabelliste bekommt eine Massenänderung (Kabelart, Farbe, Notiz, vorläufig, Tags, eigene Felder) mit Vorschau, alles oder nichts. Jeder Lauf merkt sich die alten Werte: „Rückgängig machen“ direkt nach dem Speichern oder später über „Letzte Massenänderungen“ (14 Tage; schlägt als Ganzes fehl, wenn ein Eintrag seither erneut geändert wurde). Eigene Läufe sieht jeder, Administratoren alle.

## 0.45.0 – 2026-12-22
- Tags und Felder in Suche, CSV-Export und NetBox-Import: Die Schnellsuche findet Geräte, Standorte, Locations, WAN-Leitungen, Aufträge und Kabel auch über Tags und Werte eigener Felder. Die CSV-Exporte von Kabelliste und WAN enthalten Tags und eigene Felder als Spalten. Der NetBox-Import übernimmt bei Geräten und Kabeln die Spalte `tags` und `cf_<name>` (JSON: `tags`, `custom_fields`): fehlende Tags werden angelegt, Felder nur befüllt, wenn es sie schon gibt (sonst Hinweis); die Zusammenfassung nennt die Zahlen.

## 0.44.0 – 2026-12-22
- Berichtsvorlagen als CSV und PDF: Neue Ansicht „Berichte“ (Betrieb). Eine Vorlage speichert Datenart (Geräte, Kabel, Aufträge, WAN-Leitungen), Filter, Spalten in fester Reihenfolge (auch Tags und eigene Felder) und Format; ein Klick erzeugt die Datei mit den Rechten des Aufrufenden. Persönlich oder von Administratoren für alle freigegeben, mit Testlauf im Editor. PDF im A4-Querformat mit Seitenzahlen.
- Gespeicherte Filter auch für Aufträge und WAN-Leitungen.

## 0.43.0 – 2026-12-22
- Tags und eigene Felder ausgeweitet: Zusätzlich zu Geräten, Locations/Racks und Kabeln gibt es sie jetzt an Standorten, WAN-Leitungen und Aufträgen (bei WAN-Leitungen genügt Sicht/Schreibrecht an einem der beiden Standorte). Felder können Pflichtfeld sein (lässt sich weder einzeln noch per Massenänderung leeren) und einen Standardwert tragen, der beim Bearbeiten vorgeschlagen wird. In der Verwaltung zeigt ein Klick auf die Zahl bei einem Tag alle Objekte damit, soweit sichtbar.

## 0.42.0 – 2026-12-22
- Kontakte und Rollen: Ansprechpartner werden einmal im Verzeichnis gepflegt (Verwaltung → Kontakte) und mit frei wählbarer Rolle an Standort, Location/Rack und WAN-Leitung gehängt (Block „Kontakte“, auch direkt neu anlegbar). Lesen darf, wer das Objekt sehen darf; zuordnen, wer dort schreiben darf; Löschen im Verzeichnis nur global. Inaktive Kontakte lassen sich nicht neu zuordnen.

## 0.41.0 – 2026-12-22
- Module und Modulschächte: Am Gerät lassen sich Steckmodule (SFP, SFP+, SFP28, QSFP+), Linecards und Netzteile in einen Schacht einbauen. Der Einbau legt die Ports aus der Vorlage des Modulmodells an (Muster mit {bay} und {n}), Ausbau nur ohne Kabel an den Modul-Ports. Modulmodelle pflegen Admins im Katalog (Reiter „Module“); Ports zeigen ihren Schacht. Stacks bleiben über Cluster abgebildet.

## 0.40.0 – 2026-12-22
- Massenänderung mit Vorschau: In der Geräteliste lassen sich Geräte ankreuzen (auch alle Treffer des Filters, bis 500) und gesammelt ändern: Status, Hersteller, Location, Notiz (ersetzen oder anhängen), Tags hinzufügen oder entfernen und eigene Felder. Die Vorschau zeigt je Gerät alt → neu und Fehler. Ausgeführt wird nur, wenn alle Geräte fehlerfrei sind (alles oder nichts); fehlerhafte Geräte lassen sich ausschließen. Berechtigung, Rack-Regeln und die Schreibsperren der Sonderbereiche gelten wie bei der Einzeländerung; Geräte mit HE-Position lassen sich nicht gesammelt verschieben. API `POST /api/bulk/devices/preview` und `/apply`, je Gerät ein Audit-Eintrag.

## 0.39.0 – 2026-12-22
- Gespeicherte Filter: In der Geräte- und der Kabelliste lässt sich der aktuelle Filter unter einem Namen speichern und später wieder auswählen. Filter sind persönlich; Administratoren können sie für alle Benutzer freigeben (★). Gleicher Name überschreibt den vorhandenen Filter. API `/api/saved-filters` (Migration 0056).
- Filter nach Tag: Geräte- und Kabelliste lassen sich nach einem Tag filtern (`tag` an `/api/devices` und `/api/cables`); der Tag-Filter ist Teil der gespeicherten Filter.

## 0.38.0 – 2026-12-22
- Tags und eigene Felder (wie bei NetBox): In der Verwaltung unter „Tags und Felder“ legen Administratoren Schlagwörter mit Farbe und Zusatzfelder an (Text, Zahl, Ja/Nein, Datum, Auswahlliste; je Feld einstellbar, ob es für Geräte, Locations und/oder Kabel gilt). Am Gerät, an der Location und am Kabel erscheint der Block „Tags und Felder“; Tags vergeben und Werte setzen darf, wer am Standort schreiben darf. Felder lassen sich ohne Migration ergänzen. Technischer Name und Feldart eines Feldes sind nachträglich nicht änderbar. API: `/api/tags`, `/api/custom-fields`, `/api/meta/{device|location|cable}/{id}`, `GET /api/tags/{id}/objects` (Migration 0055).

## 0.37.0 – 2026-12-10
- LAN als geschützter Bereich: In der Verwaltung lässt sich je Benutzer und API-Zugang „LAN“ abwählen. Ohne LAN bleiben Switches, Router und Firewalls mit Name, Standort, Rack-Position und Stromanschlüssen sichtbar, jeder Port zeigt frei oder belegt; IP-Adressen, Seriennummern, Portkonfiguration und das Ziel der Datenverbindungen sind verborgen, ebenso Glasfaser-Strecken zwischen zwei Patchfeldern (samt ihren Kabelbündeln) – auch in Suche, Pfaden, Kabellisten und Exporten. VLANs, Soll/Ist, Zeitreise, Aufräumen, Routing und die Assistenten stehen dann nicht zur Verfügung. Änderungen an Netzwerkgeräten und ihren Datenverbindungen sind gesperrt, Stromanschlüsse bleiben bearbeitbar. Bestehende Benutzer behalten den Zugriff (Migration 0054).
- Neuer Gerätetyp „Industrie-Switch (OT)“ für Switches im Schaltschrank: gehört zum Bereich OT, mit generischem Katalogmodell. Vorhandene Switches bei Bedarf auf diesen Typ umstellen.

## 0.36.1 – 2026-12-10
- Schreibsperre: Die Port-Trigger der Bereiche Energie und OT decken jetzt auch die PoE-Einstellung ab (Migration 0053). Über Oberfläche und API war die Änderung schon vorher gesperrt.

## 0.36.0 – 2026-12-10
- Neuer Sonderbereich Gebäudetechnik: Gerätetypen Gebäudeautomation (DDC/GLT), Klima/Lüftung/Heizung, Lichtsteuerung und Gebäudesensor/Zähler, Kabelart KNX, Ansicht mit Einrichtungen und Verkabelung (Standortfilter, CSV, Journal).
- Neuer Sonderbereich Sicherheitstechnik: Brandmeldezentrale, Brandmelder, Einbruchmeldezentrale, Zutrittssteuerung, Zutrittsleser, Kamera und Videorekorder, Kabelart Brandmeldekabel, Ansicht wie oben.
- Je Bereich eigene Freigabe (Verwaltung) und Schreibsperre für die Geräte, ihre Ports und Kabel; generische Katalogmodelle für alle neuen Typen; der NetBox-Import erkennt die neuen Typen. Bestehende Geräte sind nicht betroffen – bereits als „Endgerät“ oder „Sonstiges“ erfasste Kameras u. Ä. bei Bedarf auf den neuen Typ umstellen (Migration 0052).

## 0.35.0 – 2026-12-10
- PoE an Ports: je Port 802.3af, at oder bt erfassbar (auch beim Sammelanlegen und in den Port-Vorlagen des Katalogs); die Porttabelle zeigt PoE mit ⚡.
- Telefon am Arbeitsplatz: Der Arbeitsplatz-Assistent schließt ein vorhandenes oder neues Telefon an (neues wird geplant angelegt und mit dem Auftrag eingebaut), optional mit PC hinter dem Telefon (PC-Port). Mit Telefon werden Switchports mit PoE bevorzugt; fehlt PoE oder das Voice-VLAN, gibt es einen Hinweis. Mit der Freigabe „Telefonie“ wird gleich eine Durchwahl aus dem Rufnummernplan vergeben.
- Anschluss von Telefonen: Die Geräteseite eines Telefons zeigt Dose, Switchport, VLAN, PoE, PC dahinter und Durchwahl mit Hinweisen; neuer Reiter „Telefone“ unter Telefonie listet alle Telefone so (Filter „nur mit Hinweisen“).

## 0.34.0 – 2026-12-10
- Energie: ausdrückliches „gespeist von“. Im Reiter „Starkstromkabel“ lässt sich je Kabel die Speiserichtung festlegen (Von → Nach, Nach → Von oder automatisch). „Automatisch“ bleibt das bisherige Verhalten (Trafo → Verteiler → Sicherung, bei gleichem Typ speist Seite A Seite B); eine ausdrückliche Richtung gilt immer, auch bei zwei Verteilern oder umgekehrt verlegten Kabeln, und fließt in Leistungsplanung, Speisung und N-1-Prüfung ein. Änderung nur mit Freigabe für Energie (Migration 0050, API `PUT /api/energy/cables/{id}/feed`, Feld `feed_dir` am Kabel).

## 0.33.0 – 2026-12-10
- Energie: Einspeisung und Redundanz. Der Reiter „Leistung (kVA)“ zeigt je Einrichtung die Speisung (Quelle, ohne Speisung, einfach, redundant) mit den einspeisenden Geräten. Wird ein Verteiler oder eine Sicherung von mehreren Geräten gespeist, verteilt sich seine Last im Normalbetrieb gleichmäßig auf die Einspeisungen (bisher wurde sie jeder Einspeisung voll angerechnet). Zusätzlich gilt die N-1-Prüfung: fällt eine andere Einspeisung aus, trägt das Gerät deren Anteil mit; reicht die Nennleistung dann nicht, wird „Überlast“ angezeigt. API `/api/energy/capacity`: neue Felder `supply`, `feeders`, `n1_kva`, `n1_state`; CSV-Export um Speisung, Einspeisungen und N-1 erweitert.

## 0.32.2 – 2026-12-10
- Energie: Die Geräteansicht von Trafo, Verteiler und Sicherung warnt bei Überlast (geplante Last über Nennleistung, rot) und bei weniger als 10 % Reserve (gelb); nur mit Freigabe für Energie sichtbar.

## 0.32.1 – 2026-12-10
- Schreibsperre sichtbar: Geräte der Bereiche Energie (Trafo, Verteiler, Sicherung) und OT (SPS, Panel, I/O-Modul, Antrieb) zeigen ohne Freigabe einen Hinweis und sind in der Geräteansicht schreibgeschützt; im Formular „Neues Gerät“ sind gesperrte Typen mit Schloss deaktiviert, im Geräte-Assistenten gesperrte Katalogmodelle. Der Server sperrt weiterhin selbst (403).

## 0.32.0 – 2026-12-10
- NetBox-Import per Datei-Upload (Import → NetBox): Export „All data (CSV)“ oder API-JSON von Geräten, Racks, Gerätetypen, Interfaces, Front-/Rear-Ports und Kabeln; mehrere Dateien auf einmal, Art wird an den Spalten erkannt. Geräte, Ports, Racks mit Einbauposition, Patchfeld-Vorder-/Rückseiten und Kabel (Kabelart, Farbe, Länge, vorläufig bei „planned“) in einer Transaktion mit Trockenlauf, atomar und idempotent; vorhandene Kabel werden nie überschrieben. Gerätetyp und Standort lassen sich zuordnen. API-Anbindung folgt später. Beschreibung: docs/netbox-import.md.

## 0.31.0 – 2026-12-09
- OT / Anlagennetz: neuer Sonderbereich unter „Netze“ (Freigabe unter Verwaltung → Benutzer/API-Zugänge → „Zusätzliche Bereiche“, globale Administratoren immer). Ansichten: Einrichtungen (Steuerungen/SPS, Bedienpanels/HMI, I/O-Module, Antriebe mit Standort, Ort, IP, Portbelegung, Journal) und Industrie-Kabel (Kabelarten Profinet/Profibus sowie Kabel mit einem Ende an solchen Geräten), je mit Standortfilter und CSV-Export.
- OT-Schreibsperre: Anlegen, Ändern und Löschen von Steuerungen, Panels, I/O-Modulen und Antrieben sowie ihrer Ports, Kabel und Auftragspositionen ist nur mit der Freigabe für OT möglich (Datenbank-Trigger wie bei Energie, 403 ohne Freigabe). Switches und IT-Geräte bleiben frei, auch wenn sie an einer Steuerung hängen – gesperrt ist nur das Kabel zur Steuerung. Energie und OT sind getrennte Freigaben.
- Neue Kabelarten: Profinet (Kupfer) und Profibus (Seriell/Signal).

## 0.30.0 – 2026-12-09
- Energie-Schreibsperre: Änderungen an Transformatoren, Verteilern und Sicherungen (Anlegen, Ändern, Löschen, Ports) sowie an Kabeln und Auftragspositionen, die an solchen Geräten enden, sind im gesamten System nur noch mit der Freigabe für den Bereich Energie möglich (globale Administratoren immer). Die Sperre greift als Datenbank-Trigger und gilt damit für Oberfläche, API, Assistenten, Aufträge, Importe und Abgleich; ohne Freigabe antwortet die API mit 403. IT-Geräte, Patchkabel, USV, PDU und Netzkabel bleiben unberührt.
- Energie-Leistungsplanung: Trafo, Verteiler und Sicherung haben Nennleistung und geplante Last in kVA (am Gerät pflegbar). Aus den Kabeln ergibt sich die Speiserichtung (Trafo → Verteiler → Sicherung); die Last der Abgänge wird dem speisenden Gerät angerechnet, z. B. Trafo 10 kVA mit UV1 7 kVA → 3 kVA frei. Anzeige im Reiter „Leistung (kVA)“ der Energie-Seite (mit Balken und Warnstufen) und als Abschnitt „Energie (kVA)“ in der Kapazitätsplanung.
- Kabellisten nach Standort: Filter „Standort“, Gruppierung nach Standort, Spalte Standort (bei Kabeln zwischen Standorten „A ↔ B“) und CSV-Export je Standort; ebenso bei den Starkstromkabeln der Energie-Seite.

## 0.29.0 – 2026-12-09
- Energie: neuer Sonderbereich unter „Netze“ (wie WAN und Telefonie nur für ausdrücklich freigeschaltete Benutzer und API-Zugänge sowie globale Administratoren; Freigabe unter Verwaltung → Benutzer bzw. API-Zugang → „Zusätzliche Bereiche“). Zwei lesende Ansichten: „Einrichtungen“ (Transformator, Verteiler, Sicherung, USV, PDU, Netzteil mit Standort, Ort und Portbelegung) und „Starkstromkabel“ (Kabelarten der Kategorie Strom und Kabel zwischen Trafo, Verteilern und Sicherungen, mit Aufbau). Filter nach Standort, Typ und Suche, CSV-Export, Journal mit Zähler je Zeile. Der Standort-Scope gilt zusätzlich. **Achtung:** Bisherige Benutzer ohne Administratorrolle sehen Energie erst nach der Freigabe.

## 0.28.1 – 2026-12-09
- Journal für Kabel: in der Kabelliste öffnet „Journal“ je Zeile eine Seitenleiste mit den Einträgen des Kabels, ein Zähler zeigt deren Anzahl (nur in der Kabelliste); im Pfad-Editor steht das Journal beim Bearbeiten eines Kabels.

## 0.28.0 – 2026-12-09
- Journal: an Geräten und Locations (Standortverwaltung → Location bearbeiten) lassen sich Journal-Einträge mit Art (Info, Erfolg, Warnung, Fehler) anlegen, mit Autor und Zeit. Schreiben dürfen Planer, Freigeber, Techniker und Administratoren des Standorts; löschen die eigenen Einträge und Administratoren. Die API unterstützt zusätzlich Kabel (`/api/journal`).
- Gerätekatalog: zu jedem Gerätetyp gibt es jetzt ein generisches Gerät (Router, Firewall, Server, Access Point, Dose, Endgerät, USV, Zeitserver, Medienkonverter, TK-Anlage, SBC, Sprach-Gateway, DECT, Telefon, Transformator, Verteiler, Sonstiges). Neuer Gerätetyp „Sicherung / Schutzschalter“ mit Vorlagen für Leitungsschutz 1-/3-polig, FI, NH-Lasttrenner und Motorschutz. Siemens: SIMATIC S7-1200 (1214C/1215C), S7-1500 (1511-1 PN, 1516-3 PN/DP), ET 200SP IM 155-6 PN, LOGO! 8, SCALANCE XB005/XB008 und KTP700 Basic. Typen und Ports sind Richtwerte; Variante und Artikelnummer ergänzt du am Modell.
- Industrie-Vorlagen mit Klemmen: Frequenzumrichter (Netz L1–L3, PE, Motor T1–T3), Netzteil 24 V (Netz L/N/PE, +24 V, 0 V) sowie SPS und I/O-Modul (24-V-Versorgung). Wurde eine Vorlage schon geändert, bleibt sie unverändert.

## 0.27.0 – 2026-12-08
- Kabelbündel: Kabel lassen sich unter einem Namen mit Beschreibung bündeln (Trunk, Leerrohr). Neue Ansicht „Kabelbündel“; Zuordnung dort oder direkt in der Massenverkabelung. Ein Kabel gehört zu höchstens einem Bündel.
- HE-Reservierungen im Rack: Höheneinheiten (Einbauseite vorn/hinten/beide) lassen sich für ein Projekt oder einen Auftrag freihalten, optional befristet. Beim Einbauen eines Geräts in reservierte HE kommt eine Rückfrage; mit Bestätigung wird trotzdem eingebaut und die Reservierung freigegeben (Audit-Log). Verwaltung unter „Reservierungen“.
- Kabelliste: neue Liste mit Kabelbündeln und fest verlegten Kabeln (beide Enden an Patchfeld oder Dose, Starkstrom immer), ohne Patchkabel zu aktiven Geräten. Filter nach Suche, Kabelart und Umfang, CSV-Export.
- Starkstrom: Kabelaufbau als Zahlen (Anzahl parallel, Adern je Kabel, Querschnitt in mm²), angezeigt als „3x (1×300 mm²)“; ein Bündel zeigt die Summe seiner Kabel. Neue Gerätetypen „Transformator“ und „Verteiler / Einspeisung“, Port-Art „Klemme“, Kabelarten NYY-J, N2XY und NA2XY. Der Aufbau wird beim Bearbeiten eines Kabels gesetzt.
- Kabelaufbau in den Anlege-Assistenten: Kabel-Assistent, Massenverkabelung, Geräte-Assistent (Uplink) und Patchauftrag-Positionen haben bei Stromkabeln die Felder Anzahl parallel, Adern und Querschnitt; sie wandern mit dem Auftrag ins fertige Kabel.
- Racks und Schränke: neuer Katalog „Racks & Schränke“ mit Rittal-Vorlagen (TS IT und VX IT 42/47 HE in 600/800 mm Breite und 800/1000/1200 mm Tiefe, Netzwerk-Wandgehäuse 6–15 HE, TS 8 und VX25 Schaltschränke). Beim Anlegen einer Location wählst du ein Modell, HE und Name werden übernommen, das Modell steht in der Standortliste. Eigene Gehäuse lassen sich ergänzen; Maße sind Richtwerte.
- Navigation: Die linke Seitenleiste ist jetzt gruppiert (Infrastruktur, Verkabelung, Planung, Netze, Betrieb) mit einklappbaren Gruppen; die Gruppe der aktuellen Seite bleibt offen.

## 0.26.0 – 2026-12-03
- Technische Namen auf Strippenwerk umgestellt: Sicherungsdateien heißen `strippenwerk-…zip` (vorhandene `portwerk-…` werden weiter angezeigt, wiederhergestellt und beim Aufräumen mitgezählt), Compose-Dienst und Image `strippenwerk`, Referenz `strippenwerk` in OpenPlan, Label `source=strippenwerk` für neu in Checkmk angelegte Hosts.
- **Beim Aktualisieren beachten:** OpenPlan zuerst auf 0.17.6 bringen, sonst lehnt es die neue Referenz ab. Mit Docker Compose einmal `docker compose up -d --build --remove-orphans` aufrufen, damit der alte Dienst `portwerk` entfernt wird. Der Name des Daten-Volumes richtet sich nach dem Projektordner; wird der Ordner umbenannt, vorher die Daten übernehmen. Umgebungsvariablen `OPP_*` bleiben.

## 0.25.0 – 2026-12-03
- Neuer Name: Portwerk heißt jetzt **Strippenwerk** – in Oberfläche, Hilfe, Mails, PDFs und Dokumentation. Technische Namen bleiben vorerst unverändert (Sicherungsdateien `portwerk-…zip`, Compose-Dienst und Image `portwerk`, Referenz `portwerk` in OpenPlan, Label `source=portwerk` in Checkmk, Umgebungsvariablen `OPP_*`), bestehende Installationen laufen ohne Anpassung weiter. Bereits gespeicherte Einstellungen wie der Absendername der E-Mails werden nicht geändert.

## 0.24.1 – 2026-12-01
- Gerätedetail: unter „Location“ führt der Link „Im Rack ansehen →“ direkt in die Rack-Ansicht (Rack und Gerät sind dort vorgewählt), wenn das Gerät in einem Rack, Wandgehäuse oder Schaltschrank steht.

## 0.24.0 – 2026-12-01
- Cluster: mehrere Geräte (Nodes) lassen sich zu einem Cluster zusammenfassen, z. B. ein FortiGate-HA-Paar. Jeder Node bleibt ein eigenes Gerät mit eigenen Ports, Kabeln und Rack-Platz (auch in unterschiedlichen Racks). Auf der Geräteseite neuer Block „Cluster“ mit allen Nodes (Bezeichnung, HE, Status), Zuordnung per Hostname-Suche, Node-Bezeichnung und „Aus Cluster lösen“; in der Geräteliste steht unter dem Hostnamen der Cluster bzw. die Zahl der Nodes. Wird der Cluster-Kopf gelöscht, bleiben die Nodes als eigenständige Geräte erhalten. Änderung im Audit-Log.

## 0.23.0 – 2026-11-26
- Telefonie, Rufnummernplan: neuer Reiter „Rufnummernplan“ unter Telefonie. Rufnummernblöcke (Präfix, Durchwahlbereich, optional feste Stellenzahl; je Standort, wahlweise zu einem SIP-Trunk, ohne Überschneidungen). Je Durchwahl frei, reserviert (mit Frist, abgelaufene markiert) oder vergeben an Person, Funktion, Sammelruf, Fax oder Sonderanschluss, optional mit Endgerät; „Nächste freie vergeben …“. Vergabe durch Planer und Administratoren des Standorts mit Audit-Log, Blöcke durch Administratoren. Schnellsuche nach Rufnummer (auch national geschrieben) und Inhaber, Rufnummern auf der Geräteseite des Telefons, Blöcke beim SIP-Trunk, CSV-Export (gesamt oder je Block mit freien Nummern).

## 0.22.0 – 2026-11-26
- Telefonie, Geräte: neue Gerätetypen TK-Anlage, Session Border Controller (SBC), Sprach-Gateway (analog/ISDN), DECT-Basisstation und Telefon; neue Port-Medien UP0E, S0, S2M und a/b (HiPath-Schnittstellen) sowie TAE und LSA, passend zur Kabelkategorie „Telefon“.
- Telefonie, SIP-Trunks: neues Menü „Telefonie“ mit Provider, Trunk-Kennung, Registrar, Anbindung (Registrierung/statisch), Kanälen, Rufnummernblöcken und Vertrag, verknüpft mit SBC, TK-Anlage und WAN-Leitung. In Betrieb nehmen, Ändern und Kündigen laufen als Patchauftrag mit Freigabe (auch in Patchliste, PDF und mobiler Ansicht). Die WAN-Leitung zeigt ihre Trunks und warnt, dass die Telefonie betroffen ist; SBC und TK-Anlage listen ihre Trunks. Schnellsuche findet Trunks und Rufnummern, CSV-Export.
- Sichtbarkeit WAN und Telefonie: Beide Bereiche sehen nur noch ausdrücklich freigeschaltete Benutzer und API-Zugänge (Verwaltung → Benutzer bzw. API-Zugang → „Zusätzliche Bereiche“); globale Administratoren sehen sie immer und vergeben die Freigabe. **Achtung:** Bisherige Benutzer ohne Administratorrolle sehen WAN erst nach der Freigabe.

## 0.21.1 – 2026-11-26
- Checkmk-Anbindung ohne HTTPS: Steht in der REST-Anbindung eine `http://`-Adresse, warnt die Verwaltung deutlich, dass Automation-User und Secret im Klartext übertragen werden; auch der Verbindungstest weist darauf hin. Das Schema der Adresse darf jetzt auch groß geschrieben sein.
- Python 3.9: Zeitpunkte mit „Z“ (UTC) in der Zeitreise funktionieren auch unter Python 3.9/3.10; im PDF ohne DejaVu-Schrift bleibt „·“ erhalten. Die CI testet jetzt mit Python 3.9 und 3.12.

## 0.21.0 – 2026-11-26
- Englisch für Mails, PDF und CSV: Automatische Benachrichtigungen (Zuweisung, Statusänderungen, Bestätigungsvorschlag, LLDP-Abweichung, Reservierungen, neuer Benutzer, Aufräumbericht) kommen in der Sprache des Empfängers, bei Vertretung in der der Vertretung; bei unterschiedlichen Sprachen geht je Sprache eine eigene Mail raus. „Senden …“ (Auftrag oder Patchliste, auch an freie Adressen) und die Testmail schreiben in der Sprache des Absenders. Arbeitsanweisung und Patchliste als PDF sowie die CSV-Arbeitslisten entstehen in der Sprache dessen, der sie abruft oder versendet (auch Dateinamen). Die Etikettenformate sind übersetzt. Damit ist Portwerk vollständig zweisprachig.

## 0.20.0 – 2026-11-25
- Handbuch und Hilfe auf Englisch: Bei englischer Oberfläche erscheinen das Handbuch und die Kontexthilfe (F1) vollständig auf Englisch (eigene Dateien `helpContent.en.js`, `helpTexts.en.js`; fehlt ein Abschnitt, gilt der deutsche).
- Handbuch und Hilfe aktualisiert (beide Sprachen): veralteten Einstieg und „Ausblick“ auf den heutigen Stand gebracht; ergänzt um Sprachwahl, Autorouting, externe Sicherungsziele, Abwesenheiten und Geräte aus OpenPlan, „fehlt seit“ und „Verbindung übernehmen“ im Soll/Ist-Abgleich sowie „Port umkonfigurieren“.

## 0.19.0 – 2026-11-25
- Englisch (Etappe 5, Verwaltung und Import): Benutzer und Rechte, API-Zugänge, AD/LDAP, Zertifikat (ACME), Sicherung mit externen Zielen, E-Mail, Checkmk, OpenPlan, Audit-Log, Releases und Import sind übersetzt, dazu rund 90 Server-Meldungen aus diesen Bereichen. Damit ist die gesamte Oberfläche auf Englisch umstellbar. Das Handbuch und die Hilfetexte bleiben vorerst deutsch (mit Hinweis), ebenso Mails, Arbeitsanweisung (PDF) und Etiketten.

## 0.18.0 – 2026-11-25
- Englisch (Etappe 4, Analyse): Soll/Ist-Abgleich (Verkabelung und VLANs, „In Bestand übernehmen“, Checkmk-Anlage und -Aktivierung), Kapazität, Zeitreise, Aufräumen, VLANs & Portprofile, WAN und Katalog sind übersetzt, dazu rund 40 Server-Meldungen (Checkmk, Katalog, Zeitreise) und die Kapazitätskategorien. Auswahl- und Reiterbeschriftungen aus Listen erscheinen jetzt überall in der eingestellten Sprache.

## 0.17.0 – 2026-11-25
- Englisch (Etappe 3, Patchaufträge): Auftragsliste und -detail (Freigabe-Ablauf, Zuweisung, LLDP-Prüfung, OpenPlan), mobile Techniker-Ansicht mit Scanner, Patchliste, Kabeletiketten, Kabel-Scanseite, Reservierungen, Kabel-, Massenverkabelungs-, Arbeitsplatz- und Autorouting-Assistent sowie Versand- und OpenPlan-Dialoge sind übersetzt, dazu rund 120 Server-Meldungen und die LLDP-Prüftexte. Rückfragen bei belegten, reservierten oder verplanten Ports erscheinen auf Englisch, auch wenn sie mehrere Ports nennen. Vom Server gelieferte Beschriftungen (Auftragsstatus, Aktionen, Entfernungen) werden übersetzt. Zusätzlich übersetzt: Texte in Ausdrücken der Vorlagen (z. B. „Prüfe …“/„Jetzt prüfen“) in allen Ansichten.

## 0.16.0 – 2026-11-25
- Englisch (Etappe 2, Bestand): Standorte mit Struktur-Assistent, Geräte, Gerätedetail (Ports, Reservierung, VLAN, Verbindungs-Historie), Racks & Schränke, Geräte-Assistent, Port-Zuordnung, Strecken-Editor, Pfadgrafik und „Geräte aus OpenPlan“ sind übersetzt, ebenso rund 100 Server-Meldungen aus diesen Bereichen. Auswahllisten für Gerätetyp, Status, Ortsart, Quelle und Rolle erscheinen jetzt überall in der eingestellten Sprache.

## 0.15.0 – 2026-11-25
- Englisch (Etappe 1): Die Oberfläche lässt sich auf Englisch umstellen – im Profil unter „Persönliche Einstellungen → Sprache“ (gilt auf allen Geräten) oder vor der Anmeldung mit „English“ auf der Anmeldeseite. Übersetzt sind bisher Navigation, Anmeldung, Profil mit Abwesenheiten, Übersicht, Schnellsuche, Hinweise und Dialoge sowie die Gerätetypen, Status, Orte und Rollen in allen Ansichten; Fehlermeldungen des Servers zu Anmeldung, Rechten, Benutzern und Abwesenheiten erscheinen ebenfalls auf Englisch. Die übrigen Ansichten, das Handbuch, Mails und PDFs folgen in weiteren Etappen und bleiben bis dahin deutsch.

## 0.14.2 – 2026-11-25
- Untertitel „Portwerk – so isses.“: in der Seitenleiste, auf der Anmeldeseite (darunter weiter „Patchplanung“) und im Browser-Tab. Der hessische Spruch passt zum Soll/Ist-Abgleich: Portwerk zeigt, wie es wirklich *is*.

## 0.14.1 – 2026-11-25
- Light Mode in Graustufen: Statt reinem Weiß sind Karten, Tabellen und Dialoge hellgrau, der Seitenhintergrund und die Eingabefelder etwas dunkler – augenfreundlicher. Der Dark Mode und der Druck (Etiketten, Arbeitsanweisung) bleiben unverändert.

## 0.14.0 – 2026-11-25
- Änderungen anderer bemerken: Portwerk merkt sich bei jeder erfolgreichen Änderung (Anlegen, Ändern, Löschen, Import, API-Zugang), wer sie gemacht hat. Die Oberfläche fragt alle 20 Sekunden (nur bei sichtbarem Tab) ab, ob **andere** seit dem Laden etwas geändert haben. Dann erscheint oben der Hinweis „… hat Daten geändert“ mit „Neu laden“ und „Ausblenden“ – nichts wird still überschrieben, offene Formulare bleiben unberührt. Die Übersicht lädt bei fremden Änderungen von selbst nach. Eigene Änderungen lösen keinen Hinweis aus; Änderungen durch einen API-Zugang (z. B. der Checkmk-Import) zählen als fremd. Neu: GET /api/live.

## 0.13.0 – 2026-11-25
- „Nicht gesehen seit …“: Bei jedem Import der LLDP/CDP-Nachbarn merkt sich Portwerk je dokumentierter Verbindung, wann sie zuletzt bestätigt wurde und seit wann sie fehlt. Der Soll/Ist-Abgleich zeigt bei „nicht gesehen“ das Datum, der Aufräumbericht „fehlt seit X Tagen“ und „zuletzt gesehen“ (älteste zuerst, ab der gewählten Schwelle hervorgehoben). Die Wochenmail nennt, wie viele Verbindungen länger fehlen. Ändert sich das dokumentierte Gegenüber, beginnt die Zählung neu. Die Aufzeichnung beginnt mit dem ersten Import nach dem Update.

## 0.12.0 – 2026-11-24
- Geräte aus OpenPlan: Geräte → „Aus OpenPlan …“ listet die Geräte-Vorgänge eines OpenPlan-Projekts (Geräte-Rollout) und ordnet Standort, Ort (Rack/HE, sonst Raum), Typ und Katalogmodell zu. Ausgewählte Geräte werden als „geplant“ angelegt (mit Ports aus dem Katalogmodell, auf der HE, wenn frei); vorhandene Geräte gleichen Namens werden verknüpft. OpenPlan bekommt am Vorgang den Verweis „portwerk“ mit Link auf das Gerät. Erlaubt für Planer am Standort und Bereichs-Administratoren.

## 0.11.0 – 2026-11-24
- Abwesenheiten aus OpenPlan: Ist der Abgleich eingeschaltet (Verwaltung → OpenPlan), übernimmt Portwerk stündlich die persönlichen Abwesenheiten aus OpenPlan für ein Jahr im Voraus. Die Zuordnung läuft über den Benutzernamen, sonst über die E-Mail-Adresse. Übernommene Einträge sind in Portwerk nur lesbar; „krank“ erscheint nur als „abwesend“. Voraussetzung: OpenPlan ab 0.15.0, API-Zugang mit Freigabe „Abwesenheiten“.
- Standard-Vertretung im Profil: Sie gilt für Abwesenheiten aus OpenPlan und wird beim Eintragen einer Abwesenheit vorgeschlagen. Administratoren können sie auch für andere setzen.

## 0.10.0 – 2026-11-24
- Aufräumen: Neue Seite sammelt Stellen, die nachgepflegt werden sollten – vorläufige Kabel aus dem Soll/Ist-Abgleich (mit Alter, Absprung in den Strecken-Editor), dokumentierte Verbindungen, die LLDP nicht sieht (mögliche tote Patchung), abgelaufene Reservierungen (gesammelt löschbar), offene Aufträge ohne Änderung seit X Tagen und geplante Geräte ohne Auftrag. Filter nach Standort, Schwelle für „alt“ wählbar.
- Wöchentlicher Aufräumbericht: Montags eine Zusammenfassung per E-Mail an die globalen Administratoren (nur wenn es offene Punkte gibt; abbestellbar im Profil, „Bericht mailen“ sendet sofort).

## 0.9.0 – 2026-11-24
- Autorouting: Von einem Quellport (z. B. NIC eines neuen Servers) zu einem Zielport (z. B. Switchport) schlägt Portwerk die fehlenden Patchungen vor – über vorhandene Kabel, Patchfelder und Dosen (bis zu 3 Stationen), neue Patchkabel nur zwischen freien Ports im selben Raum (im selben Rack bevorzugt). Bis zu drei Vorschläge; daraus entsteht ein Patchauftrag, die Ports sind verplant.
- Neues Gerät wird bei Bedarf mit angelegt: Als „geplant“ samt Einbau-Position im Auftrag; es gilt nach der Bestätigung als eingebaut. Aufruf in der Rack-Ansicht („Autorouting“) und am Port im Gerätedetail.

## 0.8.1 – 2026-11-24
- Hinweis-Mail bei neuen Benutzern: Meldet sich ein Konto ohne Rechte erstmals an, erhalten die globalen Administratoren eine Mail („Neuer Benutzer wartet auf Freischaltung“); abbestellbar im Profil. Die Hinweisseite des Benutzers nennt, dass die Administratoren informiert wurden – nur wenn die Mail tatsächlich versendet wurde.

## 0.8.0 – 2026-11-24
- Neue Benutzer ohne Rechte: Ein Konto ohne Rolle und ohne Standort-Recht (z. B. beim ersten AD-Login angelegt) kann sich anmelden, sieht aber nur den Hinweis „Noch keine Berechtigung – bitte an einen Administrator wenden“ und keine Daten. In der Benutzerverwaltung steht „wartet auf Freischaltung“.
- AD-Standard geändert: „Rolle ohne passende Gruppe“ ist jetzt standardmäßig leer (Konto ohne Rechte) statt „Betrachter“; eine leere Einstellung verweigert die Anmeldung nicht mehr, sondern legt ein Konto ohne Rechte an. Bestehende Einstellungen bleiben unverändert.

## 0.7.1 – 2026-11-24
- Dark Mode, Korrektur: Die Standard-Textfarbe aus 0.7.0 griff in der App nicht (die Klasse `dark` sitzt auf dem Wurzel-Element der App, nicht auf `html`). Tabellen im Audit-Log, in der Übersicht, bei den Geräten und in der Verwaltung sind jetzt im Dark Mode lesbar; geprüft in 14 Ansichten mit dem echten Dark-Mode-Schalter.

## 0.7.0 – 2026-11-24
- Externe Sicherungsziele: Sicherungen lassen sich zusätzlich auf ein eingehängtes Verzeichnis (NAS per NFS/SMB), einen S3-kompatiblen Speicher oder WebDAV ablegen – automatisch nach jeder Sicherung, manuell über „Extern ablegen“. Je Ziel eigene Aufbewahrung, Test, Status und Liste der Sicherungen; Wiederherstellung direkt vom Ziel.
- Verschlüsselung der externen Sicherungen: Optional mit Passphrase (AES-256-GCM) vor der Übertragung.
- Dark Mode: Tabellen, u. a. das Audit-Log, waren unlesbar (dunkle Schrift auf dunklem Grund). Standard-Textfarbe und gedämpfte Detail-Spalte entsprechen jetzt dem RSYSLOG-Manager.
- Korrektur: „Jetzt sichern“ war im Ruhezustand deaktiviert.

## 0.6.1 – 2026-11-24
- Filter bei Racks & Schränke: Auswahl nach Standort, Art und Suchtext (Name, Pfad, Kennung); die Auswahl springt auf den ersten Treffer.
- Filter bei den Standorten: Suche in der Standortliste (Code, Name, Adresse) und Filter im Location-Baum nach Name, Kennung und Art – Treffer werden mit ihrem Oberbau gezeigt.

## 0.6.0 – 2026-11-24
- Umstecken im Strecken-Editor: Ein Kabelende lässt sich an einen anderen Port stecken, das Kabel behält alle Angaben; in der Historie endet die alte Verbindung, die neue beginnt.
- Änderungen in Checkmk aktivieren: Ausstehende Änderungen werden angezeigt (eigene und fremde) und lassen sich nach Rückfrage aus Portwerk aktivieren – nur wenn keine fremden Änderungen anstehen. Im Dialog „In Bestand übernehmen“ und unter Verwaltung → Checkmk.

## 0.5.0 – 2026-11-24
- Strecken-Editor: „Verbindung“ im Gerätedetail öffnet die ganze Strecke als Seitenleiste – Anfang und Ende mit LLDP/CDP-Abgleich, dazwischen Kabel und Stationen. Kabel lassen sich dort direkt bearbeiten (Label, Typ, Länge, Farbe, Messprotokoll, Notiz), lösen und neu verbinden. Auch im Soll/Ist-Abgleich über „Strecke“ erreichbar. Ersetzt den bisherigen Einzel-Dialog.
- Zwischenstation einfügen und entfernen: Patchfelder und Dosen lassen sich in ein bestehendes Kabel einfügen (aus einem vorläufigen Direktkabel wird die echte Strecke) oder wieder herausnehmen. Alles in einer Transaktion, die Verbindungs-Historie bleibt vollständig.
- „Strecke vollständig“: setzt das Kennzeichen „vorläufig“ an allen Kabeln der Strecke zurück.

## 0.4.1 – 2026-11-24
- Standort-Tag beim Anlegen in Checkmk: Neue Hosts bekommen das Tag `location` (z. B. LOC026) passend zum Standort des meldenden Geräts; im Dialog änderbar (Auswahl aus den Standortcodes); ob der Wert in Checkmk existiert, prüft Checkmk beim Anlegen. Der Automation-User braucht dafür kein Recht auf die Tag-Verwaltung.

## 0.4.0 – 2026-11-24
- Checkmk-REST-Anbindung: Unter Verwaltung → Checkmk lässt sich ein Automation-User hinterlegen. Beim Übernehmen eines unbekannten Geräts zeigt Portwerk, ob der Host in Checkmk existiert.
- In Checkmk anlegen: Fehlt der Host, legt Portwerk ihn mit reinem Host-Check (Ping, ohne Agent und SNMP) im gewählten Ordner an. Die Änderung bleibt ausstehend und wird in Checkmk aktiviert; Portwerk aktiviert nie selbst.

## 0.3.1 – 2026-11-24
- Soll/Ist: In Bestand übernehmen: Ein per LLDP/CDP gesehenes, aber unbekanntes Gerät lässt sich direkt aus dem Abgleich anlegen (Hostname, Typ-Vorschlag aus den gemeldeten Fähigkeiten, IP, Port). Optional wird die Verbindung als vorläufiges Direktkabel dokumentiert; ein unbekannter lokaler Port wird mit angelegt.

## 0.3.0 – 2026-11-24
- Soll/Ist: Verbindung übernehmen: Eine per LLDP/CDP gesehene, bisher undokumentierte Verbindung lässt sich mit einem Klick als Direktkabel dokumentieren. Sie wird als „vorläufig“ markiert; Dosen und Patchfelder können später nachgetragen werden („vollständig“ hebt die Markierung auf).
- Verbindungs-Historie als Seitenleiste: Die Historie eines Ports oder Geräts öffnet sich von rechts, im Gerätedetail und im Soll/Ist-Abgleich.
- Releases in der Verwaltung: Dieser Tab zeigt die Änderungen je Version.
- Oberfläche wird nach Updates sofort neu geladen: `index.html` wird nicht mehr vom Browser zwischengespeichert.

## 0.2.0 – 2026-11-23
- Abwesenheit und Vertretung: Im Abwesenheitszeitraum gehen Benachrichtigungen an die Vertretung; „Meine Aufgaben“ zeigt ihr die Aufträge.
- Profil-Erweiterungen: Eigene Benachrichtigungs- und Erinnerungseinstellungen im Profil.
- Mail mit Bestätigungsvorschlag: Auftragsmails enthalten einen Vorschlag zur Bestätigung.
- Arbeitsplatz-Assistent: Dose bis zum Switch patchen und VLAN setzen, als Auftrag.
- VLAN-Soll/Ist: VLAN-Abgleich gegen Checkmk neben dem Verkabelungs-Abgleich.
- VLAN-Portprofile: VLANs und Portprofile pflegen, je Port dokumentieren und per Auftrag umkonfigurieren.
- WAN-Details als Seitenleiste: Die Details einer WAN-Leitung öffnen von rechts (wiederverwendbare Komponente `SidePanel`).
- Export-Skript für Checkmk: Funktioniert mit Python ab 3.13 und Zertifikatsketten interner CAs.
- HTTP→HTTPS-Weiterleitung: Optional per `FORCE_HTTPS`; ACME-Challenge und `/health` bleiben ausgenommen.
- Haken „alle Standorte“: Benutzer können den Standortfilter auf alle ihre Standorte setzen.
- Audit-Suche: Das Audit-Log lässt sich durchsuchen und filtern.
- AD-Rollen: Manuell vergebene Rollen von AD-Konten bleiben erhalten, solange keine Gruppen zugeordnet sind.
- OpenPlan-Links: Aufträge verweisen auf die zugehörigen OpenPlan-Vorgänge.

## 0.1.0 – 2026-11-22
- Zeitreise: Stand der Verkabelung zu einem beliebigen Zeitpunkt und Vergleich zweier Zeitpunkte.
- LLDP-Bestätigung: Ausgeführte Aufträge werden nach dem Checkmk-Import gegen die gesehenen Nachbarn geprüft.
- Kapazität: Freie und belegte Ports je Standort und Gerät.
- Pfad-Tracer: Ganze Strecke über Patchfelder und Dosen bis zum Endgerät.
- Mobile Ansicht für Techniker: Etikett scannen, Aufträge abhaken.
- Port-Reservierung: Ports für einen Zweck reservieren.
- Arbeitsanweisung als PDF: Auftrag als druckbare Anweisung.
- Kabeletiketten: Etiketten drucken und per QR auflösen.
- Sicherung: Datensicherung und Wiederherstellung in der Verwaltung.
- Verbindungs-Historie und Vier-Augen-Prinzip: Jede Verbindung mit Zeitraum, Änderungen über Aufträge mit Freigabe.
