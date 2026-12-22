"""Change-Log: Vorher/Nachher je Feld bei Änderungen, Objekt-Historie mit Leserechten, Audit-Liste."""
from conftest import login


def _lab(client, admin, code="C1"):
    s = client.post("/api/sites", headers=admin, json={"code": code, "name": "Werk " + code}).json()
    loc = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "room", "name": "Raum"}).json()["id"]
    return s["id"], loc


def _hist(client, h, otype, oid):
    r = client.get(f"/api/changes/{otype}/{oid}", headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def test_device_update_records_before_after(client, admin):
    site, loc = _lab(client, admin)
    d = client.post("/api/devices", headers=admin, json={"hostname": "cl-sw1", "type": "switch", "location_id": loc, "vendor": "Cisco", "note": "alt"}).json()
    assert _hist(client, admin, "device", d["id"]) == []                                  # Anlegen hat keine Feldänderungen
    r = client.put(f"/api/devices/{d['id']}", headers=admin, json={"hostname": "cl-sw1", "type": "switch", "location_id": loc, "vendor": "Cisco", "note": "neu", "status": "planned"})
    assert r.status_code == 200, r.text
    h = _hist(client, admin, "device", d["id"])
    assert len(h) == 1 and h[0]["actor"] and h[0]["action"] == "device.update"
    ch = {c["field"]: c for c in h[0]["changes"]}
    assert set(ch) == {"note", "status"}                                                  # nur Geändertes
    assert ch["note"]["old"] == "alt" and ch["note"]["new"] == "neu" and ch["note"]["label"] == "Notiz"
    assert ch["status"]["old"] == "active" and ch["status"]["new"] == "planned"
    # Speichern ohne Änderung erzeugt keinen Eintrag mit Feldern
    client.put(f"/api/devices/{d['id']}", headers=admin, json={"hostname": "cl-sw1", "type": "switch", "location_id": loc, "vendor": "Cisco", "note": "neu", "status": "planned"})
    assert len(_hist(client, admin, "device", d["id"])) == 1


def test_cable_site_location_wan_and_meta(client, admin):
    site, loc = _lab(client, admin)
    dev = lambda n: client.post("/api/devices", headers=admin, json={"hostname": n, "type": "switch", "location_id": loc}).json()["id"]
    a, b = dev("cl-a"), dev("cl-b")
    pa = client.post(f"/api/devices/{a}/ports", headers=admin, json={"name": "g1"}).json()["id"]
    pb = client.post(f"/api/devices/{b}/ports", headers=admin, json={"name": "g1"}).json()["id"]
    cable = client.put(f"/api/ports/{pa}/cable", headers=admin, json={"port_b_id": pb, "cable_label": "K-1", "cable_type": "cat6"})
    assert cable.status_code in (200, 201), cable.text
    cid = client.get(f"/api/ports/{pa}", headers=admin).json().get("cable", {}).get("id") or client.get("/api/cables", headers=admin).json()[0]["id"]
    r = client.put(f"/api/cables/{cid}", headers=admin, json={"cable_label": "K-1", "cable_type": "cat6", "length_m": 12.5, "color": "blau"})
    assert r.status_code == 200, r.text
    ch = {c["field"]: c for c in _hist(client, admin, "cable", cid)[0]["changes"]}
    assert ch["length_m"]["new"] == "12.5" and ch["length_m"]["old"] is None and ch["color"]["new"] == "blau"
    # Standort
    client.put(f"/api/sites/{site}", headers=admin, json={"code": "C1", "name": "Neuer Name", "address": "Weg 1"})
    ch = {c["field"]: c for c in _hist(client, admin, "site", site)[0]["changes"]}
    assert ch["name"]["old"] == "Werk C1" and ch["name"]["new"] == "Neuer Name" and ch["address"]["new"] == "Weg 1"
    # Tags und Felder
    tid = client.post("/api/tags", headers=admin, json={"name": "Umbau"}).json()["id"]
    client.post("/api/custom-fields", headers=admin, json={"key": "kst", "label": "Kostenstelle"})
    client.put(f"/api/meta/device/{a}", headers=admin, json={"tags": [tid], "fields": {"kst": "4711"}})
    client.put(f"/api/meta/device/{a}", headers=admin, json={"fields": {"kst": "4712"}})
    h = _hist(client, admin, "device", a)
    ch1 = {c["field"]: c for c in h[1]["changes"]}
    assert ch1["tags"]["old"] is None and ch1["tags"]["new"] == "Umbau" and ch1["cf:kst"]["label"] == "Kostenstelle" and ch1["cf:kst"]["new"] == "4711"
    ch0 = {c["field"]: c for c in h[0]["changes"]}
    assert set(ch0) == {"cf:kst"} and ch0["cf:kst"]["old"] == "4711" and ch0["cf:kst"]["new"] == "4712"


def test_bulk_changes_are_logged_and_audit_list_has_changes(client, admin):
    site, loc = _lab(client, admin)
    d = client.post("/api/devices", headers=admin, json={"hostname": "cl-bulk", "type": "switch", "location_id": loc}).json()["id"]
    r = client.post("/api/bulk/devices/apply", headers=admin, json={"ids": [d], "vendor": "HPE", "note": "Welle 2"})
    assert r.status_code == 200, r.text
    h = _hist(client, admin, "device", d)
    assert h[0]["action"] == "device.bulk_update"
    assert {c["field"]: c["new"] for c in h[0]["changes"]} == {"vendor": "HPE", "note": "Welle 2"}
    audit = client.get("/api/audit", params={"entity": "device", "action": "device.bulk_update"}, headers=admin).json()
    assert audit and audit[0]["changes"] and audit[0]["changes"][0]["field"] in ("vendor", "note")


def test_history_respects_read_rights(client, admin):
    a_site, a_loc = _lab(client, admin, "CA")
    b_site, b_loc = _lab(client, admin, "CB")
    d = client.post("/api/devices", headers=admin, json={"hostname": "cl-b1", "type": "switch", "location_id": b_loc}).json()["id"]
    client.put(f"/api/devices/{d}", headers=admin, json={"hostname": "cl-b1", "type": "switch", "location_id": b_loc, "note": "x"})
    client.post("/api/users", headers=admin, json={"username": "cl_a", "password": "Passwort-123", "roles": [], "areas": [], "scopes": [{"role": "admin", "site_id": a_site}]})
    h = login(client, "cl_a", "Passwort-123")
    assert client.get(f"/api/changes/device/{d}", headers=h).status_code == 404                  # fremder Standort
    assert client.get(f"/api/changes/gibtsnicht/{d}", headers=h).status_code == 400
    assert client.get("/api/audit", headers=h).status_code == 403                                  # Audit-Liste bleibt Administratoren vorbehalten
