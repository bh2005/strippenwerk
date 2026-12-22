"""Tags und eigene Felder an Geräten, Locations und Kabeln."""

from conftest import login


def _device(client, admin, code="T1", host="tdev"):
    s = client.post("/api/sites", headers=admin, json={"code": code, "name": "Werk " + code}).json()
    loc = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "room", "name": "Raum"}).json()["id"]
    d = client.post("/api/devices", headers=admin, json={"hostname": host, "type": "switch", "location_id": loc}).json()["id"]
    return d, loc


def _meta(client, admin, t, i):
    return client.get(f"/api/meta/{t}/{i}", headers=admin).json()


def test_tag_lifecycle(client, admin):
    r = client.post("/api/tags", headers=admin, json={"name": "Brandschutz", "color": "#FF0000"})
    assert r.status_code == 201 and r.json()["color"] == "#ff0000"
    tid = r.json()["id"]
    assert client.post("/api/tags", headers=admin, json={"name": "brandschutz"}).status_code == 409      # ohne Groß-/Kleinschreibung eindeutig
    assert client.post("/api/tags", headers=admin, json={"name": "x", "color": "rot"}).status_code == 400
    assert client.post("/api/tags", headers=admin, json={"name": "  "}).status_code == 400
    assert client.put(f"/api/tags/{tid}", headers=admin, json={"name": "Brand", "color": "#00594f"}).json()["name"] == "Brand"
    d, _ = _device(client, admin)
    assert client.put(f"/api/meta/device/{d}", headers=admin, json={"tags": [tid]}).status_code == 200
    assert [t["name"] for t in _meta(client, admin, "device", d)["tags"]] == ["Brand"]
    assert client.get("/api/tags", headers=admin).json()[0]["count"] == 1
    objs = client.get(f"/api/tags/{tid}/objects", headers=admin).json()
    assert objs == [{"object_type": "device", "object_id": d, "label": "tdev"}]
    assert client.delete(f"/api/tags/{tid}", headers=admin).status_code == 200
    assert _meta(client, admin, "device", d)["tags"] == []                                              # Zuordnung fällt mit dem Tag weg
    assert client.delete(f"/api/tags/{tid}", headers=admin).status_code == 404


def test_assign_unknown_tag_and_object(client, admin):
    d, _ = _device(client, admin)
    assert client.put(f"/api/meta/device/{d}", headers=admin, json={"tags": [999]}).status_code == 400
    assert client.put("/api/meta/device/9999", headers=admin, json={"tags": []}).status_code == 404
    assert client.put(f"/api/meta/rack/{d}", headers=admin, json={"tags": []}).status_code == 400


