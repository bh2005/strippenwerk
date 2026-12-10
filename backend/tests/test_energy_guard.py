"""Schreibsperre für Energie-Objekte: ohne Freigabe 403, mit Freigabe/Admin erlaubt."""
import pytest
from conftest import make_token


def _dev(client, h, name, typ, room, medium="Klemme"):
    r = client.post("/api/devices", headers=h, json={"hostname": name, "type": typ, "location_id": room})
    d = r.json()["id"] if r.status_code in (200, 201) else None
    ports = [client.post(f"/api/devices/{d}/ports", headers=h, json={"name": f"L{i}", "medium": medium}).json()["id"] for i in (1, 2)] if d else []
    return r, d, ports


def test_guard_blocks_without_area(client, admin):
    s = client.post("/api/sites", headers=admin, json={"code": "EG", "name": "EG"}).json()
    room = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "room", "name": "R"}).json()["id"]
    _, tr, tp = _dev(client, admin, "TR-G1", "transformer", room)
    _, uv, up = _dev(client, admin, "UV-G1", "distribution", room)
    _, sw, sp = _dev(client, admin, "SW-G1", "switch", room, "RJ45")
    _, sw2, sp2 = _dev(client, admin, "SW-G2", "switch", room, "RJ45")
    c = client.put(f"/api/ports/{tp[0]}/cable", headers=admin, json={"port_b_id": up[0], "cable_label": "K-S", "cable_type": "NYY-J"})
    assert c.status_code in (200, 201), c.text
    th = make_token(client, admin, "write")                   # ohne Bereich energy
    # Energie-Gerät anlegen/ändern/löschen, Kabel umpatchen: gesperrt
    assert _dev(client, th, "TR-G2", "transformer", room)[0].status_code == 403
    assert client.delete(f"/api/devices/{tr}", headers=th).status_code == 403
    assert client.put(f"/api/ports/{tp[0]}/cable", headers=th, json={"port_b_id": up[1], "cable_label": "X", "cable_type": "NYY-J"}).status_code == 403
    assert client.delete(f"/api/ports/{tp[0]}", headers=th).status_code == 403
    # normale IT-Arbeit bleibt möglich
    assert _dev(client, th, "SW-G3", "switch", room, "RJ45")[0].status_code in (200, 201)
    assert client.put(f"/api/ports/{sp[0]}/cable", headers=th, json={"port_b_id": sp2[0], "cable_label": "K-L", "cable_type": "Cat6"}).status_code in (200, 201)
    # Admin und Zugang mit Freigabe dürfen
    r = client.post("/api/tokens", headers=admin, json={"name": "mit", "scope": "write", "areas": ["energy"]})
    eh = {"Authorization": "Bearer " + r.json()["token"]}
    assert client.put(f"/api/ports/{tp[0]}/cable", headers=eh, json={"port_b_id": None}).status_code in (200, 204)
    assert client.delete(f"/api/devices/{tr}", headers=admin).status_code in (200, 204)


def test_energy_capacity(client, admin):
    s = client.post("/api/sites", headers=admin, json={"code": "EK", "name": "EK"}).json()
    room = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "room", "name": "R"}).json()["id"]
    _, tr, tp = _dev(client, admin, "Trafo1", "transformer", room)
    _, uv, up = _dev(client, admin, "UV1", "distribution", room)
    r = client.put(f"/api/devices/{tr}", headers=admin, json={"hostname": "Trafo1", "type": "transformer", "location_id": room, "rated_kva": 10})
    assert r.status_code == 200, r.text
    client.put(f"/api/devices/{uv}", headers=admin, json={"hostname": "UV1", "type": "distribution", "location_id": room, "load_kva": 7})
    client.put(f"/api/ports/{tp[0]}/cable", headers=admin, json={"port_b_id": up[0], "cable_label": "K", "cable_type": "NYY-J"})
    cap = {c["hostname"]: c for c in client.get("/api/energy/capacity", headers=admin).json()}
    assert cap["Trafo1"]["planned_kva"] == 7 and cap["Trafo1"]["free_kva"] == 3 and cap["Trafo1"]["used_pct"] == 70
    assert cap["Trafo1"]["children"][0]["hostname"] == "UV1" and cap["UV1"]["rated_kva"] is None
    # kVA bleibt beim Update ohne Feld erhalten
    client.put(f"/api/devices/{tr}", headers=admin, json={"hostname": "Trafo1", "type": "transformer", "location_id": room, "note": "x"})
    assert client.get(f"/api/devices/{tr}", headers=admin).json()["rated_kva"] == 10


