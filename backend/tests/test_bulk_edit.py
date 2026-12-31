"""Massenänderung mit Vorschau: alles oder nichts, Berechtigungen, Rack-Regeln, Schreibsperren."""
from conftest import make_token


def _lab(client, admin):
    s = client.post("/api/sites", headers=admin, json={"code": "B1", "name": "Werk"}).json()
    loc = lambda name, kind="room": client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": kind, "name": name}).json()["id"]
    room, room2 = loc("Raum 1"), loc("Raum 2")
    dev = lambda name, typ="switch", **kw: client.post("/api/devices", headers=admin, json={"hostname": name, "type": typ, "location_id": room, **kw}).json()["id"]
    return room, room2, dev


def _show(client, admin, did):
    return client.get(f"/api/devices/{did}", headers=admin).json()


def test_preview_changes_nothing_and_apply_does(client, admin):
    room, room2, dev = _lab(client, admin)
    a, b = dev("ba"), dev("bb")
    tid = client.post("/api/tags", headers=admin, json={"name": "Umbau"}).json()["id"]
    client.post("/api/custom-fields", headers=admin, json={"key": "kst", "label": "Kostenstelle"})
    body = {"ids": [a, b], "status": "planned", "vendor": "Cisco", "location_id": room2, "note": "Welle 1", "add_tags": [tid], "fields": {"kst": "4711"}}
    pv = client.post("/api/bulk/devices/preview", headers=admin, json=body)
    assert pv.status_code == 200, pv.text
    r = pv.json()
    assert r["total"] == 2 and r["changed"] == 2 and r["errors"] == 0 and r["applied"] is False
    fields = {c["field"] for c in r["items"][0]["changes"]}
    assert fields == {"status", "vendor", "location_id", "note", "tags", "cf:kst"}
    assert _show(client, admin, a)["status"] == "active" and _show(client, admin, a)["vendor"] == ""                 # Vorschau schreibt nichts
    assert client.get(f"/api/meta/device/{a}", headers=admin).json()["tags"] == []
    ap = client.post("/api/bulk/devices/apply", headers=admin, json=body)
    assert ap.status_code == 200 and ap.json()["applied"] is True and ap.json()["changed"] == 2
    d = _show(client, admin, a)
    assert (d["status"], d["vendor"], d["note"], d["location_id"]) == ("planned", "Cisco", "Welle 1", room2)
    m = client.get(f"/api/meta/device/{b}", headers=admin).json()
    assert [t["name"] for t in m["tags"]] == ["Umbau"] and m["fields"][0]["value"] == "4711"
    again = client.post("/api/bulk/devices/preview", headers=admin, json=body).json()
    assert again["changed"] == 0 and again["unchanged"] == 2                                                         # nichts mehr zu tun


def test_note_append_and_tag_remove(client, admin):
    room, _, dev = _lab(client, admin)
    a = dev("na", note="alt")
    tid = client.post("/api/tags", headers=admin, json={"name": "X"}).json()["id"]
    client.put(f"/api/meta/device/{a}", headers=admin, json={"tags": [tid]})
    r = client.post("/api/bulk/devices/apply", headers=admin, json={"ids": [a], "note": "neu", "note_mode": "append", "remove_tags": [tid]})
    assert r.status_code == 200
    assert _show(client, admin, a)["note"] == "alt\nneu"
    assert client.get(f"/api/meta/device/{a}", headers=admin).json()["tags"] == []


