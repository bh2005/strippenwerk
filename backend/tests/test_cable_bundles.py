"""Kabelbündel: Anlegen, Kabel zuordnen, Filter, Löschen, Massenverkabelung mit Bündel."""
import pytest


@pytest.fixture()
def lab(client, admin):
    s = client.post("/api/sites", headers=admin, json={"code": "W1", "name": "Werk"}).json()
    rack = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "rack", "name": "R1", "rack_units": 20}).json()["id"]

    def dev(name, n):
        d = client.post("/api/devices", headers=admin, json={"hostname": name, "type": "switch", "location_id": rack}).json()
        return [client.post(f"/api/devices/{d['id']}/ports", headers=admin, json={"name": f"p{i}", "medium": "RJ45"}).json()["id"] for i in range(n)]
    return {"a": dev("a", 3), "b": dev("b", 3)}


def connect(client, admin, a, b, label):
    r = client.put(f"/api/ports/{a}/cable", headers=admin, json={"port_b_id": b, "cable_label": label})
    assert r.status_code == 200, r.text
    return r.json()["cable"]["id"]


def test_bundle_crud_and_assignment(client, admin, lab):
    b = client.post("/api/bundles", headers=admin, json={"name": "Trunk A-B", "description": "24er"})
    assert b.status_code == 201
    bid = b.json()["id"]
    assert client.post("/api/bundles", headers=admin, json={"name": "trunk a-b"}).status_code == 409   # Name eindeutig, ohne Groß/Klein
    c1 = connect(client, admin, lab["a"][0], lab["b"][0], "K1")
    c2 = connect(client, admin, lab["a"][1], lab["b"][1], "K2")
    connect(client, admin, lab["a"][2], lab["b"][2], "K3")
    assert client.post(f"/api/bundles/{bid}/cables", headers=admin, json={"cable_ids": [c1, c2]}).json()["added"] == 2
    det = client.get(f"/api/bundles/{bid}", headers=admin).json()
    assert [c["cable_label"] for c in det["cables"]] == ["K1", "K2"] and det["cable_count"] == 2
    lst = client.get("/api/cables", headers=admin, params={"bundle_id": bid}).json()
    assert {c["cable_label"] for c in lst} == {"K1", "K2"} and lst[0]["bundle_name"] == "Trunk A-B"
    assert client.post(f"/api/bundles/{bid}/cables/remove", headers=admin, json={"cable_ids": [c1]}).json()["removed"] == 1
    assert client.get("/api/bundles", headers=admin).json()[0]["cable_count"] == 1
    assert client.delete(f"/api/bundles/{bid}", headers=admin).status_code == 200
    assert all(c["bundle_id"] is None for c in client.get("/api/cables", headers=admin).json())
    assert client.get(f"/api/bundles/{bid}", headers=admin).status_code == 404


def test_bundle_needs_write_role(client, admin, lab):
    assert client.post("/api/bundles", json={"name": "X"}).status_code in (401, 403)


def test_bulk_cables_direct_with_bundle(client, admin, lab):
    bid = client.post("/api/bundles", headers=admin, json={"name": "Massen"}).json()["id"]
    pairs = [{"port_a_id": lab["a"][i], "port_b_id": lab["b"][i], "cable_label": f"M{i}"} for i in range(3)]
    r = client.post("/api/wizards/bulk-cables", headers=admin, json={"pairs": pairs, "mode": "direct", "cable_type": "Cat6A", "bundle_id": bid})
    assert r.status_code == 200, r.text
    assert client.get(f"/api/bundles/{bid}", headers=admin).json()["cable_count"] == 3
    bad = client.post("/api/wizards/bulk-cables", headers=admin, json={"pairs": pairs, "mode": "direct", "bundle_id": 9999})
    assert bad.status_code == 404