def test_cablelist_by_site(client, admin):
    ids = []
    for code in ("S1", "S2"):
        s = client.post("/api/sites", headers=admin, json={"code": code, "name": code}).json()
        room = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "room", "name": "R"}).json()["id"]
        _, _, p1 = _dev(client, admin, f"pp-{code}-a", "patchpanel", room, "RJ45")
        _, _, p2 = _dev(client, admin, f"pp-{code}-b", "patchpanel", room, "RJ45")
        client.put(f"/api/ports/{p1[0]}/cable", headers=admin, json={"port_b_id": p2[0], "cable_label": f"K-{code}", "cable_type": "Cat6"})
        ids.append(s["id"])
    allc = client.get("/api/cables", headers=admin, params={"fixed": True}).json()
    assert {c["cable_label"] for c in allc} == {"K-S1", "K-S2"} and {c["site_a"] for c in allc} == {"S1", "S2"}
    one = client.get("/api/cables", headers=admin, params={"fixed": True, "site_id": ids[0]}).json()
    assert [c["cable_label"] for c in one] == ["K-S1"]
    csv = client.get("/api/cables/export.csv", headers=admin, params={"site_id": ids[1]})
    assert "K-S2" in csv.text and "K-S1" not in csv.text and "Standort A" in csv.text


def test_ot_area_and_guard(client, admin):
    s = client.post("/api/sites", headers=admin, json={"code": "OT1", "name": "OT1"}).json()
    room = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "room", "name": "Halle"}).json()["id"]
    _, plc, pp = _dev(client, admin, "SPS-1", "plc", room, "RJ45")
    _, sw, sp = _dev(client, admin, "SW-OT", "switch", room, "RJ45")
    c = client.put(f"/api/ports/{pp[0]}/cable", headers=admin, json={"port_b_id": sp[0], "cable_label": "K-PN", "cable_type": "Profinet"})
    assert c.status_code in (200, 201), c.text
    th = make_token(client, admin, "write")
    assert client.get("/api/ot/equipment", headers=th).status_code == 403
    assert [d["hostname"] for d in client.get("/api/ot/equipment", headers=admin).json()] == ["SPS-1"]
    assert [x["cable_label"] for x in client.get("/api/ot/cables", headers=admin).json()] == ["K-PN"]
    assert _dev(client, th, "SPS-2", "plc", room, "RJ45")[0].status_code == 403
    assert client.put(f"/api/ports/{pp[0]}/cable", headers=th, json={"port_b_id": sp[1], "cable_label": "X", "cable_type": "Profinet"}).status_code == 403
    assert _dev(client, th, "SW-OT2", "switch", room, "RJ45")[0].status_code in (200, 201)       # IT bleibt frei
    r = client.post("/api/tokens", headers=admin, json={"name": "ot", "scope": "write", "areas": ["ot"]})
    oh = {"Authorization": "Bearer " + r.json()["token"]}
    assert client.get("/api/ot/equipment", headers=oh).status_code == 200
    assert client.put(f"/api/ports/{pp[0]}/cable", headers=oh, json={"port_b_id": sp[1], "cable_label": "K-PN", "cable_type": "Profinet"}).status_code in (200, 201)
    assert client.post("/api/devices", headers=oh, json={"hostname": "TR-X", "type": "transformer", "location_id": room}).status_code == 403   # Energie bleibt getrennt


