"""Journal an Geräten/Locations/Kabeln und der erweiterte Gerätekatalog (generische Geräte je Typ, Sicherungen, Siemens)."""
from app.schemas import DEVICE_TYPES


def _device(client, admin):
    s = client.post("/api/sites", headers=admin, json={"code": "J1", "name": "Werk"}).json()
    loc = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "room", "name": "Raum"}).json()["id"]
    d = client.post("/api/devices", headers=admin, json={"hostname": "jdev", "type": "switch", "location_id": loc}).json()["id"]
    return d, loc


def test_journal_device_and_location(client, admin):
    d, loc = _device(client, admin)
    r = client.post("/api/journal", headers=admin, json={"object_type": "device", "object_id": d, "kind": "warning", "comment": "Lüfter laut"})
    assert r.status_code == 201 and r.json()["kind"] == "warning" and r.json()["can_delete"]
    client.post("/api/journal", headers=admin, json={"object_type": "location", "object_id": loc, "comment": "Raum neu gestrichen"})
    got = client.get("/api/journal", headers=admin, params={"object_type": "device", "object_id": d}).json()
    assert got["can_write"] and [e["comment"] for e in got["entries"]] == ["Lüfter laut"]
    assert client.post("/api/journal", headers=admin, json={"object_type": "device", "object_id": d, "kind": "x", "comment": "a"}).status_code == 400
    assert client.post("/api/journal", headers=admin, json={"object_type": "device", "object_id": 9999, "comment": "a"}).status_code == 404
    assert client.post("/api/journal", headers=admin, json={"object_type": "rack", "object_id": 1, "comment": "a"}).status_code == 400
    assert client.post("/api/journal", headers=admin, json={"object_type": "device", "object_id": d, "comment": ""}).status_code == 422
    assert client.delete(f"/api/journal/{r.json()['id']}", headers=admin).status_code == 200
    assert client.get("/api/journal", headers=admin, params={"object_type": "device", "object_id": d}).json()["entries"] == []


def test_every_device_type_has_a_generic_model(client, admin):
    models = client.get("/api/device-models", headers=admin).json()
    have = {m["type"] for m in models}
    assert set(DEVICE_TYPES) <= have, set(DEVICE_TYPES) - have
    assert sum(1 for m in models if m["type"] == "fuse") >= 4
    s7 = next(m for m in models if m["vendor"] == "Siemens" and "1511-1" in m["model"])
    assert s7["type"] == "plc" and s7["port_total"] == 2 and s7["orientation"] == "din_rail"


def test_industrial_templates_have_power_terminals(client, admin):
    ms = {m["model"]: m for m in client.get("/api/device-models", headers=admin).json() if m["vendor"] == "Generisch"}
    fu = ms["Frequenzumrichter (Hutschiene)"]
    assert fu["port_total"] == 9 and {g["prefix"] for g in fu["ports"] if g["medium"] == "Klemme"} == {"Netz L", "PE", "Motor T"}
    assert ms["Netzteil 24 V (Hutschiene)"]["port_total"] == 7
    assert ms["SPS-Steuerung (Hutschiene)"]["port_total"] == 4 and ms["I/O-Modul (Hutschiene)"]["port_total"] == 4


def test_journal_on_cable(client, admin):
    s = client.post("/api/sites", headers=admin, json={"code": "J2", "name": "Werk"}).json()
    loc = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "room", "name": "Raum"}).json()["id"]
    ports = []
    for n in ("a", "b"):
        d = client.post("/api/devices", headers=admin, json={"hostname": f"jc{n}", "type": "switch", "location_id": loc}).json()["id"]
        ports.append(client.post(f"/api/devices/{d}/ports", headers=admin, json={"name": "p1", "medium": "RJ45"}).json()["id"])
    cid = client.put(f"/api/ports/{ports[0]}/cable", headers=admin, json={"port_b_id": ports[1], "cable_label": "JK1"}).json()["cable"]["id"]
    r = client.post("/api/journal", headers=admin, json={"object_type": "cable", "object_id": cid, "kind": "danger", "comment": "Dämpfung zu hoch"})
    assert r.status_code == 201
    got = client.get("/api/journal", headers=admin, params={"object_type": "cable", "object_id": cid}).json()
    assert got["can_write"] and got["entries"][0]["comment"] == "Dämpfung zu hoch"
    lst = client.get("/api/cables", headers=admin).json()
    assert next(c for c in lst if c["id"] == cid)["journal_count"] == 1
