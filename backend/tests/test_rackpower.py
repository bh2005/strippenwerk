"""Strom je Rack (geplante Last) und Umgebungssensoren (Temperatur/Feuchte aus Checkmk)."""
from app import rackpower
from conftest import login


def _rack(client, admin):
    s = client.post("/api/sites", headers=admin, json={"code": "R1", "name": "Werk"}).json()
    room = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "room", "name": "Raum"}).json()["id"]
    rack = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "parent_id": room, "kind": "rack", "name": "Rack1", "rack_units": 42}).json()["id"]
    return s["id"], room, rack


def test_planned_load_vs_capacity(client, admin):
    site, room, rack = _rack(client, admin)
    mk = lambda h, **kw: client.post("/api/devices", headers=admin, json={"hostname": h, "type": "server", "location_id": rack, **kw}).json()["id"]
    a, b = mk("r-a", power_w=400), mk("r-b", power_w=350)
    mk("r-c")                                                            # ohne Angabe
    r = client.get(f"/api/locations/{rack}/power", headers=admin).json()
    assert r["planned_w"] == 750 and r["unknown_count"] == 1 and r["status"] == "unknown" and r["capacity_w"] is None
    assert client.put(f"/api/locations/{rack}/power", headers=admin, json={"capacity_w": 900}).json()["status"] == "warn"
    client.put(f"/api/devices/{a}", headers=admin, json={"hostname": "r-a", "type": "server", "location_id": rack, "power_w": 700})
    r = client.get(f"/api/locations/{rack}/power", headers=admin).json()
    assert r["planned_w"] == 1050 and r["status"] == "over" and r["free_w"] == -150
    ch = client.get(f"/api/changes/device/{a}", headers=admin).json()
    assert any(c["field"] == "power_w" for e in ch for c in e.get("changes", []))


def test_sensors_inherited_and_live(client, admin, monkeypatch):
    site, room, rack = _rack(client, admin)
    assert client.post(f"/api/locations/{room}/sensors", headers=admin, json={"cmk_host": "env-de-x-01"}).status_code == 201
    assert client.post(f"/api/locations/{room}/sensors", headers=admin, json={"cmk_host": "env-de-x-01"}).status_code == 409
    monkeypatch.setattr(rackpower, "env_live", lambda hosts: {"env-de-x-01": [{"name": "Temperature 1", "state": 0, "kind": "temperature", "value": 24.5, "unit": "°C"}]})
    r = client.get(f"/api/locations/{rack}/power", headers=admin).json()
    assert r["sensors"][0]["inherited"] is True and r["sensors"][0]["readings"][0]["value"] == 24.5
    sid = r["sensors"][0]["id"]
    assert client.delete(f"/api/location-sensors/{sid}", headers=admin).status_code == 204
    assert client.get(f"/api/locations/{rack}/power", headers=admin).json()["sensors"] == []


def test_parse_reading():
    assert rackpower.parse_reading("Sensor Temperature 1", "Temperature: 27.7 °C") == {"kind": "temperature", "value": 27.7, "unit": "°C"}
    assert rackpower.parse_reading("Sensor Humidity 2", "27.50%")["kind"] == "humidity"
    assert rackpower.parse_reading("Sensor Humidity 2", "Temperature: 27.7 °C") is None


def test_rights(client, admin):
    site, room, rack = _rack(client, admin)
    assert client.get("/api/locations/99999/power", headers=admin).status_code == 404
    assert client.delete("/api/location-sensors/99999", headers=admin).status_code == 404