def test_custom_field_types_and_values(client, admin):
    d, loc = _device(client, admin)
    mk = lambda **kw: client.post("/api/custom-fields", headers=admin, json=kw)
    assert mk(key="kostenstelle", label="Kostenstelle").status_code == 201
    assert mk(key="anzahl", label="Anzahl", field_type="number").status_code == 201
    assert mk(key="geprueft", label="Geprüft", field_type="bool").status_code == 201
    assert mk(key="pruefdatum", label="Prüfdatum", field_type="date").status_code == 201
    assert mk(key="klasse", label="Klasse", field_type="select", options=["A", "B"]).status_code == 201
    assert mk(key="nur_raum", label="Nur Raum", applies_to=["location"]).status_code == 201
    assert mk(key="kostenstelle", label="doppelt").status_code == 409
    assert mk(key="Falsch Name", label="x").status_code == 400
    assert mk(key="k2", label="x", field_type="select").status_code == 400                              # Auswahl ohne Optionen
    assert mk(key="k3", label="x", field_type="foto").status_code == 400
    assert mk(key="k4", label="x", applies_to=["rack"]).status_code == 400

    put = lambda **f: client.put(f"/api/meta/device/{d}", headers=admin, json={"fields": f})
    ok = put(kostenstelle="4711", anzahl="3,5", geprueft="ja", pruefdatum="2026-12-22", klasse="B")
    assert ok.status_code == 200
    vals = {f["key"]: f["value"] for f in ok.json()["fields"]}
    assert vals == {"kostenstelle": "4711", "anzahl": 3.5, "geprueft": True, "pruefdatum": "2026-12-22", "klasse": "B"}   # nur_raum gilt nicht für Geräte
    assert put(anzahl="viel").status_code == 400
    assert put(geprueft="vielleicht").status_code == 400
    assert put(pruefdatum="22.12.2026").status_code == 400
    assert put(klasse="C").status_code == 400
    assert put(nur_raum="x").status_code == 400
    assert put(gibtsnicht="x").status_code == 400
    assert put(kostenstelle="x" * 501).status_code == 400
    assert {f["key"]: f["value"] for f in _meta(client, admin, "device", d)["fields"]}["anzahl"] == 3.5      # Fehlversuche ändern nichts
    cleared = put(kostenstelle=None, klasse="")
    assert {f["key"]: f["value"] for f in cleared.json()["fields"]}["kostenstelle"] is None
    assert client.put(f"/api/meta/location/{loc}", headers=admin, json={"fields": {"nur_raum": "R1"}}).status_code == 200


def test_failed_update_changes_nothing(client, admin):
    d, _ = _device(client, admin)
    client.post("/api/custom-fields", headers=admin, json={"key": "anzahl", "label": "Anzahl", "field_type": "number"})
    tid = client.post("/api/tags", headers=admin, json={"name": "A"}).json()["id"]
    r = client.put(f"/api/meta/device/{d}", headers=admin, json={"tags": [tid], "fields": {"anzahl": "viel"}})
    assert r.status_code == 400
    assert _meta(client, admin, "device", d)["tags"] == []                                              # Tags wurden zurückgerollt


def test_field_definition_rules(client, admin):
    r = client.post("/api/custom-fields", headers=admin, json={"key": "klasse", "label": "Klasse", "field_type": "select", "options": ["A", "B"]}).json()
    body = {"key": "klasse", "label": "Schutzklasse", "field_type": "select", "options": ["A", "B", "C"], "sort": 5}
    assert client.put(f"/api/custom-fields/{r['id']}", headers=admin, json=body).json()["options"] == ["A", "B", "C"]
    assert client.put(f"/api/custom-fields/{r['id']}", headers=admin, json={**body, "key": "andere"}).status_code == 400
    assert client.put(f"/api/custom-fields/{r['id']}", headers=admin, json={**body, "field_type": "text"}).status_code == 400
    d, _ = _device(client, admin)
    client.put(f"/api/meta/device/{d}", headers=admin, json={"fields": {"klasse": "C"}})
    assert client.get("/api/custom-fields", headers=admin).json()[0]["count"] == 1
    assert client.delete(f"/api/custom-fields/{r['id']}", headers=admin).status_code == 200
    assert _meta(client, admin, "device", d)["fields"] == []                                           # Werte fallen mit dem Feld weg
    assert client.delete(f"/api/custom-fields/{r['id']}", headers=admin).status_code == 404


def test_definitions_need_admin(client, admin):
    from conftest import login, make_user
    make_user(client, admin, "lese", ("viewer",), "Passwort-123")
    h = login(client, "lese", "Passwort-123")
    assert client.get("/api/tags", headers=h).status_code == 200
    assert client.get("/api/custom-fields", headers=h).status_code == 200
    assert client.post("/api/tags", headers=h, json={"name": "x"}).status_code == 403
    assert client.post("/api/custom-fields", headers=h, json={"key": "k", "label": "K"}).status_code == 403
    d, _ = _device(client, admin)
    assert client.put(f"/api/meta/device/{d}", headers=h, json={"tags": []}).status_code == 403            # Leser darf nicht schreiben