def test_all_or_nothing_on_error(client, admin):
    room, room2, dev = _lab(client, admin)
    rack = client.post("/api/locations", headers=admin, json={"site_id": client.get("/api/sites", headers=admin).json()[0]["id"], "kind": "rack", "name": "R1", "rack_units": 42}).json()["id"]
    plain = dev("plain")
    racked = client.post("/api/devices", headers=admin, json={"hostname": "racked", "type": "switch", "location_id": rack, "rack_position": 5, "height_u": 1}).json()["id"]
    body = {"ids": [plain, racked], "location_id": room2, "vendor": "X"}
    pv = client.post("/api/bulk/devices/preview", headers=admin, json=body).json()
    bad = next(i for i in pv["items"] if i["id"] == racked)
    assert pv["errors"] == 1 and not bad["ok"] and "HE-Position" in bad["error"]
    ap = client.post("/api/bulk/devices/apply", headers=admin, json=body)
    assert ap.status_code == 409
    assert _show(client, admin, plain)["vendor"] == "" and _show(client, admin, plain)["location_id"] == room        # auch das gute Gerät blieb unverändert
    ok = client.post("/api/bulk/devices/apply", headers=admin, json={"ids": [plain, racked], "vendor": "X"})            # ohne Verschieben geht es
    assert ok.status_code == 200 and _show(client, admin, racked)["vendor"] == "X"


def test_validation_of_the_request(client, admin):
    room, _, dev = _lab(client, admin)
    a = dev("va")
    post = lambda **b: client.post("/api/bulk/devices/preview", headers=admin, json={"ids": [a], **b})
    assert post().status_code == 400                                                  # keine Änderung gewählt
    assert post(status="kaputt").status_code == 400
    assert post(location_id=9999).status_code == 400
    assert post(add_tags=[99]).status_code == 400
    assert post(fields={"gibtsnicht": "x"}).status_code == 400
    assert post(note="x", note_mode="foo").status_code == 400
    assert client.post("/api/bulk/devices/preview", headers=admin, json={"ids": [], "vendor": "x"}).status_code == 422
    assert client.post("/api/bulk/devices/preview", headers=admin, json={"ids": list(range(1, 502)), "vendor": "x"}).status_code == 422
    tid = client.post("/api/tags", headers=admin, json={"name": "T"}).json()["id"]
    assert post(add_tags=[tid], remove_tags=[tid]).status_code == 400
    r = client.post("/api/bulk/devices/preview", headers=admin, json={"ids": [a, 9999], "vendor": "x"}).json()
    assert r["errors"] == 1 and any(i["error"] == "Gerät nicht gefunden" for i in r["items"])
    clear = client.post("/api/bulk/devices/preview", headers=admin, json={"ids": [a], "location_id": None}).json()      # null = ohne Location
    assert clear["items"][0]["changes"][0]["new"] == "–"


def test_write_lock_of_special_areas_blocks_everything(client, admin):
    room, _, dev = _lab(client, admin)
    it, trafo = dev("it-sw"), dev("trafo1", "transformer")
    th = make_token(client, admin, "write")                                              # Schreibzugang ohne Bereich Energie
    body = {"ids": [it, trafo], "vendor": "Siemens"}
    pv = client.post("/api/bulk/devices/preview", headers=th, json=body).json()
    assert pv["errors"] == 1 and "Energie" in next(i for i in pv["items"] if i["id"] == trafo)["error"]
    assert client.post("/api/bulk/devices/apply", headers=th, json=body).status_code == 409
    assert _show(client, admin, it)["vendor"] == ""                                      # das IT-Gerät wurde nicht allein geändert
    assert client.post("/api/bulk/devices/apply", headers=th, json={"ids": [it], "vendor": "Siemens"}).status_code == 200
    assert client.post("/api/bulk/devices/apply", headers=admin, json=body).status_code == 200


def test_needs_writer(client, admin):
    from conftest import login, make_user
    room, _, dev = _lab(client, admin)
    a = dev("wa")
    make_user(client, admin, "lese", ("viewer",), "Passwort-123")
    h = login(client, "lese", "Passwort-123")
    assert client.post("/api/bulk/devices/preview", headers=h, json={"ids": [a], "vendor": "x"}).status_code == 403
    assert client.post("/api/bulk/devices/apply", headers=h, json={"ids": [a], "vendor": "x"}).status_code == 403