def test_energy_supply_redundancy(client, admin):
    s = client.post("/api/sites", headers=admin, json={"code": "ER", "name": "ER"}).json()
    room = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "room", "name": "R"}).json()["id"]

    def upd(i, name, typ, **kw):
        assert client.put(f"/api/devices/{i}", headers=admin, json={"hostname": name, "type": typ, "location_id": room, **kw}).status_code == 200

    _, ta, tap = _dev(client, admin, "TrA", "transformer", room)
    _, tb, tbp = _dev(client, admin, "TrB", "transformer", room)
    _, uv, uvp = _dev(client, admin, "UV-R", "distribution", room)
    _, ue, _ = _dev(client, admin, "UV-E", "distribution", room)
    upd(ta, "TrA", "transformer", rated_kva=10); upd(tb, "TrB", "transformer", rated_kva=6)
    upd(uv, "UV-R", "distribution", load_kva=7); upd(ue, "UV-E", "distribution", load_kva=1)
    for tp, up, lab in ((tap[0], uvp[0], "KA"), (tbp[0], uvp[1], "KB")):
        assert client.put(f"/api/ports/{tp}/cable", headers=admin, json={"port_b_id": up, "cable_label": lab, "cable_type": "NYY-J"}).status_code in (200, 201)
    cap = {c["hostname"]: c for c in client.get("/api/energy/capacity", headers=admin).json()}
    assert cap["UV-R"]["supply"] == "redundant" and [f["hostname"] for f in cap["UV-R"]["feeders"]] == ["TrA", "TrB"]
    assert cap["TrA"]["supply"] == "source" and cap["TrA"]["planned_kva"] == 3.5 and cap["TrB"]["planned_kva"] == 3.5   # Normalbetrieb: halbe Last je Einspeisung
    assert cap["TrA"]["n1_kva"] == 7 and cap["TrA"]["n1_state"] == "ok"                                                 # fällt TrB aus, trägt TrA 7 kVA
    assert cap["TrB"]["n1_kva"] == 7 and cap["TrB"]["n1_state"] == "fail"                                               # TrB hat nur 6 kVA
    assert cap["UV-E"]["supply"] == "none" and cap["UV-E"]["feeders"] == []


def test_energy_explicit_feed_direction(client, admin):
    s = client.post("/api/sites", headers=admin, json={"code": "EF", "name": "EF"}).json()
    room = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "room", "name": "R"}).json()["id"]
    _, u1, p1 = _dev(client, admin, "UV-F1", "distribution", room)
    _, u2, p2 = _dev(client, admin, "UV-F2", "distribution", room)
    for i, n, kw in ((u1, "UV-F1", {"rated_kva": 20}), (u2, "UV-F2", {"load_kva": 5})):
        client.put(f"/api/devices/{i}", headers=admin, json={"hostname": n, "type": "distribution", "location_id": room, **kw})
    c = client.put(f"/api/ports/{p1[0]}/cable", headers=admin, json={"port_b_id": p2[0], "cable_label": "K-F", "cable_type": "NYY-J"}).json()
    cid = c.get("id") or client.get("/api/energy/cables", headers=admin).json()[0]["id"]
    cap = lambda: {x["hostname"]: x for x in client.get("/api/energy/capacity", headers=admin).json()}
    assert [k["hostname"] for k in cap()["UV-F1"]["children"]] == ["UV-F2"]                 # abgeleitet: Seite A speist B
    assert client.put(f"/api/energy/cables/{cid}/feed", headers=admin, json={"feed_dir": "b_to_a"}).json()["feed_dir"] == "b_to_a"
    x = cap()
    assert x["UV-F1"]["children"] == [] and [k["hostname"] for k in x["UV-F2"]["children"]] == ["UV-F1"] and x["UV-F1"]["supply"] == "single"
    assert client.get("/api/energy/cables", headers=admin).json()[0]["feed_dir"] == "b_to_a"
    assert client.put(f"/api/energy/cables/{cid}/feed", headers=admin, json={"feed_dir": "quer"}).status_code == 422
    assert client.put(f"/api/energy/cables/{cid}/feed", headers=admin, json={"feed_dir": "auto"}).json()["feed_dir"] is None
    assert [k["hostname"] for k in cap()["UV-F1"]["children"]] == ["UV-F2"]
    th = make_token(client, admin, "write")                                                    # ohne Energie-Freigabe
    assert client.put(f"/api/energy/cables/{cid}/feed", headers=th, json={"feed_dir": "a_to_b"}).status_code == 403


