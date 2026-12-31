"""Gespeicherte Filter und Tag-Filter in Geräte- und Kabelliste."""
from conftest import login, make_user


def _two_devices(client, admin):
    s = client.post("/api/sites", headers=admin, json={"code": "F1", "name": "Werk"}).json()
    loc = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "room", "name": "Raum"}).json()["id"]
    a = client.post("/api/devices", headers=admin, json={"hostname": "fa", "type": "switch", "location_id": loc}).json()["id"]
    b = client.post("/api/devices", headers=admin, json={"hostname": "fb", "type": "switch", "location_id": loc}).json()["id"]
    return a, b


def test_device_list_filters_by_tag(client, admin):
    a, b = _two_devices(client, admin)
    tid = client.post("/api/tags", headers=admin, json={"name": "Wichtig"}).json()["id"]
    client.put(f"/api/meta/device/{a}", headers=admin, json={"tags": [tid]})
    all_ = client.get("/api/devices", headers=admin).json()
    assert all_["total"] == 2
    got = client.get("/api/devices", headers=admin, params={"tag": tid}).json()
    assert [d["hostname"] for d in got["items"]] == ["fa"] and got["total"] == 1
    assert client.get("/api/devices", headers=admin, params={"tag": 999}).json()["total"] == 0


def test_cable_list_filters_by_tag(client, admin):
    a, b = _two_devices(client, admin)
    pa = client.post(f"/api/devices/{a}/ports", headers=admin, json={"name": "1", "medium": "RJ45"}).json()
    pb = client.post(f"/api/devices/{b}/ports", headers=admin, json={"name": "1", "medium": "RJ45"}).json()
    c = client.put(f"/api/ports/{pa['id']}/cable", headers=admin, json={"port_b_id": pb["id"], "cable_label": "K1"})
    assert c.status_code == 200, c.text
    cid = c.json()["cable"]["id"]
    tid = client.post("/api/tags", headers=admin, json={"name": "Trasse A"}).json()["id"]
    assert len(client.get("/api/cables", headers=admin, params={"tag": tid, "fixed": False}).json()) == 0
    client.put(f"/api/meta/cable/{cid}", headers=admin, json={"tags": [tid]})
    got = client.get("/api/cables", headers=admin, params={"tag": tid, "fixed": False}).json()
    assert [x["id"] for x in got] == [cid]


def test_saved_filter_lifecycle(client, admin):
    body = {"view": "devices", "name": "Switches Werk", "params": {"type": "switch", "q": "", "site_id": 3, "grouped": False}}
    r = client.post("/api/saved-filters", headers=admin, json=body)
    assert r.status_code == 201
    assert r.json()["params"] == {"type": "switch", "site_id": 3} and r.json()["mine"] and r.json()["can_delete"]    # leere Werte entfallen
    again = client.post("/api/saved-filters", headers=admin, json={**body, "params": {"type": "router"}}).json()
    assert again["id"] == r.json()["id"] and again["params"] == {"type": "router"}                                    # gleicher Name überschreibt
    lst = client.get("/api/saved-filters", headers=admin, params={"view": "devices"}).json()
    assert [f["name"] for f in lst] == ["Switches Werk"]
    assert client.get("/api/saved-filters", headers=admin, params={"view": "cables"}).json() == []
    assert client.delete(f"/api/saved-filters/{r.json()['id']}", headers=admin).status_code == 200
    assert client.delete(f"/api/saved-filters/{r.json()['id']}", headers=admin).status_code == 404


def test_saved_filter_validation(client, admin):
    ok = {"view": "devices", "name": "x", "params": {}}
    assert client.post("/api/saved-filters", headers=admin, json={**ok, "view": "gibtsnicht"}).status_code == 400
    assert client.post("/api/saved-filters", headers=admin, json={**ok, "name": "  "}).status_code == 400
    assert client.post("/api/saved-filters", headers=admin, json={**ok, "params": {"a": [1]}}).status_code == 400
    assert client.post("/api/saved-filters", headers=admin, json={**ok, "params": {"a": "x" * 3000}}).status_code == 400
    assert client.get("/api/saved-filters", headers=admin, params={"view": "gibtsnicht"}).status_code == 400


def test_saved_filter_sharing_and_privacy(client, admin):
    make_user(client, admin, "anna", ("viewer",), "Passwort-123")
    make_user(client, admin, "bert", ("viewer",), "Passwort-123")
    anna, bert = login(client, "anna", "Passwort-123"), login(client, "bert", "Passwort-123")
    mine = client.post("/api/saved-filters", headers=anna, json={"view": "devices", "name": "Annas", "params": {"type": "ap"}}).json()
    assert client.post("/api/saved-filters", headers=anna, json={"view": "devices", "name": "Alle", "params": {}, "shared": True}).status_code == 403
    shared = client.post("/api/saved-filters", headers=admin, json={"view": "devices", "name": "Für alle", "params": {"status": "active"}, "shared": True}).json()
    assert [f["name"] for f in client.get("/api/saved-filters", headers=bert, params={"view": "devices"}).json()] == ["Für alle"]      # Bert sieht Annas nicht
    assert {f["name"] for f in client.get("/api/saved-filters", headers=anna, params={"view": "devices"}).json()} == {"Annas", "Für alle"}
    assert client.delete(f"/api/saved-filters/{mine['id']}", headers=bert).status_code == 404                                         # fremder persönlicher Filter
    assert client.delete(f"/api/saved-filters/{shared['id']}", headers=bert).status_code == 403                                       # freigegeben, aber nicht seiner
    assert client.delete(f"/api/saved-filters/{shared['id']}", headers=admin).status_code == 200
    assert client.delete(f"/api/saved-filters/{mine['id']}", headers=anna).status_code == 200


def test_saved_filters_for_energy_ot_building_security(client, admin):
    for view in ("energy", "ot", "building", "security"):
        r = client.post("/api/saved-filters", headers=admin, json={"view": view, "name": f"Mein {view}", "params": {"tab": "cables", "q": "KNX", "site_id": 1, "type": ""}})
        assert r.status_code == 201, r.text
        lst = client.get("/api/saved-filters", params={"view": view}, headers=admin).json()
        assert [f["name"] for f in lst] == [f"Mein {view}"] and lst[0]["params"] == {"tab": "cables", "q": "KNX", "site_id": 1}   # leerer Typ entfällt
    assert client.get("/api/saved-filters", params={"view": "energy"}, headers=admin).json()[0]["name"] == "Mein energy"          # Ansichten getrennt
    assert client.get("/api/saved-filters", params={"view": "telefon"}, headers=admin).status_code == 400
