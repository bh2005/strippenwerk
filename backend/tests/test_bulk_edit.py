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