# ── 0.46.0: Typ/Modell, Kabel, Rückgängig ──────────────────────────────────────

def _cables(client, admin, room, n=2):
    ids = []
    for i in range(n):
        a = client.post("/api/devices", headers=admin, json={"hostname": f"ca{i}", "type": "switch", "location_id": room}).json()["id"]
        b = client.post("/api/devices", headers=admin, json={"hostname": f"cb{i}", "type": "switch", "location_id": room}).json()["id"]
        pa = client.post(f"/api/devices/{a}/ports", headers=admin, json={"name": "1"}).json()["id"]
        pb = client.post(f"/api/devices/{b}/ports", headers=admin, json={"name": "1"}).json()["id"]
        ids.append(client.put(f"/api/ports/{pa}/cable", headers=admin, json={"port_b_id": pb, "cable_label": f"K{i}"}).json()["cable"]["id"])
    return ids


def test_devices_type_and_model(client, admin):
    room, room2, dev = _lab(client, admin)
    a, b = dev("ta"), dev("tb")
    r = client.post("/api/bulk/devices/apply", headers=admin, json={"ids": [a, b], "type": "router", "model": "ISR 4331"})
    assert r.status_code == 200, r.text
    assert {c["field"] for c in r.json()["items"][0]["changes"]} == {"type", "model"}
    assert _show(client, admin, a)["type"] == "router" and _show(client, admin, b)["model"] == "ISR 4331"
    assert client.post("/api/bulk/devices/preview", headers=admin, json={"ids": [a], "type": "ufo"}).status_code == 400


def test_bulk_cables_preview_apply(client, admin):
    room, room2, dev = _lab(client, admin)
    c1, c2 = _cables(client, admin, room)
    tid = client.post("/api/tags", headers=admin, json={"name": "Umbau"}).json()["id"]
    client.post("/api/custom-fields", headers=admin, json={"key": "kst", "label": "Kostenstelle", "applies_to": ["cable"]})
    body = {"ids": [c1, c2], "cable_type": "Cat6A", "color": "#aa1409", "note": "Welle 1", "provisional": True, "add_tags": [tid], "fields": {"kst": "42"}}
    pv = client.post("/api/bulk/cables/preview", headers=admin, json=body)
    assert pv.status_code == 200, pv.text
    assert pv.json()["changed"] == 2 and pv.json()["applied"] is False and {c["field"] for c in pv.json()["items"][0]["changes"]} == {"cable_type", "color", "note", "provisional", "tags", "cf:kst"}
    cab = lambda cid: next(c for c in client.get("/api/cables", headers=admin, params={"fixed": False}).json() if c["id"] == cid)
    assert cab(c1)["color"] == "" and cab(c1)["provisional"] is False                                       # Vorschau schreibt nichts
    ap = client.post("/api/bulk/cables/apply", headers=admin, json=body)
    assert ap.status_code == 200 and ap.json()["applied"] is True and ap.json()["run_id"]
    assert cab(c1)["cable_type"] == "Cat6A" and cab(c2)["color"] == "#aa1409" and cab(c1)["provisional"] is True and cab(c1)["note"] == "Welle 1"
    assert client.get(f"/api/meta/cable/{c2}", headers=admin).json()["tags"][0]["name"] == "Umbau"
    bad = client.post("/api/bulk/cables/apply", headers=admin, json={"ids": [c1], "cable_type": "Gibtsnicht"})
    assert bad.status_code == 400
    assert client.post("/api/bulk/cables/apply", headers=admin, json={"ids": [c1, 9999], "color": "x"}).status_code == 409


