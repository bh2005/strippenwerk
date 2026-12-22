"""Module: Modulkatalog, Einbau mit Port-Erzeugung, Ausbau nur ohne Kabel."""
from conftest import login, make_user


def _dev(client, admin, name="chassis1", typ="switch"):
    s = client.post("/api/sites", headers=admin, json={"code": "M1", "name": "Werk"}).json()
    loc = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "room", "name": "Raum"}).json()["id"]
    return client.post("/api/devices", headers=admin, json={"hostname": name, "type": typ, "location_id": loc}).json()["id"]


def _model(client, admin, model):
    return next(m for m in client.get("/api/module-models", headers=admin).json() if m["model"] == model)


def _ports(client, admin, did):
    return {p["name"]: p for p in client.get(f"/api/devices/{did}/ports", headers=admin).json()}


def test_seeded_models(client, admin):
    models = client.get("/api/module-models", headers=admin).json()
    kinds = {m["kind"] for m in models}
    assert {"sfp", "linecard", "psu"} <= kinds
    lc = next(m for m in models if m["model"] == "Linecard 24x RJ45")
    assert lc["port_total"] == 24 and lc["installed"] == 0


def test_install_sfp_and_linecard_create_ports(client, admin):
    d = _dev(client, admin)
    sfp, lc = _model(client, admin, "SFP+ 10G (Steckmodul)"), _model(client, admin, "Linecard 24x RJ45")
    r = client.post(f"/api/devices/{d}/modules", headers=admin, json={"model_id": sfp["id"], "bay": "Te1/0/49", "serial": "ABC123"})
    assert r.status_code == 201, r.text
    assert r.json()["port_count"] == 1 and r.json()["bay"] == "Te1/0/49" and r.json()["serial"] == "ABC123"
    r2 = client.post(f"/api/devices/{d}/modules", headers=admin, json={"model_id": lc["id"], "bay": "2"})
    assert r2.status_code == 201 and r2.json()["port_count"] == 24
    ports = _ports(client, admin, d)
    assert ports["Te1/0/49"]["medium"] == "SFP+" and ports["Te1/0/49"]["speed_mbps"] == 10000 and ports["Te1/0/49"]["module_bay"] == "Te1/0/49"
    assert "2/1" in ports and "2/24" in ports and ports["2/24"]["module_bay"] == "2"
    mods = client.get(f"/api/devices/{d}/modules", headers=admin).json()
    assert [m["bay"] for m in mods] == ["2", "Te1/0/49"] and mods[0]["cabled_ports"] == 0


def test_install_conflicts_change_nothing(client, admin):
    d = _dev(client, admin)
    lc = _model(client, admin, "Linecard 24x RJ45")
    client.post(f"/api/devices/{d}/ports", headers=admin, json={"name": "3/5", "medium": "RJ45"})           # blockiert einen Portnamen
    r = client.post(f"/api/devices/{d}/modules", headers=admin, json={"model_id": lc["id"], "bay": "3"})
    assert r.status_code == 409 and "3/5" in r.text
    assert client.get(f"/api/devices/{d}/modules", headers=admin).json() == []
    assert len(_ports(client, admin, d)) == 1                                                              # keine halb angelegten Ports
    assert client.post(f"/api/devices/{d}/modules", headers=admin, json={"model_id": lc["id"], "bay": "4"}).status_code == 201
    assert client.post(f"/api/devices/{d}/modules", headers=admin, json={"model_id": lc["id"], "bay": "4"}).status_code == 409   # Schacht belegt
    assert client.post(f"/api/devices/{d}/modules", headers=admin, json={"model_id": 9999, "bay": "5"}).status_code == 400
    assert client.post(f"/api/devices/9999/modules", headers=admin, json={"model_id": lc["id"], "bay": "5"}).status_code == 404


