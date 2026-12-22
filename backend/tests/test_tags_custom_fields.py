"""Tags und eigene Felder an Geräten, Locations und Kabeln."""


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