# ── 0.43.0: weitere Objektarten, Pflichtfelder, Standardwerte ──────────────────

def test_meta_on_site_wan_workorder(client, admin):
    s = client.post("/api/sites", headers=admin, json={"code": "M", "name": "Werk M"}).json()
    s2 = client.post("/api/sites", headers=admin, json={"code": "N", "name": "Werk N"}).json()
    loc = client.post("/api/locations", headers=admin, json={"site_id": s["id"], "kind": "room", "name": "Raum"}).json()["id"]
    w = client.post("/api/wan", headers=admin, json={"name": "M-N", "site_a_id": s["id"], "site_b_id": s2["id"]}).json()
    o = client.post("/api/workorders", headers=admin, json={"title": "Umzug", "location_id": loc}).json()
    tag = client.post("/api/tags", headers=admin, json={"name": "kritisch"}).json()["id"]
    f = client.post("/api/custom-fields", headers=admin, json={"key": "ansprech", "label": "Ansprech", "applies_to": ["site", "wan", "workorder"]})
    assert f.status_code == 201, f.text
    for typ, oid in (("site", s["id"]), ("wan", w["id"]), ("workorder", o["id"])):
        r = client.put(f"/api/meta/{typ}/{oid}", headers=admin, json={"tags": [tag], "fields": {"ansprech": "Frau X"}})
        assert r.status_code == 200, (typ, r.text)
        g = client.get(f"/api/meta/{typ}/{oid}", headers=admin).json()
        assert [t["name"] for t in g["tags"]] == ["kritisch"] and g["fields"][0]["value"] == "Frau X"
    objs = client.get(f"/api/tags/{tag}/objects", headers=admin).json()
    assert {(x["object_type"], x["label"]) for x in objs} == {("site", "Werk M"), ("wan", "M-N"), ("workorder", "Umzug")}
    assert client.get("/api/meta/site/9999", headers=admin).status_code == 404
    assert client.get("/api/meta/port/1", headers=admin).status_code == 400
    # nicht erlaubte Objektart für das Feld
    dev = client.post("/api/devices", headers=admin, json={"hostname": "d1", "type": "switch", "location_id": loc}).json()["id"]
    assert client.put(f"/api/meta/device/{dev}", headers=admin, json={"fields": {"ansprech": "x"}}).status_code == 400


def test_wan_meta_visible_for_both_ends(client, admin):
    a = client.post("/api/sites", headers=admin, json={"code": "A", "name": "A"}).json()["id"]
    b = client.post("/api/sites", headers=admin, json={"code": "B", "name": "B"}).json()["id"]
    w = client.post("/api/wan", headers=admin, json={"name": "A-B", "site_a_id": a, "site_b_id": b}).json()
    client.post("/api/users", headers=admin, json={"username": "bb", "password": "Passwort-123", "roles": [], "areas": ["wan"], "scopes": [{"role": "admin", "site_id": b}]})
    h = login(client, "bb", "Passwort-123")
    g = client.get(f"/api/meta/wan/{w['id']}", headers=h)
    assert g.status_code == 200 and g.json()["can_write"] is True
    assert client.get(f"/api/meta/site/{a}", headers=h).status_code == 404


