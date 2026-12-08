"""HE-Reservierungen: anlegen, Überschneidungen, Rückfrage beim Einbau, Freigabe per use_reserved, Auftrags-Ausnahme."""
import pytest


@pytest.fixture()
def rack(client, admin):
    s = client.post("/api/sites", headers=admin, json={"code": "W1", "name": "Werk"}).json()
    return client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "rack", "name": "R1", "rack_units": 20}).json()["id"]


def reserve(client, admin, rack, pos, h=2, **kw):
    return client.post("/api/rack-reservations", headers=admin, json={"location_id": rack, "position": pos, "height_u": h, "purpose": "Projekt X", **kw})


def test_reserve_and_overlap(client, admin, rack):
    r = reserve(client, admin, rack, 5)
    assert r.status_code == 201, r.text
    assert reserve(client, admin, rack, 6).status_code == 409            # Überschneidung mit bestehender Reservierung
    assert reserve(client, admin, rack, 7).status_code == 201
    assert reserve(client, admin, rack, 19, 3).status_code == 400        # passt nicht ins Rack (20 HE)
    assert reserve(client, admin, rack, 10, until="2020-01-01").status_code == 400
    assert len(client.get("/api/rack-reservations", headers=admin, params={"location_id": rack}).json()) == 2


def test_cannot_reserve_occupied(client, admin, rack):
    assert client.post("/api/devices", headers=admin, json={"hostname": "sw-1", "type": "switch", "location_id": rack, "rack_position": 3, "height_u": 2}).status_code == 201
    assert reserve(client, admin, rack, 4).status_code == 409


def test_device_blocked_until_released(client, admin, rack):
    rid = reserve(client, admin, rack, 5).json()["id"]
    dev = {"hostname": "sw-2", "type": "switch", "location_id": rack, "rack_position": 6, "height_u": 1}
    r = client.post("/api/devices", headers=admin, json=dev)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "rack_reserved"
    assert client.post("/api/devices", headers=admin, json={**dev, "rack_position": 8}).status_code == 201          # daneben ist frei
    r = client.post("/api/devices", headers=admin, json={**dev, "hostname": "sw-2b", "use_reserved": True})
    assert r.status_code == 201, r.text
    assert client.get("/api/rack-reservations", headers=admin).json() == []                                       # Reservierung ist freigegeben
    assert client.delete(f"/api/rack-reservations/{rid}", headers=admin).status_code == 404


def test_other_side_not_blocked(client, admin, rack):
    reserve(client, admin, rack, 5, mount_side="front")
    dev = {"hostname": "sw-3", "type": "switch", "location_id": rack, "rack_position": 5, "height_u": 1, "mount_side": "rear"}
    assert client.post("/api/devices", headers=admin, json=dev).status_code == 201


def test_update_delete_and_free_starts(client, admin, rack):
    rid = reserve(client, admin, rack, 5).json()["id"]
    info = client.get(f"/api/wizards/rack-slots/{rack}", headers=admin)
    assert info.status_code == 200
    assert 5 not in info.json()["free_starts"] and info.json()["reservations"][0]["purpose"] == "Projekt X"
    u = client.put(f"/api/rack-reservations/{rid}", headers=admin, json={"location_id": rack, "position": 10, "height_u": 1, "purpose": "Neu"})
    assert u.status_code == 200 and u.json()["position"] == 10
    assert client.delete(f"/api/rack-reservations/{rid}", headers=admin).json()["ok"]