def test_undo_restores_everything(client, admin):
    room, room2, dev = _lab(client, admin)
    a, b = dev("ua", vendor="Alt"), dev("ub")
    tid = client.post("/api/tags", headers=admin, json={"name": "Neu"}).json()["id"]
    client.post("/api/custom-fields", headers=admin, json={"key": "kst", "label": "Kostenstelle", "applies_to": ["device"]})
    client.put(f"/api/meta/device/{a}", headers=admin, json={"fields": {"kst": "alt"}})
    run = client.post("/api/bulk/devices/apply", headers=admin, json={"ids": [a, b], "vendor": "Cisco", "status": "planned", "location_id": room2, "note": "x",
                                                                         "add_tags": [tid], "fields": {"kst": "neu"}}).json()["run_id"]
    assert _show(client, admin, a)["vendor"] == "Cisco"
    runs = client.get("/api/bulk/runs", headers=admin).json()
    assert runs[0]["id"] == run and runs[0]["can_undo"] is True and runs[0]["changed"] == 2
    dry = client.post(f"/api/bulk/runs/{run}/undo", headers=admin, params={"dry_run": True})
    assert dry.status_code == 200 and dry.json()["applied"] is False and _show(client, admin, a)["vendor"] == "Cisco"
    r = client.post(f"/api/bulk/runs/{run}/undo", headers=admin)
    assert r.status_code == 200 and r.json()["applied"] is True
    d = _show(client, admin, a)
    assert d["vendor"] == "Alt" and d["status"] == "active" and d["location_id"] == room and d["note"] == ""
    assert client.get(f"/api/meta/device/{a}", headers=admin).json()["tags"] == []
    assert client.get(f"/api/meta/device/{a}", headers=admin).json()["fields"][0]["value"] == "alt"
    assert client.get(f"/api/meta/device/{b}", headers=admin).json()["fields"][0]["value"] is None            # war vorher leer
    assert client.post(f"/api/bulk/runs/{run}/undo", headers=admin).status_code == 409                       # nur einmal
    assert client.get("/api/bulk/runs", headers=admin).json()[0]["undone"] is True


def test_undo_refuses_when_changed_since(client, admin):
    room, room2, dev = _lab(client, admin)
    a, b = dev("va"), dev("vb")
    run = client.post("/api/bulk/devices/apply", headers=admin, json={"ids": [a, b], "vendor": "Cisco"}).json()["run_id"]
    client.put(f"/api/devices/{b}", headers=admin, json={**_show(client, admin, b), "vendor": "Juniper"})        # inzwischen von Hand geändert
    r = client.post(f"/api/bulk/runs/{run}/undo", headers=admin)
    assert r.status_code == 409
    assert _show(client, admin, a)["vendor"] == "Cisco"                                                         # nichts zurückgesetzt (alles oder nichts)
    pv = client.post(f"/api/bulk/runs/{run}/undo", headers=admin, params={"dry_run": True}).json()
    assert pv["errors"] == 1 and [i["ok"] for i in pv["items"]] == [True, False]


def test_undo_rights(client, admin):
    from conftest import login
    room, room2, dev = _lab(client, admin)
    a = dev("wa")
    run = client.post("/api/bulk/devices/apply", headers=admin, json={"ids": [a], "vendor": "X"}).json()["run_id"]
    site = client.get("/api/sites", headers=admin).json()[0]["id"]
    client.post("/api/users", headers=admin, json={"username": "fremd", "password": "Passwort-123", "roles": [], "areas": [], "scopes": [{"role": "admin", "site_id": site}]})
    client.post("/api/users", headers=admin, json={"username": "nurlesen", "password": "Passwort-123", "roles": ["viewer"]})
    h = login(client, "fremd", "Passwort-123")
    assert client.get("/api/bulk/runs", headers=h).json() == []                                                # fremde Läufe unsichtbar
    assert client.post(f"/api/bulk/runs/{run}/undo", headers=h).status_code == 404
    v = login(client, "nurlesen", "Passwort-123")
    assert client.get("/api/bulk/runs", headers=v).status_code == 403
    assert [r["id"] for r in client.get("/api/bulk/runs", headers=admin).json()] == [run]                      # Administrator sieht alle


