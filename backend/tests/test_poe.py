"""PoE-Budget je Switch: Verbraucher über Patchfelder, Budget (manuell/Checkmk), Worst-Case, Status, Live-Verbrauch."""
import pytest
from fastapi import HTTPException

from app import poe
from conftest import login


def _lab(client, admin):
    s = client.post("/api/sites", headers=admin, json={"code": "P1", "name": "Werk"}).json()
    loc = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "room", "name": "Raum"}).json()["id"]
    dev = lambda host, typ, **kw: client.post("/api/devices", headers=admin, json={"hostname": host, "type": typ, "location_id": loc, **kw}).json()["id"]
    port = lambda d, name, **kw: client.post(f"/api/devices/{d}/ports", headers=admin, json={"name": name, **kw}).json()["id"]
    cable = lambda a, b: client.put(f"/api/ports/{a}/cable", headers=admin, json={"port_b_id": b, "cable_label": f"K{a}", "cable_type": "cat6"})
    return s["id"], dev, port, cable


@pytest.fixture(autouse=True)
def no_checkmk(monkeypatch):
    def fail():
        raise HTTPException(409, "Die Checkmk-Anbindung ist nicht eingerichtet")
    monkeypatch.setattr(poe, "live_all", fail)


def test_plan_sums_consumers_through_patchpanel(client, admin):
    site, dev, port, cable = _lab(client, admin)
    sw = dev("poe-sw", "switch", poe_budget_w=100)
    ap = dev("poe-ap", "ap", poe_draw_w=25.5)
    phone = dev("poe-phone", "phone", poe_draw_w=6)
    cam = dev("poe-cam", "camera")                                       # Leistungsaufnahme unbekannt
    pp = dev("poe-pp", "patchpanel")
    p1, p2, p3, p4 = (port(sw, f"Gi1/0/{i}", poe="at") for i in range(1, 5))
    p5 = port(sw, "Gi1/0/5")                                             # kein PoE
    front, back = port(pp, "1"), port(pp, "1-back")
    client.put(f"/api/ports/{front}/peer", headers=admin, json={"peer_port_id": back})
    ap_port, ph_port, cam_port = port(ap, "eth0"), port(phone, "eth0"), port(cam, "eth0")
    assert cable(p1, ap_port).status_code in (200, 201)                   # direkt
    assert cable(p2, front).status_code in (200, 201)                     # über das Patchfeld zum Telefon
    assert cable(back, ph_port).status_code in (200, 201)
    assert cable(p3, cam_port).status_code in (200, 201)
    r = client.get(f"/api/devices/{sw}/poe", headers=admin)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["budget_w"] == 100 and j["budget_source"] == "manual"
    assert j["planned_w"] == 31.5 and j["unknown_count"] == 1 and j["connected_count"] == 3        # 25,5 + 6; Kamera ohne Angabe
    assert j["worst_case_w"] == 90.0 and j["poe_ports"] == 4                                      # 3 verbundene PoE+-Ports × 30 W
    assert j["free_w"] == 68.5 and j["status"] == "ok"
    by = {c["port"]: c for c in j["consumers"]}
    assert by["Gi1/0/2"]["device"] == "poe-phone" and by["Gi1/0/2"]["draw_w"] == 6 and by["Gi1/0/3"]["draw_w"] is None
    assert j["live"]["available"] is False and "nicht eingerichtet" in j["live"]["reason"]
    # Änderung am Verbraucher wirkt sofort; Statusstufen
    client.put(f"/api/devices/{ap}", headers=admin, json={"hostname": "poe-ap", "type": "ap", "location_id": client.get(f"/api/devices/{ap}", headers=admin).json()["location_id"], "poe_draw_w": 75})
    assert client.get(f"/api/devices/{sw}/poe", headers=admin).json()["status"] == "warn"            # 81 von 100 W
    client.put(f"/api/devices/{sw}", headers=admin, json={"hostname": "poe-sw", "type": "switch", "location_id": client.get(f"/api/devices/{sw}", headers=admin).json()["location_id"], "poe_budget_w": 60})
    j = client.get(f"/api/devices/{sw}/poe", headers=admin).json()
    assert j["status"] == "over" and j["free_w"] < 0
    h = client.get(f"/api/audit", params={"action": "device.update"}, headers=admin).json()
    assert any(c["field"] == "poe_budget_w" for e in h for c in e["changes"])                      # im Change-Log


