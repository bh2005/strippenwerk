"""Lesefilter ohne LAN-Freigabe: temporäre Sichten, die die Tabellen für die Dauer einer Verbindung überdecken.

Switches, Router und Firewalls bleiben mit Name, Typ, Standort, Rack-Position und Stromanschlüssen sichtbar. Verborgen werden IP, Seriennummer,
Notiz, die Konfiguration ihrer Datenports und das Ziel jedes Datenkabels an diesen Ports: Der Port zeigt nur noch „belegt“, die Gegenstelle ist
der Platzhalter „LAN (verborgen)“ (Geräte- und Port-ID -1).
Ebenso behandelt werden Glasfaser-Verbindungen zwischen zwei Patchfeldern (Backbone-Strecken). Weil der Filter in der Datenbankschicht sitzt, gilt er für Listen, Suche, Racks,
Pfade und Exporte gleichermaßen. Nur für lesende Anfragen; Änderungen sperren die Trigger der Migration 0054."""
from __future__ import annotations

import sqlite3

LAN_TYPES = ("switch", "router", "firewall")
POWER_MEDIA = ("C13", "C14", "Schuko", "Klemme")
FIBER_MEDIA = ("LWL", "SFP", "SFP+", "SFP28", "QSFP")
HIDDEN_ID = -1
HIDDEN_NAME = "LAN (verborgen)"

_LAN = ",".join(f"'{t}'" for t in LAN_TYPES)
_POWER = ",".join(f"'{m}'" for m in POWER_MEDIA)
# Datenports der Netzwerkgeräte
_PORTS = f"(SELECT p.id FROM main.ports p JOIN main.devices d ON d.id = p.device_id WHERE d.type IN ({_LAN}) AND p.medium NOT IN ({_POWER}))"

# Backbone: Glasfaser (Kabelart oder Portmedium) zwischen zwei Patchfeldern
_FIBER = ",".join(f"'{m}'" for m in FIBER_MEDIA)
_PANEL = "(SELECT p.id FROM main.ports p JOIN main.devices d ON d.id = p.device_id WHERE d.type = 'patchpanel')"
_FIBER_PANEL = f"(SELECT p.id FROM main.ports p JOIN main.devices d ON d.id = p.device_id WHERE d.type = 'patchpanel' AND p.medium IN ({_FIBER}))"
_TRUNK = (f"(port_a_id IN {_PANEL} AND port_b_id IN {_PANEL} AND (cable_type IN (SELECT name FROM main.cable_types WHERE category = 'fiber') "
          f"OR port_a_id IN {_FIBER_PANEL} OR port_b_id IN {_FIBER_PANEL}))")
# Bedingung auf eine Zeile mit port_a_id, port_b_id, cable_type: Verbindung ist ohne LAN-Freigabe verborgen
_HIDDEN = f"(port_a_id IN {_PORTS} OR port_b_id IN {_PORTS} OR {_TRUNK})"


def _columns(c: sqlite3.Connection, table: str) -> list[tuple[str, bool]]:
    """(Spalte, NOT NULL) in Tabellenreihenfolge – so bleibt der Filter bei neuen Spalten gültig."""
    return [(r[1], bool(r[3])) for r in c.execute(f"PRAGMA main.table_info({table})")]


def _select(cols, overrides: dict) -> str:
    return ", ".join(f"{overrides[n]} AS {n}" if n in overrides else n for n, _ in cols)


def _placeholder(cols, values: dict) -> str:
    return ", ".join(values.get(n, "''" if notnull else "NULL") for n, notnull in cols)


def apply(c: sqlite3.Connection) -> None:
    dev = _columns(c, "devices")
    lan = f"type IN ({_LAN})"
    masked = {n: f"CASE WHEN {lan} THEN '' ELSE {n} END" for n in ("serial", "mgmt_ip", "note", "ext_id", "openplan_ref", "former_hostname", "planned_hostname")}
    c.execute(f"CREATE TEMP VIEW devices AS SELECT {_select(dev, masked)} FROM main.devices UNION ALL SELECT " + _placeholder(dev, {
        "id": str(HIDDEN_ID), "hostname": f"'{HIDDEN_NAME}'", "type": "'other'", "status": "'active'", "source": "'manual'", "height_u": "1",
        "mount_side": "'both'", "orientation": "'horizontal'", "created_at": "0", "updated_at": "0"}))

    ports = _columns(c, "ports")
    hide = f"id IN {_PORTS}"
    masked = {n: f"CASE WHEN {hide} THEN '' ELSE {n} END" for n in ("description", "admin_status", "oper_status", "ext_id", "port_mode", "allowed_vids")}
    masked.update({n: f"CASE WHEN {hide} THEN NULL ELSE {n} END" for n in ("speed_mbps", "access_vid", "voice_vid", "native_vid", "profile_id")})
    c.execute(f"CREATE TEMP VIEW ports AS SELECT {_select(ports, masked)} FROM main.ports UNION ALL SELECT " + _placeholder(ports, {
        "id": str(HIDDEN_ID), "device_id": str(HIDDEN_ID), "name": "''", "medium": "'RJ45'"}))

    # Kabel: ohne Netzwerk-Datenport unverändert; sonst je Ende eine Zeile "dieses Ende -> verborgen" (ID ohne Bezug zum Gegenstück)
    cab = _columns(c, "cables")
    parts = [f"SELECT {_select(cab, {})} FROM main.cables WHERE NOT COALESCE({_HIDDEN}, 0)"]
    for end in ("port_a_id", "port_b_id"):
        values = {"id": f"-{end}", "port_a_id": end, "port_b_id": str(HIDDEN_ID), "cable_type": "'other'", "provisional": "0", "created_at": "0", "updated_at": "0"}
        row = ", ".join(f"{values[n]} AS {n}" if n in values else (f"'' AS {n}" if notnull else f"NULL AS {n}") for n, notnull in cab)
        parts.append(f"SELECT {row} FROM main.cables WHERE {_HIDDEN}")
    c.execute("CREATE TEMP VIEW cables AS " + " UNION ALL ".join(parts))

    c.execute(f"""CREATE TEMP VIEW workitems AS SELECT * FROM main.workitems WHERE COALESCE(port_a_id, 0) NOT IN {_PORTS}
                  AND COALESCE(port_b_id, 0) NOT IN {_PORTS} AND COALESCE(old_port_b_id, 0) NOT IN {_PORTS} AND NOT COALESCE({_TRUNK}, 0)""")
    # Bündel, die eine verborgene Verbindung enthalten, verraten sie über Name und Endpunkte
    c.execute(f"""CREATE TEMP VIEW cable_bundles AS SELECT * FROM main.cable_bundles
                  WHERE id NOT IN (SELECT bundle_id FROM main.cables WHERE bundle_id IS NOT NULL AND {_HIDDEN})""")
    c.execute(f"""CREATE TEMP VIEW journal_entries AS SELECT * FROM main.journal_entries j
                  WHERE NOT (j.object_type = 'device' AND j.object_id IN (SELECT id FROM main.devices WHERE type IN ({_LAN})))
                    AND NOT (j.object_type = 'cable' AND j.object_id IN (SELECT id FROM main.cables WHERE {_HIDDEN}))""")
    for table in ("observations", "vlan_observations", "link_seen", "cable_history", "port_config_history"):
        c.execute(f"CREATE TEMP VIEW {table} AS SELECT * FROM main.{table} WHERE 0")