def test_remove_only_without_cables(client, admin):
    d = _dev(client, admin)
    other = client.post("/api/devices", headers=admin, json={"hostname": "gegenstelle", "type": "switch"}).json()["id"]
    op = client.post(f"/api/devices/{other}/ports", headers=admin, json={"name": "1", "medium": "RJ45"}).json()["id"]
    lc = _model(client, admin, "Linecard 24x RJ45")
    mid = client.post(f"/api/devices/{d}/modules", headers=admin, json={"model_id": lc["id"], "bay": "1"}).json()["id"]
    pid = _ports(client, admin, d)["1/1"]["id"]
    assert client.put(f"/api/ports/{pid}/cable", headers=admin, json={"port_b_id": op, "cable_label": "K1"}).status_code == 200
    r = client.delete(f"/api/modules/{mid}", headers=admin)
    assert r.status_code == 409 and "1/1" in r.text
    assert len(_ports(client, admin, d)) == 24                                                             # nichts ausgebaut
    assert client.get(f"/api/devices/{d}/modules", headers=admin).json()[0]["cabled_ports"] == 1
    assert client.put(f"/api/ports/{pid}/cable", headers=admin, json={"port_b_id": None}).status_code in (200, 204)
    assert client.delete(f"/api/modules/{mid}", headers=admin).status_code == 200
    assert _ports(client, admin, d) == {} and client.get(f"/api/devices/{d}/modules", headers=admin).json() == []
    assert client.delete(f"/api/modules/{mid}", headers=admin).status_code == 404


def test_module_model_catalog(client, admin):
    body = {"vendor": "Test", "model": "Dual-Port Karte", "kind": "linecard", "ports": [{"pattern": "{bay}/{n}", "count": 2, "medium": "RJ45", "dual": True}]}
    r = client.post("/api/module-models", headers=admin, json=body)
    assert r.status_code == 201 and r.json()["port_total"] == 4
    assert client.post("/api/module-models", headers=admin, json=body).status_code == 409
    bad = lambda **kw: client.post("/api/module-models", headers=admin, json={**body, "model": "x", **kw}).status_code
    assert bad(kind="foto") == 400
    assert bad(ports=[{"pattern": "{bay}", "count": 2}]) == 400                                            # mehr als ein Port ohne {n}
    assert bad(ports=[{"pattern": "{bay}/{n}", "count": 2, "medium": "Brief"}]) == 400
    assert bad(ports=[{"pattern": "{bay}/{n}", "count": 200, "dual": True}]) == 400                        # über 256 Ports
    d = _dev(client, admin)
    mid = r.json()["id"]
    ok = client.post(f"/api/devices/{d}/modules", headers=admin, json={"model_id": mid, "bay": "7"})
    assert ok.status_code == 201 and ok.json()["port_count"] == 4
    p = _ports(client, admin, d)
    assert p["7/1"]["peer_port_name"] == "7/1-back" and p["7/1-back"]["peer_port_name"] == "7/1"           # Vorder-/Rückseite verbunden
    assert client.delete(f"/api/module-models/{mid}", headers=admin).status_code == 409                    # eingebaut
    upd = client.put(f"/api/module-models/{mid}", headers=admin, json={**body, "active": False})
    assert upd.status_code == 200 and upd.json()["active"] is False
    assert client.post(f"/api/devices/{d}/modules", headers=admin, json={"model_id": mid, "bay": "8"}).status_code == 400   # inaktiv
    assert all(m["id"] != mid for m in client.get("/api/module-models", headers=admin).json())
    assert any(m["id"] == mid for m in client.get("/api/module-models", headers=admin, params={"all": True}).json())
    client.delete(f"/api/modules/{ok.json()['id']}", headers=admin)
    assert client.delete(f"/api/module-models/{mid}", headers=admin).status_code == 200


def test_module_rights(client, admin):
    d = _dev(client, admin)
    lc = _model(client, admin, "SFP 1G (Steckmodul)")
    make_user(client, admin, "lese", ("viewer",), "Passwort-123")
    h = login(client, "lese", "Passwort-123")
    assert client.get(f"/api/devices/{d}/modules", headers=h).status_code == 200
    assert client.post(f"/api/devices/{d}/modules", headers=h, json={"model_id": lc["id"], "bay": "1"}).status_code == 403
    assert client.post("/api/module-models", headers=h, json={"model": "x"}).status_code == 403