def test_budget_and_live_from_checkmk(client, admin, monkeypatch):
    site, dev, port, cable = _lab(client, admin)
    sw = dev("Poe-Sw2", "switch")
    ap = dev("poe-ap2", "ap", poe_draw_w=30)
    p1, ap_port = port(sw, "Gi1/0/1", poe="bt"), port(ap, "eth0")
    cable(p1, ap_port)
    assert poe.parse_usage("POE usage (9W/740W): : 1.22%") == (9.0, 740.0)
    assert poe.parse_usage("POE usage (1,5W/30W)") == (1.5, 30.0) and poe.parse_usage("irgendwas") is None
    svc = [{"name": "POE1 consumption", "state": 0, "output": "POE usage (190W/740W): : 25.7%", "used_w": 190.0, "budget_w": 740.0, "pct": 25.7},
           {"name": "POE2 consumption", "state": 1, "output": "POE usage (70W/100W): : 70.0%", "used_w": 70.0, "budget_w": 100.0, "pct": 70.0}]
    monkeypatch.setattr(poe, "live_all", lambda: {"poe-sw2": svc})           # Hostnamen werden kleingeschrieben verglichen
    j = client.get(f"/api/devices/{sw}/poe", headers=admin).json()
    assert j["live"]["available"] and j["live"]["used_w"] == 260.0 and j["live"]["budget_w"] == 840.0 and len(j["live"]["services"]) == 2
    assert j["budget_w"] == 840.0 and j["budget_source"] == "checkmk" and j["status"] == "ok"
    ov = client.get("/api/poe/overview", headers=admin).json()
    assert [o["hostname"] for o in ov] == ["Poe-Sw2"] and ov[0]["live_used_w"] == 260.0


def test_poe_requires_read_rights_and_lan(client, admin):
    site, dev, port, cable = _lab(client, admin)
    sw = dev("poe-sw3", "switch", poe_budget_w=50)
    other = client.post("/api/sites", headers=admin, json={"code": "P2", "name": "Anderes Werk"}).json()["id"]
    client.post("/api/users", headers=admin, json={"username": "poe_b", "password": "Passwort-123", "roles": [], "areas": [], "scopes": [{"role": "viewer", "site_id": other}]})
    h = login(client, "poe_b", "Passwort-123")
    assert client.get(f"/api/devices/{sw}/poe", headers=h).status_code in (403, 404)               # fremder Standort
    assert client.get("/api/devices/99999/poe", headers=admin).status_code == 404
    assert client.get("/api/poe/overview", headers=h).json() == []                                 # nur sichtbare Standorte


def test_cmk_live_host_status_and_power(client, admin, monkeypatch):
    """Host-Status und Netzteil-Services kommen aus Checkmk; ohne Anbindung bleibt die Seite nutzbar."""
    site, dev, port, cable = _lab(client, admin)
    sw = dev("live-sw", "switch")
    r = client.get(f"/api/devices/{sw}/cmk-live", headers=admin).json()
    assert r["available"] is False and r["host"] is None and r["poe"]["available"] is False

    def fake(cfg, method, path, body=None, headers=None, timeout=15):
        if "/host/" in path:
            return 200, {"value": [{"extensions": {"name": "live-sw", "state": 1, "plugin_output": "CRIT - nicht erreichbar", "last_check": 1}}]}
        return 200, {"value": [{"extensions": {"description": "Power Supply 1", "state": 0, "plugin_output": "OK"}},
                               {"extensions": {"description": "Fan Summary", "state": 0, "plugin_output": "ok"}}]}
    poe._host_cache.clear()
    monkeypatch.setattr(poe.checkmk_api, "configured", lambda: {"api_url": "http://x", "user": "u", "secret": "s"})
    monkeypatch.setattr(poe.checkmk_api, "request", fake)
    monkeypatch.setattr(poe, "live_all", lambda: {"live-sw": [{"name": "POE1 consumption", "state": 0, "output": "", "used_w": 9.0, "budget_w": 740.0, "pct": 1.2}]})
    r = client.get(f"/api/devices/{sw}/cmk-live", headers=admin).json()
    assert r["available"] and r["known"] and r["host"]["text"] == "DOWN"
    assert [p["name"] for p in r["power"]] == ["Power Supply 1"]
    assert r["poe"]["used_w"] == 9.0
    assert client.get("/api/devices/99999/cmk-live", headers=admin).status_code == 404
