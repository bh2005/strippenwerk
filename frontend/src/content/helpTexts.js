// Kontexthilfe pro Seite (F1 / ?). Schlüssel: Route, optional mit "#tab" für Seiten mit Reitern.
// Englische Fassung in helpTexts.en.js (gleiche Schlüssel); fehlt dort ein Eintrag, erscheint der deutsche Text.
import { lang } from '../i18n.js'
import { T_EN, DEFAULT_EN } from './helpTexts.en.js'

const T = {
  '/dashboard': `<h2>Übersicht</h2>
<p>Hier siehst du auf einen Blick, was im Bestand liegt: Standorte, Racks, Geräte und Ports.</p>
<ul><li><b>Geräte ohne Location</b> sind noch keinem Raum oder Rack zugeordnet – sie fehlen in der Rack-Ansicht.</li>
<li><b>Letzte Importe</b> zeigt, ob ein Import angewendet oder nur als Trockenlauf geprüft wurde.</li></ul>
<p class="help-tip">Neu hier? Lege zuerst Standorte an und importiere dann Geräte (Import).</p>`,

  '/sites': `<h2>Standorte</h2>
<p>Die Ortsstruktur ist hierarchisch: <b>Standort → Gebäude → Etage → Raum → Anlage/Maschine → Rack / Wandgehäuse / Schaltschrank</b>. Jede Ebene darf fehlen.</p>
<ul><li><b>Racks, Wandgehäuse und Schaltschränke</b> nehmen Geräte auf und haben optional eine HE-Teilung. Ein Schaltschrank ohne HE ist für Hutschienen-Geräte gedacht.</li>
<li><b>Anlage/Maschine</b> steht fest (z. B. Presse, Förderband) und kann Schaltschränke enthalten. Geräte können auch direkt in der Maschine liegen.</li>
<li><b>Mobile Maschine</b> (z. B. Lader) liegt am Standort und lässt sich mit „Verlegen“ samt Schaltkasten und Geräten an einen anderen Standort bringen. Die Änderung steht im Audit-Log.</li></ul>
<ul><li>Wähle links einen Standort, rechts erscheint seine Struktur.</li>
<li>Ein <b>Rack</b> braucht die Anzahl Höheneinheiten (HE), damit die Rack-Ansicht sie darstellen kann.</li>
<li>Standorte oder Locations mit Geräten lassen sich nicht löschen.</li>
<li>Locations ankreuzen → <b>Massenänderung</b> (Notiz, Tags, eigene Felder). Filter lassen sich speichern.</li></ul>
<p><b>Assistent: Neuer Standort</b> führt in drei Schritten durch Standort, Struktur und Prüfung. „Mehrere …“ legt z. B. 10 Racks mit Namensmuster <code>Rack {n}</code> auf einmal an. Mit „Struktur-Assistent“ ergänzt du einen vorhandenen Standort.</p>
<p class="help-tip">Beim Import genügt ein Pfad wie <code>SITE-A/Gebäude 1/Raum 2/Rack 3</code> – fehlende Ebenen werden angelegt.</p>`,

  '/admin#ldap': `<h2>AD / LDAP</h2>
<p>Hier schaltest du die <b>Anmeldung über Active Directory</b> ein. Standard ist <b>aus</b>; lokale Konten bleiben immer als Notzugang erhalten.</p>
<ul><li><b>Server</b>: ldaps:// bevorzugen; mehrere Server dienen der Ausfallsicherung.</li>
<li><b>Anmeldung prüfen</b>: entweder direkt als <code>benutzer@domain</code> (Domain eintragen) oder über einen Service-Account mit Benutzerfilter.</li>
<li><b>Rollen</b>: je Rolle eine AD-Gruppe (DN). Die Rollen werden bei jeder Anmeldung neu aus den Gruppen berechnet. Ohne passende Gruppe gilt die „Rolle ohne passende Gruppe“ – leer heißt: kein Zugang.</li>
<li><b>Verbindung testen</b> zeigt Schritt für Schritt, was klappt, und listet die Gruppen des Test-Benutzers – die DNs kannst du direkt übernehmen.</li></ul>
<p class="help-tip">Passwörter von AD-Benutzern werden nie gespeichert und nur im Verzeichnis geändert.</p>`,

  '/admin#mail': `<h2>E-Mail</h2>
<p>SMTP-Zugang für den Versand von Aufträgen und Patchlisten sowie Zuweisungs-Benachrichtigungen. Standard ist <b>aus</b>.</p>
<ul><li><b>Erlaubte Domains</b> begrenzen die Empfänger – empfohlen, damit keine Auftragsdaten an fremde Adressen gehen.</li>
<li>Die <b>öffentliche URL</b> erzeugt die Links in den Mails.</li>
<li>Mit „Testnachricht“ prüfst du die gespeicherten Einstellungen. Jeder Versand steht im Audit-Log.</li></ul>`,

  '/admin#openplan': `<h2>OpenPlan</h2>
<p>Anbindung an die Projektplanung OpenPlan (Standard: <b>aus</b>). Dafür in OpenPlan ein Dienstkonto mit API-Token anlegen (Umfang write, Rolle Bearbeiter) und es im Projekt als Mitglied eintragen.</p>
<ul><li><b>Verbindung testen</b> zeigt das Dienstkonto und die sichtbaren Projekte.</li>
<li><b>Automatisch abgleichen:</b> Jede Statusänderung und jedes Abhaken meldet Status und Fortschritt an die verknüpfte Aufgabe. Ein Ausfall von OpenPlan stört den Patchauftrag nie; „Jetzt abgleichen“ holt es nach.</li>
<li><b>Webhook (optional):</b> OpenPlan meldet Änderungen an der Aufgabe zurück; der Status erscheint am Auftrag. Geheimnis und Adresse stehen auf dieser Seite.</li>
<li><b>Abwesenheiten (optional):</b> übernimmt stündlich die persönlichen Abwesenheiten aus OpenPlan; für sie gilt die Standard-Vertretung aus dem Profil. Der API-Zugang in OpenPlan braucht die Freigabe „Abwesenheiten“.</li></ul>`,

  '/admin#tls': `<h2>Zertifikat (ACME)</h2>
<p>Die App fordert ihr Server-Zertifikat selbst von einer ACME-CA an (z. B. interne step-ca) und erneuert es automatisch.</p>
<ul><li>Trage <b>Directory-URL</b> und <b>Domains</b> ein (Empfehlung: Kurzname, FQDN und IP). Die CA prüft per HTTP-01 – Port 80 muss zur App weitergeleitet werden.</li>
<li>Nutzt die CA eine <b>eigene PKI</b>, die CA-Kette (Root + Intermediate) hinterlegen oder per URL laden und die Fingerabdrücke prüfen.</li>
<li>Der <b>HTTPS-Listener</b> startet, sobald <code>TLS_PORT</code> gesetzt ist; ein erneuertes Zertifikat wird ohne Neustart übernommen.</li></ul>`,

  '/compare': `<h2>Soll/Ist-Abgleich</h2>
<p>Vergleicht die dokumentierte Verkabelung (<b>Soll</b>, auch über Patchfelder und Dosen hinweg) mit den per LLDP/CDP gemeldeten Nachbarn (<b>Ist</b>).</p>
<ul><li><b>stimmt</b> · <b>anderer Port</b> (richtiges Gerät, falscher Port) · <b>anderes Gerät</b> · <b>nicht gesehen</b> (dokumentiert, aber kein Nachbar gemeldet) · <b>nicht dokumentiert</b> (Nachbar gesehen, kein Kabel erfasst).</li>
<li>Bei „nicht gesehen“ steht, seit wann die Verbindung fehlt (ab dem ersten Import ohne sie).</li>
<li>Die Nachbardaten kommen mit dem Checkmk-Import; jeder Import ersetzt die Daten der enthaltenen Geräte. Reine MAC-Adressen (Telefone, Kameras) werden ignoriert.</li>
<li><b>Verbindung übernehmen</b> dokumentiert eine gesehene, aber nicht erfasste Verbindung als vorläufiges Direktkabel; <b>In Bestand übernehmen</b> legt ein unbekanntes Nachbargerät an.</li>
<li>Die Chips filtern; CSV-Export für Berichte.</li></ul>`,

  '/wan': `<h2>WAN-Verbindungen</h2>
<p>Das Leitungsverzeichnis: Verbindungen zwischen Standorten oder ins Internet mit Provider, Leitungs-ID, Technik, Bandbreite und Vertrag.</p>
<ul><li><b>Gegenstelle:</b> ein eigener Standort oder Freitext (z. B. Internet). <b>Ports</b> an Router/Firewall sind optional; ein Port gehört höchstens einer aktiven Verbindung.</li>
<li><b>Änderungen laufen als Auftrag:</b> „In Betrieb nehmen“, „Ändern per Auftrag“ und „Kündigen“ legen einen Patchauftrag an. Der Status bzw. die neuen Werte gelten erst, wenn der Auftrag bestätigt ist.</li>
<li><b>Direkt bearbeiten</b> (Administratoren): zum Erfassen vorhandener Leitungen.</li>
<li>Der Filter „Vertrag läuft in 90 Tagen aus“ zeigt Kündigungs- und Verlängerungstermine; CSV-Export für Auswertungen.</li>
<li>Laufen <b>SIP-Trunks</b> über die Leitung, stehen sie in den Details – beim Kündigen oder Ändern ist dann die Telefonie betroffen.</li>
<li>Sichtbar nur mit Freigabe „WAN“ (Verwaltung → Benutzer → Zusätzliche Bereiche); Administratoren sehen den Bereich immer.</li></ul>`,

  '/telephony': `<h2>Telefonie: SIP-Trunks</h2>
<p>Verzeichnis der SIP-Trunks: Provider, Trunk-Kennung, Registrar, Anbindung (Registrierung oder statisch/IP-Peering), Kanäle, Rufnummernblöcke und Vertrag.</p>
<ul><li><b>SBC:</b> das Gerät, an dem der Trunk ankommt (Typ SBC, Sprach-Gateway, Gateway, Router oder Firewall) – am selben Standort. <b>TK-Anlage:</b> Gerät vom Typ TK-Anlage, z. B. die HiPath. <b>WAN-Leitung:</b> eine Leitung dieses Standorts.</li>
<li><b>Änderungen laufen als Auftrag:</b> „In Betrieb nehmen“, „Ändern per Auftrag“ und „Kündigen“ legen einen Patchauftrag an; Status und neue Werte gelten erst nach der Bestätigung.</li>
<li><b>Direkt bearbeiten</b> (Administratoren): zum Erfassen vorhandener Trunks. Rufnummern je Zeile ein Block, z. B. <code>+49 6181 1234-0…99</code>; die Suche findet auch einzelne Rufnummern.</li>
<li><b>Rufnummernplan</b> (zweiter Reiter): Blöcke mit Präfix und Durchwahlbereich; je Durchwahl frei, reserviert (mit Frist) oder vergeben an Person, Funktion, Sammelruf, Fax oder Sonderanschluss, optional mit Endgerät. „Nächste freie vergeben …“ nimmt die erste freie Durchwahl. Vergeben dürfen Planer und Administratoren des Standorts; Blöcke legen Administratoren an.</li>
<li><b>Telefone</b> (dritter Reiter): alle Telefone mit Dose, Switchport, VLAN, PoE und Durchwahl; Hinweise bei fehlendem PoE oder Voice-VLAN. „+ Telefon am Arbeitsplatz“ öffnet den Arbeitsplatz-Assistenten.</li>
<li>Sichtbar nur mit Freigabe „Telefonie“ (Verwaltung → Benutzer → Zusätzliche Bereiche); Administratoren sehen den Bereich immer.</li></ul>`,

  '/workorders': `<h2>Patchaufträge</h2>
<p>Änderungen an Verkabelung und Geräten laufen als Auftrag: <b>Entwurf → Einreichen → Freigeben → Ausführen → Bestätigen</b>. Erst die Bestätigung ändert den Bestand.</p>
<ul><li>Positionen: Verbindung herstellen, trennen, umstecken sowie <b>Gerät einbauen</b> und <b>Gerät zurückbauen</b>; für WAN-Verbindungen <b>in Betrieb nehmen</b>, <b>ändern</b> und <b>kündigen</b>; <b>Port umkonfigurieren</b> für VLAN/Profil.</li>
<li><b>Belegter Port:</b> Wird ein neuer Patch auf einen belegten Port geplant, fragt die Oberfläche „Alten Patch zurückbauen?“. Bei <b>Ja</b> entsteht automatisch ein <b>Rückbau-Auftrag</b>; der neue Auftrag kann erst starten, wenn der Rückbau bestätigt ist.</li>
<li>Gleiches gilt für <b>belegte Höheneinheiten</b>: Das alte Gerät wird per Rückbau-Auftrag ausgebaut (Kabel getrennt, Status „außer Betrieb“, HE frei).</li>
<li><b>Arbeitsliste:</b> Große Aufträge (z. B. aus der Massenverkabelung) sind eine Liste mit einer Position je Kabel. Fortschritt, Filter und <b>Mehrfachauswahl</b> („Auswahl abhaken“, „Abweichung …“, „Zurücksetzen“) erleichtern die Ausführung; „Arbeitsliste (CSV)“ öffnet sich direkt in Excel.</li>
<li><b>Patchliste aus mehreren Aufträgen:</b> In der Auftragsliste Aufträge ankreuzen und „Patchliste aus Auswahl“ wählen. Die gemeinsame Liste ist nach Ort (Rack/Raum) sortiert – so arbeitet man einen Raum nach dem anderen ab – oder nach Auftrag. Abhaken, CSV-Export und Drucken (mit Kästchen zum Abhaken auf Papier) sind möglich.</li>
<li><b>OpenPlan:</b> Ist die Anbindung eingerichtet, verbindest du einen Auftrag mit einer Aufgabe im OpenPlan-Projektplan (neu anlegen oder vorhandene wählen). Status und Fortschritt wandern automatisch dorthin, in OpenPlan steht die Referenz <code>strippenwerk: PA-…</code> mit Link zurück. In der Auftragsliste überträgt „In OpenPlan …“ mehrere Aufträge auf einmal oder legt ein <b>neues Projekt aus der Vorlage „Einbau Patchfelder / Verkabelung“</b> an.</li>
<li><b>Senden …</b> schickt den Auftrag (oder eine Patchliste) per E-Mail an Benutzer und/oder beliebige Adressen – mit Link, Positionsliste und der Arbeitsliste als CSV-Anhang. Benutzer werden nur angeboten, wenn sie den Auftrag sehen dürfen.</li>
<li><b>Zuweisen …</b> macht einen Benutzer verantwortlich; der Auftrag erscheint bei ihm auf der Übersicht unter „Meine Aufgaben“ (Filter „Mir zugewiesen“ in der Liste). Auf Wunsch kommt eine E-Mail.</li>
<li>Mit Rechten nur für einen Standort siehst du nur die Aufträge deines Standorts.</li></ul>`,

  '/catalog': `<h2>Katalog</h2>
<p>Hier pflegst du, <b>was eingebaut werden darf</b>: Gerätemodelle und Kabelarten.</p>
<ul><li><b>Gerätemodelle</b> sind Vorlagen mit Hersteller, Typ, Höhe und Port-Layout (z. B. 48× RJ45 + 4× SFP+). Die Assistenten erzeugen daraus Ports automatisch.</li>
<li>Für <b>Patchfelder</b> die Portgruppe auf „dual“ stellen: je Port entstehen Vorder- und Rückseite, bereits verknüpft.</li>
<li>Auch Zubehör ohne Ports (USV, Funkuhr, PDU) gehört in den Katalog.</li></ul>
<p class="help-tip">Ein Modell, das schon von Geräten verwendet wird, lässt sich nur deaktivieren, nicht löschen.</p>`,

  '/catalog#models': `<h2>Gerätemodelle</h2>
<p>Vorlagen für Switches, Patchfelder, Zeitserver, PDUs und mehr. Das Port-Layout besteht aus <b>Portgruppen</b>: Präfix (z. B. <code>Gi1/0/</code>), Startnummer, Anzahl und Medium.</p>
<ul><li>Deaktivierte Modelle erscheinen nicht mehr in den Assistenten, bestehende Geräte behalten die Verknüpfung.</li></ul>`,

  '/catalog#cables': `<h2>Kabelarten</h2>
<p>Neben Cat- und LWL-Kabeln sind <b>Strom</b>, <b>Koax (RG58 für NTP/DCF)</b>, <b>seriell/Signal</b> und <b>Telefon-Kupfer</b> mitgeliefert. Eigene Arten legst du frei an.</p>
<ul><li>Das <b>Zählfeld</b> (Fasern, Adern oder Paare) erscheint beim Erfassen eines Kabels dieser Art.</li>
<li>Der <b>Name</b> lässt sich nicht ändern, weil bestehende Kabel darauf verweisen. Nicht mehr benötigte Arten werden deaktiviert.</li>
<li>Nur Administratoren pflegen Kabelarten.</li></ul>`,

  '/devices': `<h2>Geräte</h2>
<p>Alle Geräte mit Ports: Switches, Router, Firewalls, Access Points, Server, Patchfelder und Dosen.</p>
<ul><li>Filter nach Suchtext, Typ, Status, Quelle und Standort sind kombinierbar.</li>
<li><b>Quelle</b> zeigt, woher das Gerät kommt (manuell, CSV, Checkmk, OpenPlan …).</li>
<li>Klick auf einen Hostnamen öffnet Details und Ports.</li>
<li><b>Aus OpenPlan …</b> übernimmt Geräte aus einem Geräte-Rollout in OpenPlan als „geplant“ (wenn die Anbindung aktiv ist).</li></ul>
<h3>Auf der Geräteseite</h3>
<ul><li><b>Wartung und Prüfung</b>: Prüfpläne, Protokolle, Mängel und Wartungsverträge.</li>
<li><b>Bilder und Dokumente</b>: Fotos (am Handy direkt mit der Kamera) und Unterlagen.</li>
<li>Ports ankreuzen → <b>Massenänderung</b> (Medium, Geschwindigkeit, PoE, Beschreibung).</li>
<li><b>Module</b> (SFP, Linecards), <b>Tags und Felder</b>, <b>PoE-Budget</b> bei Switches und der Live-Status aus Checkmk.</li></ul>`,

  '/racks': `<h2>Racks</h2>
<p>Schrankansicht mit Höheneinheiten (HE). Die HE 1 ist unten.</p>
<ul><li>Geräte mit HE-Position werden an ihrer Stelle gezeigt, mehrhöhige Geräte über mehrere HE.</li>
<li>Geräte im Rack ohne HE-Position stehen darunter in der Liste „Ohne Position“.</li>
<li><b>Klick auf ein Gerät</b> öffnet rechts die <b>Portbelegung</b>: je Port, womit er verbunden ist (Gerät:Port, Kabelnummer, Kabelart) oder „frei“. Mit dem Filter siehst du nur belegte oder freie Ports.</li>
<li><b>Klick auf einen freien Platz</b> fragt, ob dort ein neues Gerät platziert werden soll – der Assistent startet mit Rack und HE vorbelegt. Auch Platzhalter (Kabelführung, Blindblende, Fachboden) lassen sich so einplanen.</li>
<li>Graue Balken sind Platzhalter, orange Geräte sind nur „geplant“, rote Balken PDUs.</li>
<li><b>Vorderseite / Rückseite:</b> Oben rechts schaltest du die Ansicht um. Geräte sind <i>vorne</i>, <i>hinten</i> oder <i>durchgehend</i> (beide Seiten) montiert – ein Gerät nur vorne und eines nur hinten dürfen sich dieselbe HE teilen.</li>
<li><b>Hochkant-Geräte</b> (z. B. PDU, senkrechte Kabelführung) sitzen in den schmalen <b>Seitenkanälen links und rechts</b> und belegen keine 19-Zoll-HE. Ein Klick in den Kanal platziert eines; links/rechts gelten aus Sicht der gerade gezeigten Ansicht.</li></ul>
<p class="help-tip">Ist die gewählte HE belegt, fragt der Assistent, ob das alte Gerät zurückgebaut werden soll. Per Patchauftrag wird dafür automatisch ein Rückbau-Auftrag angelegt.</p>`,

  '/import': `<h2>Import</h2>
<p>Geräte und Ports lassen sich aus CSV, JSON oder Checkmk einlesen. Der Import ändert nur Geräte und Ports, nie Verbindungen.</p>
<ul><li><b>Trockenlauf</b> berechnet alles und zeigt das Ergebnis, ohne zu speichern.</li>
<li><b>Atomar</b>: bei einem Fehler wird nichts gespeichert.</li>
<li>Wiederholte Importe sind sicher: Geräte werden über Hostname oder Quell-ID wiedererkannt. Leere Felder überschreiben nichts, fehlende Ports werden nicht gelöscht.</li></ul>`,
  '/import#csv': `<h2>CSV-Import</h2>
<p>Datei wählen, Spalten zuordnen, Trockenlauf prüfen, dann importieren. Die Zuordnung wird vorgeschlagen; passe sie bei Bedarf an.</p>
<ul><li><b>Geräte</b>: Pflichtfeld Hostname.</li><li><b>Ports</b>: Pflichtfelder Hostname und Port.</li></ul>`,
  '/import#json': `<h2>JSON-Import</h2>
<p>Dasselbe Format nutzt die API (<code>POST /api/import/json</code>) für Skripte. Ein Beispiel steht unter dem Eingabefeld.</p>`,
  '/import#checkmk': `<h2>Checkmk-Import</h2>
<p>Das Skript <code>tools/checkmk_export.py</code> liest das HW/SW-Inventar aus Checkmk und sendet es an die API. Dafür brauchst du einen API-Zugang mit Schreibrecht (Verwaltung → API-Zugänge).</p>`,

  '/admin': `<h2>Verwaltung</h2>
<p>Benutzer, API-Zugänge und Audit-Log. Nur für Administratoren.</p>`,
  '/admin#users': `<h2>Benutzer und Rechte</h2>
<ul><li>Rollen sind kombinierbar: Administrator, Planer, Freigeber, Techniker, Betrachter.</li>
<li><b>Globale Rollen</b> gelten für alle Standorte; wer eine hat, sieht alles.</li>
<li><b>Rechte pro Standort</b>: eine Rolle nur für einen Standort (mehrere Zeilen = mehrere Standorte). Wer <i>keine</i> globale Rolle hat, sieht nur diese Standorte – samt Locations, Geräten, Kabeln und Aufträgen.</li>
<li>Ein <b>Bereichs-Administrator</b> (Rolle Administrator an einem Standort) verwaltet Stammdaten und Benutzer seines Standorts, aber keine API-Zugänge, AD, Zertifikat, Katalog oder Import. Benutzer, die auch zu anderen Standorten gehören, sperrt oder löscht er nicht.</li>
<li>Bei AD-Benutzern kommen Rollen und Standort-Rechte aus den AD-Gruppen (Reiter „AD / LDAP“); sie werden bei jeder Anmeldung neu gesetzt.</li>
<li>„Abwesenheit“ trägt für einen Benutzer eine Abwesenheit mit Vertretung ein (Administratoren).</li>
<li>„Sitzungen beenden“ meldet den Benutzer überall ab.</li>
<li>Der letzte aktive Administrator kann nicht entfernt oder entzogen werden.</li></ul>`,
  '/admin#tokens': `<h2>API-Zugänge</h2>
<p>Tokens für Skripte und Integrationen (z. B. Checkmk, OpenPlan). Der Klartext wird <b>nur einmal</b> bei der Erstellung angezeigt.</p>
<ul><li><b>read</b>: nur lesen. <b>write</b>: lesen und schreiben (Import).</li></ul>`,
  '/admin#audit': `<h2>Audit-Log</h2>
<p>Wer hat wann was geändert: Anmeldungen, Stammdaten, Importe, Benutzer- und Token-Verwaltung.</p>`,

  '/inspections': `<h2>Prüffristen</h2>
<p>Alle Wartungen und Prüfungen der Geräte, die du siehst. Zwei Ansichten: <b>Fristen</b> (Prüfpläne) und <b>Mängel</b>.</p>
<h3>Fristen</h3>
<table><tr><th>Status</th><th>Bedeutung</th></tr>
<tr><td>überfällig</td><td>Fälligkeit liegt vor heute</td></tr>
<tr><td>noch nie geprüft</td><td>keine Prüfung und kein erster Termin</td></tr>
<tr><td>bald fällig</td><td>innerhalb der Erinnerungsfrist</td></tr>
<tr><td>in Ordnung</td><td>später fällig</td></tr>
<tr><td>abgeschaltet</td><td>Plan inaktiv, keine Erinnerung</td></tr></table>
<p>Prüfpläne legst du auf der <b>Geräteseite</b> im Block <b>Wartung und Prüfung</b> an und trägst dort die Prüfungen ein.</p>
<h3>Mängel</h3>
<ul><li>Bei einer Prüfung mit Mängeln wird <b>jede Zeile</b> der Beschreibung ein eigener Mangel, mit Frist und Verantwortlichem.</li>
<li>„Mängel offen“ endet erst, wenn alle als <b>behoben</b> eingetragen sind. Eine spätere Prüfung ohne Mängel schließt nichts von selbst.</li></ul>
<h3>Downtime</h3>
<p><b>Downtime in Checkmk</b> am Prüfplan (Geräteseite) setzt für den Wartungstermin eine Host-Downtime.</p>
<p class="help-tip">Montags geht eine Mail mit fälligen Prüfungen und offenen Mängeln an die Administratoren des Standorts.</p>`,

  '/contracts': `<h2>Wartungsverträge</h2>
<p>Welche Firma wartet was, bis wann läuft der Vertrag, und bis wann muss gekündigt werden?</p>
<ul><li><b>+ Vertrag</b>: Standort oder standortübergreifend, Firma, Laufzeit, Verlängerung und Kündigungsfrist in Monaten. Leeres Ende = unbefristet.</li>
<li>Der <b>Kündigungstermin</b> wird über alle Verlängerungen weitergerechnet; angezeigt ist immer der nächste.</li>
<li>Zeile anklicken: <b>abgedeckte Geräte</b> zuordnen und Unterlagen unter <b>Bilder und Dokumente</b> ablegen.</li>
<li><b>Geräte ohne gültigen Vertrag</b> (unten): stehen nur in Verträgen, die nicht mehr laufen.</li></ul>
<table><tr><th>Status</th><th>Bedeutung</th></tr>
<tr><td>Kündigungstermin naht</td><td>innerhalb der Erinnerungsfrist (Standard 90 Tage)</td></tr>
<tr><td>läuft aus</td><td>endet bald und verlängert sich nicht</td></tr>
<tr><td>abgelaufen</td><td>Laufzeit ist vorbei</td></tr></table>
<p>Pflegen dürfen Administratoren des Standorts; nur Administratoren sehen die Kosten.</p>
<p class="help-tip">Ein Prüfplan kann unter einem Vertrag laufen (Feld „Läuft unter Vertrag“ auf der Geräteseite).</p>`,

  '/energy': `<h2>Energie</h2>
<p>Einspeisungen, Transformatoren, Verteiler, USV, Sicherungen und Starkstromkabel.</p>
<ul><li>Die Ansichten sind <b>lesend</b>: geändert wird über Geräte, Kabel und Patchaufträge.</li>
<li>Nennleistung und geplante Last pflegst du am Gerät. Die Last eines Abgangs zählt beim speisenden Gerät.</li>
<li>Die Speiserichtung folgt Gerätetyp und Kabeln oder wird je Kabel ausdrücklich festgelegt („Speist“).</li>
<li>Bei Redundanz zeigt die N-1-Prüfung die Last, wenn eine Einspeisung ausfällt.</li>
<li><b>Je Phase</b>: Lasten L1–L3 am Gerät ergeben die Auslastung je Außenleiter (≈ = teils gleichmäßig geschätzt).</li>
<li><b>Selektivität</b>: Grobprüfung aus Bemessungsstrom und Charakteristik; bei gG/gG gilt das Verhältnis 1,6. Kein Nachweis.</li></ul>
<p class="help-tip">Ändern darf nur, wer die Freigabe für den Bereich Energie hat.</p>`,

  '/ot': `<h2>OT / Anlagennetz</h2>
<p>Steuerungen, Bedienpanels, I/O-Module, Antriebe und Industrie-Verkabelung (PROFINET, PROFIBUS).</p>
<ul><li>Die Ansichten sind <b>lesend</b>; geändert wird über Geräte, Kabel und Patchaufträge.</li></ul>
<p class="help-tip">Ändern darf nur, wer die Freigabe für den Bereich OT hat.</p>`,

  '/building': `<h2>Gebäudetechnik</h2>
<p>Geräte und Verkabelung der Gebäudetechnik mit Suche, Filtern und CSV-Export.</p>
<p class="help-tip">Die Ansicht ist lesend. Ändern darf nur, wer die Freigabe für diesen Bereich hat.</p>`,

  '/security': `<h2>Sicherheitstechnik</h2>
<p>Brandmelde- und Einbruchmeldeanlagen, Zutritt und Video mit Suche, Filtern und CSV-Export.</p>
<p>Wiederkehrende Prüfungen (z. B. der BMA) führst du als Prüfplan auf der Geräteseite; die Übersicht steht unter <b>Prüffristen</b>.</p>
<p class="help-tip">Ändern darf nur, wer die Freigabe für diesen Bereich hat.</p>`,

  '/labels': `<h2>Kabeletiketten</h2>
<p>Etiketten für die Kabel eines Auftrags oder einer Auswahl, mit QR-Code.</p>
<ul><li><b>Startposition</b>: angebrochene Etikettenbögen weiterverwenden.</li>
<li>Im Druckdialog <b>„Tatsächliche Größe“ bzw. 100 %</b> und keine Ränder wählen.</li>
<li>Positionen ohne Kabelnummer bekommen keinen QR-Code; die Nummer wird im Auftrag vergeben.</li></ul>
<p class="help-tip">Der QR-Code führt beim Scannen direkt zum Kabel.</p>`,

  '/reservations': `<h2>Reservierungen</h2>
<h3>Ports</h3>
<p>Reservierte Ports gelten in den Assistenten nicht als frei; wer sie verwenden will, bekommt eine Rückfrage. Reservieren: auf der Geräteseite Ports ankreuzen → „Reservieren“.</p>
<h3>Höheneinheiten</h3>
<p>HE für ein Projekt freihalten; beim Einbau eines Geräts kommt eine Rückfrage.</p>
<p class="help-tip">Abgelaufene Reservierungen blockieren nichts mehr; entfernen kannst du sie unter „Aufräumen“.</p>`,

  '/bundles': `<h2>Kabelbündel</h2>
<p>Fasst zusammengehörige Kabel unter einem Namen zusammen, z. B. einen Trunk mit 24 Kabeln oder ein Leerrohr.</p>
<ul><li>Kabel ordnest du hier, in der Massenverkabelung oder in der Kabelliste zu (Filter „Bündel“).</li></ul>`,

  '/cablelist': `<h2>Kabelliste</h2>
<p>Zeigt Bündel und fest verlegte Kabel (beide Enden an Patchfeld oder Dose). Patchkabel zu aktiven Geräten nur mit „alle Kabel“.</p>
<ul><li>Filtern, als gespeicherten Filter sichern, <b>CSV exportieren</b>.</li>
<li>Zeilen ankreuzen → <b>Massenänderung</b> (mit Vorschau und Rückgängig).</li>
<li>Das <b>Journal</b> eines Kabels enthält Einträge, Bilder und Dokumente.</li></ul>`,

  '/capacity': `<h2>Kapazität</h2>
<p>Freie Ports und Höheneinheiten je Standort und Rack, Engpässe zuerst.</p>
<ul><li>Bei Patchfeldern und Dosen zählt nur die Vorderseite.</li>
<li>HE: „belegt“ = mindestens eine Seite, „frei“ = vorne und hinten; „Block“ = größter zusammenhängender freier Bereich.</li>
<li><b>PoE-Budget je Switch</b>: Budget, geplante Summe, aktueller Verbrauch aus Checkmk und Warnstufe.</li>
<li><b>Energie (kVA)</b>: Last gegen Nennleistung.</li></ul>`,

  '/cleanup': `<h2>Aufräumen</h2>
<p>Stellen im Bestand, die nachgepflegt oder bereinigt werden sollten:</p>
<ul><li>vorläufige Kabel aus dem Soll/Ist-Abgleich</li>
<li>Verbindungen, die LLDP nicht sieht (oft eine tote Patchung)</li>
<li>abgelaufene Reservierungen</li>
<li>liegengebliebene Patchaufträge</li>
<li>geplante Geräte ohne Auftrag</li></ul>
<p class="help-tip">Globale Administratoren bekommen montags eine Zusammenfassung per E-Mail (abbestellbar im Profil).</p>`,

  '/timetravel': `<h2>Zeitreise</h2>
<p>Welche Kabel steckten wann zwischen welchen Ports? Zwei Zeitpunkte lassen sich vergleichen (neu, entfernt, umgesteckt).</p>
<p>Grundlage ist die Verbindungs-Historie mit den Namen von damals. Orte und Patchfeld-Gegenseiten zeigen den heutigen Stand.</p>`,

  '/vlans': `<h2>VLANs &amp; Portprofile</h2>
<p><b>Nur Dokumentation</b> – Strippenwerk konfiguriert keine Switches.</p>
<ul><li><b>VLAN-Katalog</b> und <b>Portprofile</b> (z. B. „Büro-PC“: Access 10 + Voice 30).</li>
<li>Am Port legst du VLAN oder Profil auf der Geräteseite fest.</li>
<li>Ein geändertes Profil ändert keine Ports; umkonfiguriert wird über einen Auftrag.</li></ul>`,

  '/reports': `<h2>Berichte</h2>
<p>Eine <b>Berichtsvorlage</b> speichert Datenart, Filter, Spalten in fester Reihenfolge und Format (CSV oder PDF).</p>
<ul><li><b>Testlauf</b> erzeugt die Datei, ohne zu speichern.</li>
<li>Die Datei entsteht mit den Rechten des Aufrufenden.</li>
<li><b>Versand per E-Mail</b>: täglich, wöchentlich oder monatlich, bis zu 20 Empfänger; er läuft mit den Rechten des Eigentümers.</li></ul>
<p class="help-tip">Ein neu gesetzter Zeitplan holt keinen verpassten Termin nach.</p>`,

  '/ansprechpartner': `<h2>Ansprechpartner</h2>
<p>Alle Zuständigen für Standorte, Räume/Racks und WAN-Leitungen in einer Tabelle.</p>
<ul><li>● markiert Benutzer mit Standort-Rolle, die übrigen stammen aus dem Kontaktverzeichnis.</li>
<li>Filter nach Freitext, Standort, Rolle, Objektart und Herkunft; <b>CSV exportieren</b>.</li></ul>
<p class="help-tip">Kontakte pflegst du unter Verwaltung → Kontakte und hängst sie am Objekt im Block „Kontakte“ an.</p>`,

  '/admin#backup': `<h2>Sicherung</h2>
<p>Tägliche und manuelle Sicherungen inklusive Dateiablage, Wiederherstellung.</p>
<ul><li><b>Externe Ziele</b>: Verzeichnis (NAS), S3 oder WebDAV, optional mit AES-256 verschlüsselt. <b>Testen</b> prüft den Zugriff.</li>
<li>Die Aufbewahrung je Ziel löscht nur alte automatische Sicherungen.</li></ul>
<p class="help-tip">Die Passphrase außerhalb von Strippenwerk aufbewahren – ohne sie ist eine verschlüsselte Sicherung nicht lesbar.</p>`,

  '/admin#checkmk': `<h2>Checkmk</h2>
<p>Verbindung zu Checkmk für Live-Status, PoE-Verbrauch, Umgebungssensoren und das Anlegen von Hosts.</p>
<p class="help-tip">Strippenwerk aktiviert nie in Checkmk: Neue Hosts bleiben als ausstehende Änderung stehen.</p>`,

  '/admin#meta': `<h2>Tags &amp; Felder</h2>
<p>Farbige Tags und eigene Felder (Text, Zahl, Ja/Nein, Datum, Auswahl) für Geräte, Locations, Kabel, Standorte, WAN und Aufträge.</p>
<ul><li><b>Pflichtfeld</b> und <b>Standardwert</b> sind möglich.</li>
<li>Die Tag-Zeile zeigt, an welchen Objekten ein Tag verwendet wird.</li></ul>`,

  '/admin#contacts': `<h2>Kontakte</h2>
<p>Verzeichnis für Firmen und Personen. Ein Kontakt wird einmal angelegt und kann mit einer Rolle an vielen Objekten hängen.</p>
<p>Inaktive Kontakte bleiben erhalten, erscheinen aber in keiner Auswahl.</p>`,

  '/admin#releases': `<h2>Releases</h2><p>Die Änderungen je Version, neueste zuerst.</p>`,

  '/handbuch': `<h2>Handbuch</h2><p>Das Handbuch beschreibt alle Funktionen ausführlich. Über das Inhaltsverzeichnis springst du zu den Abschnitten.</p>`,
}

const DEFAULT = '<h2>Hilfe</h2><p>Für diese Seite gibt es keinen eigenen Hilfetext. Das Handbuch erklärt alle Funktionen.</p>'

export function getHelp(path, ctx = '') {
  const base = path.startsWith('/devices/') ? '/devices' : path.startsWith('/workorders/') ? '/workorders' : path === '/patchlist' ? '/workorders' : path
  const keys = [ctx && `${base}#${ctx}`, base].filter(Boolean)
  if (lang.value === 'en') {
    for (const k of keys) if (T_EN[k]) return T_EN[k]
    for (const k of keys) if (T[k]) return T[k]
    return DEFAULT_EN
  }
  for (const k of keys) if (T[k]) return T[k]
  return DEFAULT
}