@pytest.mark.parametrize("area,own,other,cable", [
    ("building", "bms", "camera", "KNX"),
    ("security", "camera", "bms", "Brandmeldekabel"),
])
def test_building_and_security_area(client, admin, area, own, other, cable):
    s = client.post("/api/sites", headers=admin, json={"code": "GS1", "name": "GS1"}).json()
    room = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "room", "name": "Technik"}).json()["id"]
    r, dev, dp = _dev(client, admin, "DEV-1", own, room, "RJ45")
    assert r.status_code in (200, 201), r.text
    _, sw, sp = _dev(client, admin, "SW-1", "switch", room, "RJ45")
    _, sw2, sp2 = _dev(client, admin, "SW-2", "switch", room, "RJ45")
    c = client.put(f"/api/ports/{dp[0]}/cable", headers=admin, json={"port_b_id": sp[0], "cable_label": "K-DEV", "cable_type": "Cat6"})
    assert c.status_code in (200, 201), c.text
    c = client.put(f"/api/ports/{sp[1]}/cable", headers=admin, json={"port_b_id": sp2[0], "cable_label": "K-ART", "cable_type": cable})
    assert c.status_code in (200, 201), c.text
    c = client.put(f"/api/ports/{sp2[1]}/cable", headers=admin, json={"port_b_id": None})
    th = make_token(client, admin, "write")
    assert client.get(f"/api/{area}/equipment", headers=th).status_code == 403
    assert [d["hostname"] for d in client.get(f"/api/{area}/equipment", headers=admin).json()] == ["DEV-1"]
    assert sorted(x["cable_label"] for x in client.get(f"/api/{area}/cables", headers=admin).json()) == ["K-ART", "K-DEV"]
    # ohne Freigabe: Gerät, Port und Kabel gesperrt, IT bleibt frei
    assert _dev(client, th, "DEV-2", own, room, "RJ45")[0].status_code == 403
    assert client.delete(f"/api/devices/{dev}", headers=th).status_code == 403
    assert client.delete(f"/api/ports/{dp[1]}", headers=th).status_code == 403
    assert client.put(f"/api/ports/{dp[0]}/cable", headers=th, json={"port_b_id": None}).status_code == 403
    assert _dev(client, th, "SW-3", "switch", room, "RJ45")[0].status_code in (200, 201)
    # mit Freigabe erlaubt, der andere Bereich bleibt getrennt
    r = client.post("/api/tokens", headers=admin, json={"name": "mit", "scope": "write", "areas": [area]})
    h = {"Authorization": "Bearer " + r.json()["token"]}
    assert client.get(f"/api/{area}/equipment", headers=h).status_code == 200
    assert client.put(f"/api/ports/{dp[0]}/cable", headers=h, json={"port_b_id": None}).status_code in (200, 204)
    assert _dev(client, h, "FREMD-1", other, room, "RJ45")[0].status_code == 403


def test_generic_models_for_new_types(client, admin):
    types = {m["type"] for m in client.get("/api/device-models", headers=admin).json()}
    assert {"bms", "hvac", "lighting", "building_sensor", "fire_panel", "fire_detector", "alarm_panel",
            "access_control", "card_reader", "camera", "video_recorder"} <= types


@pytest.mark.parametrize("typ,var", [("fuse", "energy_blocked_var"), ("plc", "ot_blocked_var"),
                                     ("bms", "building_blocked_var"), ("camera", "security_blocked_var")])
def test_poe_only_update_is_guarded(client, admin, typ, var):
    from app import db
    s = client.post("/api/sites", headers=admin, json={"code": "PO", "name": "PO"}).json()
    room = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "room", "name": "R"}).json()["id"]
    _, _, ports = _dev(client, admin, "POE-1", typ, room, "RJ45")
    flag = getattr(db, var)
    token = flag.set(True)
    try:
        with pytest.raises(Exception) as e:
            db.execute("UPDATE ports SET poe = 'at' WHERE id = ?", (ports[0],))
        assert getattr(e.value, "status_code", None) == 403
    finally:
        flag.reset(token)