def test_import_result_carries_device_ids_for_bulk_edit(client, admin):
    devices = [{"hostname": "imp-a", "type": "switch"}, {"hostname": "imp-b", "type": "switch"}]
    dry = client.post("/api/import/json", headers=admin, json={"devices": devices, "dry_run": True}).json()
    assert all("device_id" not in i for i in dry["items"])                                          # Trockenlauf: nichts gespeichert, keine IDs
    real = client.post("/api/import/json", headers=admin, json={"devices": devices, "dry_run": False}).json()
    ids = [i["device_id"] for i in real["items"]]
    assert real["applied"] and len(ids) == 2 and all(isinstance(x, int) for x in ids)
    r = client.post("/api/bulk/devices/apply", headers=admin, json={"ids": ids, "status": "planned", "note": "aus Import"})
    assert r.status_code == 200 and r.json()["changed"] == 2, r.text
    assert client.get(f"/api/devices/{ids[0]}", headers=admin).json()["status"] == "planned"
    again = client.post("/api/import/json", headers=admin, json={"devices": devices, "dry_run": False}).json()          # zweiter Lauf: dieselben IDs
    assert [i["device_id"] for i in again["items"]] == ids
    bad = client.post("/api/import/json", headers=admin, json={"devices": [{"hostname": "imp-c", "type": "gibts-nicht"}, {"hostname": "imp-d", "type": "switch"}], "dry_run": False}).json()
    assert bad["applied"] is False and all("device_id" not in i for i in bad["items"])                  # atomar zurückgerollt: keine IDs


def test_bulk_ports_and_locations_with_undo(client, admin):
    room, room2, dev = _lab(client, admin)
    did = dev("sw-bulk")
    ids = []
    for name in ("p1", "p2"):
        r = client.post(f"/api/devices/{did}/ports", headers=admin, json={"name": name, "medium": "RJ45", "description": "alt"})
        ids.append(r.json()["id"])
    body = {"ids": ids, "medium": "SFP", "speed_mbps": 1000, "description": "neu", "description_mode": "append"}
    pv = client.post("/api/bulk/ports/preview", headers=admin, json=body).json()
    assert pv["changed"] == 2 and not pv["applied"] and pv["items"][0]["hostname"] == "sw-bulk:p1"
    r = client.post("/api/bulk/ports/apply", headers=admin, json=body).json()
    assert r["applied"]
    ports = lambda: {p["name"]: p for p in client.get(f"/api/devices/{did}/ports", headers=admin).json()}  # noqa: E731
    assert ports()["p1"]["medium"] == "SFP" and ports()["p2"]["description"] == "alt\nneu"
    assert client.post(f"/api/bulk/runs/{r['run_id']}/undo", headers=admin, json={}).status_code == 200
    assert ports()["p1"]["medium"] == "RJ45" and ports()["p1"]["speed_mbps"] is None
    assert client.post("/api/bulk/ports/preview", headers=admin, json={"ids": ids, "medium": "Rauch"}).status_code == 400
    assert client.post("/api/bulk/ports/preview", headers=admin, json={"ids": ids}).status_code == 400

    r = client.post("/api/bulk/locations/apply", headers=admin, json={"ids": [room, room2], "note": "geprüft"}).json()
    assert r["applied"] and r["changed"] == 2
    assert client.post(f"/api/bulk/runs/{r['run_id']}/undo", headers=admin, json={}).status_code == 200
    assert client.post("/api/bulk/locations/preview", headers=admin, json={"ids": [999999], "note": "x"}).json()["errors"] == 1


def test_saved_filters_for_more_views(client, admin):
    for view in ("sites", "racks", "contacts"):
        r = client.post("/api/saved-filters", headers=admin, json={"view": view, "name": "mein", "params": {"q": "x"}})
        assert r.status_code == 201, r.text
        assert [f["name"] for f in client.get("/api/saved-filters", headers=admin, params={"view": view}).json()] == ["mein"]
