"""Energie-Sonderbereich: Freigabe wie WAN/Telefonie, Einrichtungen und Starkstromkabel."""
from conftest import login


def _world(client, admin):
    s = client.post("/api/sites", headers=admin, json={"code": "E1", "name": "Werk Energie"}).json()
    room = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "room", "name": "Trafostation"}).json()["id"]

    def dev(name, typ, medium):
        d = client.post("/api/devices", headers=admin, json={"hostname": name, "type": typ, "location_id": room}).json()["id"]
        return d, [client.post(f"/api/devices/{d}/ports", headers=admin, json={"name": f"L{i}", "medium": medium}).json()["id"] for i in (1, 2)]
    tr, tp = dev("Trafo 1", "transformer", "Klemme")
    uv, up = dev("UV1-eg", "distribution", "Klemme")
    sw, sp = dev("sw1", "switch", "RJ45")
    sw2, sp2 = dev("sw2", "switch", "RJ45")
    client.put(f"/api/ports/{tp[0]}/cable", headers=admin, json={"port_b_id": up[0], "cable_label": "K-Strom", "cable_type": "NYY-J", "core_count": 1, "cross_section_mm2": 300})
    client.put(f"/api/ports/{sp[0]}/cable", headers=admin, json={"port_b_id": sp2[0], "cable_label": "K-LAN", "cable_type": "Cat6"})
    return s


def test_energy_needs_area_and_lists_equipment(client, admin):
    _world(client, admin)
    r = client.post("/api/users", headers=admin, json={"username": "elektro", "password": "Passwort-123", "roles": ["viewer"]})
    assert r.status_code == 201
    h = login(client, "elektro", "Passwort-123")
    assert client.get("/api/energy/equipment", headers=h).status_code == 403
    assert client.get("/api/energy/cables", headers=h).status_code == 403
    # global Admin sieht immer
    eq = client.get("/api/energy/equipment", headers=admin).json()
    assert {d["hostname"] for d in eq} == {"Trafo 1", "UV1-eg"}                  # keine Switches
    trafo = next(d for d in eq if d["hostname"] == "Trafo 1")
    assert trafo["site_code"] == "E1" and trafo["ports"] == 2 and trafo["ports_used"] == 1 and "Trafostation" in trafo["location"]
    assert [d["hostname"] for d in client.get("/api/energy/equipment", headers=admin, params={"type": "distribution"}).json()] == ["UV1-eg"]
    cab = client.get("/api/energy/cables", headers=admin).json()
    assert [c["cable_label"] for c in cab] == ["K-Strom"] and cab[0]["spec"] == "1×300 mm²"       # kein Patchkabel
    # Freigabe
    client.put(f"/api/users/{r.json()['id']}", headers=admin, json={"areas": ["energy"]})
    assert client.get("/api/energy/equipment", headers=h).status_code == 200
    assert client.get("/api/energy/cables", headers=h).status_code == 200


def test_phases_and_selectivity(client, admin):
    site = client.post("/api/sites", headers=admin, json={"code": "PH", "name": "Phasen"}).json()["id"]
    room = client.post("/api/locations", headers=admin, json={"site_id": site, "kind": "room", "name": "NSHV"}).json()["id"]

    def dev(name, type_, **kw):
        r = client.post("/api/devices", headers=admin, json={"hostname": name, "type": type_, "location_id": room, **kw})
        assert r.status_code in (200, 201), r.text
        did = r.json()["id"]

        def port(n):
            p = client.post(f"/api/devices/{did}/ports", headers=admin, json={"name": n, "medium": "Klemme"})
            assert p.status_code == 201, p.text
            return p.json()["id"]
        return {"id": did, "in": port("in"), "out1": port("out1"), "out2": port("out2")}

    nshv = dev("nshv", "distribution", rated_kva=300, rated_a=250, trip_char="gG")
    a = dev("f-a", "fuse", rated_a=100, trip_char="gG", load_l1_kva=60, load_l2_kva=20, load_l3_kva=10)
    b = dev("f-b", "fuse", rated_a=200, trip_char="gG", load_kva=30)
    for x, y in ((nshv["out1"], a["in"]), (nshv["out2"], b["in"])):
        r = client.put(f"/api/ports/{x}/cable", headers=admin, json={"port_b_id": y, "cable_type": "NYY-J"})
        assert r.status_code in (200, 201), r.text
    cap = {r["hostname"]: r for r in client.get("/api/energy/capacity", headers=admin).json()}
    assert cap["nshv"]["phases_kva"] == [70, 30, 20] and cap["nshv"]["phases_estimated"]
    assert cap["nshv"]["phase_pct"] == [70.0, 30.0, 20.0] and cap["nshv"]["phase_state"] == "ok"
    assert cap["f-a"]["planned_kva"] == 90 and cap["f-b"]["phases_kva"] is None
    pairs = {r["down"]["hostname"]: r for r in client.get("/api/energy/selectivity", headers=admin).json()}
    assert pairs["f-a"]["state"] == "ok" and pairs["f-a"]["ratio"] == 2.5 and pairs["f-b"]["state"] == "fail"
    r = client.put(f"/api/devices/{a['id']}", headers=admin, json={"hostname": "f-a", "type": "fuse", "location_id": room})
    assert r.json()["rated_a"] == 100
    r = client.post("/api/devices", headers=admin, json={"hostname": "x", "type": "fuse", "trip_char": "Q"})
    assert r.status_code == 400