def test_required_and_default(client, admin):
    s = client.post("/api/sites", headers=admin, json={"code": "R", "name": "Werk R"}).json()["id"]
    loc = client.post("/api/locations", headers=admin, json={"site_id": s, "kind": "room", "name": "Raum"}).json()["id"]
    dev = client.post("/api/devices", headers=admin, json={"hostname": "d2", "type": "switch", "location_id": loc}).json()["id"]
    ok = client.post("/api/custom-fields", headers=admin, json={"key": "owner", "label": "Eigentümer", "required": True, "default_value": "IT"})
    assert ok.status_code == 201 and ok.json()["required"] is True and ok.json()["default_value"] == "IT"
    bad = client.post("/api/custom-fields", headers=admin, json={"key": "zahl", "label": "Zahl", "field_type": "number", "default_value": "abc"})
    assert bad.status_code == 400                                                      # Standardwert muss zur Feldart passen
    sel = client.post("/api/custom-fields", headers=admin, json={"key": "stufe", "label": "Stufe", "field_type": "select", "options": ["a", "b"], "default_value": "c"})
    assert sel.status_code == 400
    m = client.get(f"/api/meta/device/{dev}", headers=admin).json()["fields"][0]
    assert m["required"] is True and m["default"] == "IT" and m["value"] is None        # Standardwert wird nur vorgeschlagen, nicht gespeichert
    assert client.put(f"/api/meta/device/{dev}", headers=admin, json={"fields": {"owner": ""}}).status_code == 400
    assert client.put(f"/api/meta/device/{dev}", headers=admin, json={"fields": {"owner": "Netz"}}).status_code == 200
    assert client.put(f"/api/meta/device/{dev}", headers=admin, json={"fields": {"owner": None}}).status_code == 400      # Pflicht: nicht leerbar
    r = client.post("/api/bulk/devices/apply", headers=admin, json={"ids": [dev], "fields": {"owner": ""}})
    assert r.status_code == 400 and "Pflichtfeld" in r.text


# ── 0.45.0: Suche und CSV-Export ───────────────────────────────────────────────

def test_search_finds_by_tag_and_field_value(client, admin):
    d, loc = _device(client, admin, "S1", "plain-host")
    tag = client.post("/api/tags", headers=admin, json={"name": "Brandabschnitt"}).json()["id"]
    client.post("/api/custom-fields", headers=admin, json={"key": "inventar", "label": "Inventar", "applies_to": ["device", "location"]})
    client.put(f"/api/meta/device/{d}", headers=admin, json={"tags": [tag], "fields": {"inventar": "INV-98765"}})
    client.put(f"/api/meta/location/{loc}", headers=admin, json={"fields": {"inventar": "RAUM-4711"}})
    hit = lambda q, kind: [x for x in client.get("/api/search", headers=admin, params={"q": q}).json()[kind]]
    assert [x["hostname"] for x in hit("Brandabschn", "devices")] == ["plain-host"]
    assert [x["hostname"] for x in hit("98765", "devices")] == ["plain-host"]
    assert [x["id"] for x in hit("RAUM-4711", "locations")] == [loc]
    assert hit("gibtsnicht", "devices") == []


def test_csv_exports_contain_tags_and_fields(client, admin):
    d, loc = _device(client, admin, "S2", "csv-a")
    d2 = client.post("/api/devices", headers=admin, json={"hostname": "csv-b", "type": "switch", "location_id": loc}).json()["id"]
    p1 = client.post(f"/api/devices/{d}/ports", headers=admin, json={"name": "1"}).json()["id"]
    p2 = client.post(f"/api/devices/{d2}/ports", headers=admin, json={"name": "1"}).json()["id"]
    cid = client.put(f"/api/ports/{p1}/cable", headers=admin, json={"port_b_id": p2, "cable_label": "K-CSV"}).json()["cable"]["id"]
    tag = client.post("/api/tags", headers=admin, json={"name": "wichtig"}).json()["id"]
    client.post("/api/custom-fields", headers=admin, json={"key": "kst", "label": "Kostenstelle", "applies_to": ["cable"]})
    client.put(f"/api/meta/cable/{cid}", headers=admin, json={"tags": [tag], "fields": {"kst": "4711"}})
    text = client.get("/api/cables/export.csv", headers=admin, params={"fixed": False}).content.decode("utf-8-sig")
    lines = [l.split(";") for l in text.strip().splitlines()]
    assert lines[0][-2:] == ["Tags", "Kostenstelle"] and lines[1][-2:] == ["wichtig", "4711"]