def test_cable_list_fixed_only(client, admin):
    """Kabelliste: nur Bündel und feste Kabel (Patchfeld/Dose an beiden Enden), keine Patchkabel zu aktiven Geräten."""
    s = client.post("/api/sites", headers=admin, json={"code": "W2", "name": "Werk"}).json()
    rack = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "rack", "name": "R1", "rack_units": 20}).json()["id"]

    def dev(name, typ):
        d = client.post("/api/devices", headers=admin, json={"hostname": name, "type": typ, "location_id": rack}).json()
        return client.post(f"/api/devices/{d['id']}/ports", headers=admin, json={"name": "p1", "medium": "RJ45"}).json()["id"]
    pp1, pp2, sw, pp3 = dev("pp1", "patchpanel"), dev("pp2", "patchpanel"), dev("sw1", "switch"), dev("pp3", "patchpanel")
    fest = connect(client, admin, pp1, pp2, "FEST")            # Patchfeld ↔ Patchfeld = fest
    patch = connect(client, admin, sw, pp3, "PATCH")           # Switch ↔ Patchfeld = Patchkabel
    b = client.post("/api/bundles", headers=admin, json={"name": "Trunk"}).json()["id"]
    client.post(f"/api/bundles/{b}/cables", headers=admin, json={"cable_ids": [patch]})   # im Bündel zählt immer
    got = {c["cable_label"] for c in client.get("/api/cables", headers=admin, params={"fixed": True}).json()}
    assert got == {"FEST", "PATCH"}
    client.post(f"/api/bundles/{b}/cables/remove", headers=admin, json={"cable_ids": [patch]})
    got = {c["cable_label"] for c in client.get("/api/cables", headers=admin, params={"fixed": True}).json()}
    assert got == {"FEST"}
    csv = client.get("/api/cables/export.csv", headers=admin)
    assert csv.status_code == 200 and "FEST" in csv.text and "PATCH" not in csv.text
    assert fest


def test_power_cables_trunk_with_spec(client, admin):
    """Starkstrom: Trafo-Abgang → Einspeisung als Bündel mit 3 Einzelkabeln 1×300 mm²; Starkstrom zählt in der Kabelliste immer als fest."""
    s = client.post("/api/sites", headers=admin, json={"code": "W3", "name": "Werk"}).json()
    room = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "room", "name": "Trafostation"}).json()["id"]

    def dev(name, typ):
        d = client.post("/api/devices", headers=admin, json={"hostname": name, "type": typ, "location_id": room})
        assert d.status_code == 201, d.text
        return [client.post(f"/api/devices/{d.json()['id']}/ports", headers=admin, json={"name": f"L{i}", "medium": "Klemme"}).json()["id"] for i in (1, 2, 3)]
    tr, uv = dev("Trafo 1 Abgang 2", "transformer"), dev("Einspeisung UV1-eg", "distribution")
    ids = []
    for i in range(3):
        r = client.put(f"/api/ports/{tr[i]}/cable", headers=admin, json={"port_b_id": uv[i], "cable_label": f"K{i+1}", "cable_type": "NYY-J", "core_count": 1, "cross_section_mm2": 300})
        assert r.status_code == 200, r.text
        ids.append(r.json()["cable"]["id"])
    b = client.post("/api/bundles", headers=admin, json={"name": "Trafo 1 A2 → UV1-eg"}).json()["id"]
    client.post(f"/api/bundles/{b}/cables", headers=admin, json={"cable_ids": ids})
    assert client.get(f"/api/bundles/{b}", headers=admin).json()["summary"] == "3x (1×300 mm²)"
    lst = client.get("/api/cables", headers=admin, params={"fixed": True}).json()
    assert len(lst) == 3 and all(c["spec"] == "1×300 mm²" for c in lst)
    client.post(f"/api/bundles/{b}/cables/remove", headers=admin, json={"cable_ids": ids})
    assert len(client.get("/api/cables", headers=admin, params={"fixed": True}).json()) == 3        # Starkstrom auch ohne Bündel fest
    assert "1×300 mm²" in client.get("/api/cables/export.csv", headers=admin).text


def test_wizards_take_over_cable_spec(client, admin, lab):
    """Anlege-Assistenten (Kabel, Massenverkabelung direkt und als Auftrag) speichern Anzahl/Adern/Querschnitt."""
    spec = {"parallel_count": 3, "core_count": 1, "cross_section_mm2": 300}
    r = client.post("/api/wizards/cable", headers=admin, json={"port_a_id": lab["a"][0], "port_b_id": lab["b"][0], "cable_type": "NYY-J", "mode": "direct", **spec})
    assert r.status_code in (200, 201), r.text
    r = client.post("/api/wizards/bulk-cables", headers=admin, json={"pairs": [{"port_a_id": lab["a"][1], "port_b_id": lab["b"][1]}], "cable_type": "NYY-J", "mode": "direct", **spec})
    assert r.status_code in (200, 201), r.text
    cabs = client.get("/api/cables", headers=admin).json()
    assert len(cabs) == 2 and all(c["spec"] == "3x (1×300 mm²)" for c in cabs)
    r = client.post("/api/wizards/bulk-cables", headers=admin, json={"pairs": [{"port_a_id": lab["a"][2], "port_b_id": lab["b"][2]}], "cable_type": "NYY-J", "mode": "workorder", **spec})
    assert r.status_code in (200, 201), r.text
    wid = r.json()["workorder"]["id"] if "workorder" in r.json() else r.json()["id"]
    w = client.get(f"/api/workorders/{wid}", headers=admin).json()
    assert w["items"][0]["spec"] == "3x (1×300 mm²)"
